# Match Discovery Engine

Módulo independente responsável por **descobrir automaticamente todas as partidas de uma
competição e temporada** no Sofascore, a partir de apenas dois dados informados pelo usuário —
o **campeonato** e a **temporada** — e gerar uma lista de partidas pronta para o coletor
(`collector/collector.js`, orquestrado pela fila em `server/jobQueue.js`) consumir.

Antes deste módulo, o coletor exigia que o usuário já soubesse a URL de cada partida. O
Discovery Engine elimina essa exigência: ele navega pelo Sofascore, localiza a competição, a
temporada, as rodadas e as partidas, e entrega uma lista de URLs (com metadados) já organizada
em fila.

Este módulo **não depende do coletor** e o coletor **não depende dele** — a integração entre os
dois é opcional e feita por fora (ver ["Integração com o coletor principal"](#integração-com-o-coletor-principal)).

## Sumário

- [Arquitetura](#arquitetura)
- [Fluxo de funcionamento](#fluxo-de-funcionamento)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Configuração](#configuração)
- [API pública / exemplos de uso](#api-pública--exemplos-de-uso)
- [Formato da fila](#formato-da-fila)
- [Cache](#cache)
- [Atualização incremental](#atualização-incremental)
- [Tratamento de erros](#tratamento-de-erros)
- [Pesquisa de campeonatos](#pesquisa-de-campeonatos)
- [Integração com o coletor principal](#integração-com-o-coletor-principal)
- [Pontos de extensão](#pontos-de-extensão)
- [Limitações conhecidas / como adaptar](#limitações-conhecidas--como-adaptar)

## Arquitetura

Cada etapa do fluxo de descoberta é um serviço próprio, com uma única responsabilidade, todos
orquestrados por `discoveryEngine.js`:

| Módulo | Responsabilidade |
|---|---|
| `discoveryEngine.js` | Orquestra o fluxo completo e monta o relatório final. Único ponto que conhece a ordem das etapas. |
| `tournamentService.js` | Localiza um campeonato por nome, slug, id ou país. |
| `seasonService.js` | Lista/localiza a temporada de um campeonato. |
| `roundsService.js` | Descobre as rodadas de uma temporada. |
| `matchesService.js` | Descobre as partidas (por rodada, ou por paginação quando não há rodadas). |
| `queueBuilder.js` | Lógica pura de montagem/mesclagem da fila (sem I/O). |
| `queueStore.js` | Persistência em disco da fila (`queue/*.json`). Sem lógica de negócio, só leitura/escrita. |
| `cache.js` | Cache genérico em disco com TTL, particionado por namespace. |
| `validator.js` | Validação/normalização de entradas do usuário e escolha entre candidatos ambíguos. |
| `normalizers.js` | Funções puras que traduzem o JSON bruto do Sofascore para os objetos canônicos do módulo. |
| `endpoints.js` | **Único** lugar que conhece os caminhos da API do Sofascore usados na descoberta (nenhum de busca — ver abaixo). |
| `browserSession.js` | Abre um Chromium (Playwright) e captura respostas de rede via Chrome DevTools Protocol. |
| `browserSearch.js` | Busca campeonatos 100% via UI real (caixa de pesquisa do header) — nunca navega para `/api/v1/search/*`. |
| `tournamentCache.js` | Cache PERMANENTE (tabela `tournaments` no Supabase) de campeonatos já descobertos — evita repetir a busca via UI. |
| `config.js` / `logger.js` / `errors.js` / `utils.js` | Infraestrutura de suporte, independente da usada pelo coletor. |

### Por que módulos além dos originalmente listados

A lista original previa `discoveryEngine, tournamentService, seasonService, roundsService,
matchesService, queueBuilder, cache, validator`. Seis módulos extras foram adicionados por
separação de responsabilidade (mesmo espírito do `src/resilience/` e do `tabs.js`/`utils.js` do
coletor, ver README raiz):

- **`endpoints.js`**: centraliza os caminhos da API do Sofascore. Sem ele, cada serviço teria
  que "saber" construir URLs — se o Sofascore mudar um caminho, seria preciso caçar o código em
  vários arquivos. Com ele, o ajuste é sempre em um único lugar.
- **`normalizers.js`**: traduzir o JSON bruto do Sofascore para os objetos do domínio é uma
  responsabilidade própria (mapeamento de dados), separada de "buscar o dado" (serviços) e de
  "decidir o que fazer com ele" (engine).
- **`browserSession.js`**: a captura de rede via CDP é uma preocupação de infraestrutura
  (navegador), não de domínio (campeonato/temporada/partida) — fica isolada para poder ser
  testada/ajustada sem tocar nos serviços.
- **`queueStore.js`**: separa I/O (ler/escrever `queue/*.json`) da lógica pura de mesclagem de
  itens (`queueBuilder.js`), que assim pode ser testada sem tocar em disco.
- **`config.js`, `logger.js`, `errors.js`, `utils.js`**: infraestrutura mínima duplicada (não
  reaproveitada de `src/`) **de propósito** — o objetivo declarado é que este módulo seja
  "totalmente independente do motor de coleta" e possa, no futuro, ser extraído para outro
  projeto sem levar consigo nenhuma dependência do coletor.

### Por que navegar direto nos endpoints da API (temporadas/rodadas/partidas) em vez de simular a SPA

O `browserSession.js` usa o Playwright para abrir um Chromium real e navegar diretamente até os
endpoints públicos `https://www.sofascore.com/api/v1/...` (ex.: `/unique-tournament/{id}/seasons`,
`/unique-tournament/{id}/season/{id}/rounds`). Não é uma chamada HTTP manual fora do navegador
(não é `fetch`/`axios` do Node) — é o **próprio Chromium**, com os mesmos cookies, TLS e
User-Agent que usaria para qualquer outra página do site, que faz a requisição e recebe a
resposta, interceptada via `Network.responseReceived`/`Network.getResponseBody` (exatamente a
mesma técnica do coletor em `collector/browser.js`).

Essa técnica continua sendo usada para temporadas/rodadas/partidas (uma vez que já sabemos o
`tournamentId`), mas **não é mais usada para busca de campeonato por nome** — ver a seção
["Pesquisa de campeonatos"](#pesquisa-de-campeonatos) abaixo para o porquê e como isso funciona
agora via `browserSearch.js`.

1. continua sendo "dado disponibilizado pelo próprio navegador" (não HTML, não scraping);
2. não depende de nenhum elemento da estrutura HTML/DOM da página (sem seletores, sem cliques);
3. é determinístico e fácil de adaptar: o único ponto de ajuste é `endpoints.js`.

## Fluxo de funcionamento

```
Usuário informa campeonato + temporada
        │
        ▼
tournamentService.findTournament()      → localiza a competição (busca por nome/slug/id/país)
        │
        ▼
seasonService.findSeason()              → localiza a temporada dentro do campeonato
        │
        ▼
roundsService.discoverRounds()          → obtém todas as rodadas da temporada
        │                                  (lista vazia → cai para paginação de eventos)
        ▼
matchesService.discoverByRounds()       → obtém as partidas de cada rodada
   (ou discoverAllViaPagination())         (por rodada, ou por paginação como alternativa)
        │
        ▼
normalizers.normalizeMatch()            → extrai eventId, URL, mandante/visitante, data, status...
        │
        ▼
queueBuilder.buildQueue()               → mescla com a fila anterior (sem duplicar)
        │
        ▼
queueStore.saveQueue()                  → persiste queue/{campeonato}-{temporada}.json
        │
        ▼
Relatório final (partidas encontradas, rodadas com falha, resumo da fila)
```

Cada etapa loga seu progresso (ver [Logs](#tratamento-de-erros)) e cada uma tem uma classe de
erro própria em `errors.js`, para que falhas de naturezas diferentes sejam tratadas de forma
diferente (ex.: campeonato não encontrado interrompe tudo; uma rodada específica falhando não
interrompe as demais).

## Estrutura de pastas

```
discovery/
├── index.js              # Ponto de entrada público (barrel)
├── discoveryEngine.js     # Orquestração do fluxo completo
├── tournamentService.js   # Localiza campeonatos
├── seasonService.js       # Localiza temporadas
├── roundsService.js       # Descobre rodadas
├── matchesService.js      # Descobre partidas (por rodada ou paginação)
├── queueBuilder.js        # Lógica pura de mesclagem da fila
├── queueStore.js          # Persistência da fila em disco
├── cache.js               # Cache genérico com TTL por namespace
├── validator.js           # Validação de entradas e desambiguação
├── normalizers.js         # JSON bruto → objetos canônicos do domínio
├── endpoints.js           # Caminhos da API do Sofascore (ponto único de adaptação)
├── browserSession.js      # Captura de rede via Playwright + CDP
├── config.js              # Configuração (env vars, ver abaixo)
├── logger.js              # Logger próprio do módulo
├── errors.js              # Hierarquia de erros
└── utils.js               # Helpers puros (slug, cache de arquivo, retry, etc.)

cache/discovery/           # Cache em disco (criado em tempo de execução)
├── tournaments/
├── seasons/
├── rounds/
├── matches/
└── unknown/                # Respostas não reconhecidas, para facilitar adaptação futura

queue/                      # Filas persistidas (criado em tempo de execução)
└── {campeonato-slug}-{temporada-slug}.json
```

Não há uma pasta `examples/` neste projeto (ela existe só no protótipo standalone do qual este
módulo foi portado). Aqui a descoberta é chamada diretamente por `server/discoveryService.js` —
ver ["Integração com o coletor principal"](#integração-com-o-coletor-principal).

## Configuração

Tudo em [`config.js`](config.js), com override por variável de ambiente:

| Opção | Variável de ambiente | Padrão | Descrição |
|---|---|---|---|
| `cache.enabled` | `DISCOVERY_CACHE_ENABLED` | `true` | Liga/desliga o cache em disco |
| `cache.ttl` | `DISCOVERY_CACHE_TTL` | `21600000` (6h) | TTL (ms) de campeonatos/temporadas/rodadas |
| `cache.matchesTtl` | `DISCOVERY_CACHE_MATCHES_TTL` | `900000` (15min) | TTL (ms) do cache de partidas |
| `cache.dir` | `DISCOVERY_CACHE_DIR` | `./cache/discovery` | Pasta raiz do cache |
| `queue.dir` | `DISCOVERY_QUEUE_DIR` | `./queue` | Pasta onde as filas são salvas |
| `discoveryDelay` | `DISCOVERY_DELAY` | `1500` | Delay (ms) entre navegações consecutivas |
| `maxRetries` | `MAX_DISCOVERY_RETRIES` | `3` | Tentativas extras em caso de falha transitória |
| `enableIncrementalDiscovery` | `ENABLE_INCREMENTAL_DISCOVERY` | `true` | Ignora o cache de partidas para sempre checar se há partidas novas |
| `browser.headless` | `DISCOVERY_HEADLESS` | `true` | `false` abre o Chromium visível (debug) |
| `browser.navigationTimeout` | `DISCOVERY_NAV_TIMEOUT` | `30000` | Timeout (ms) de navegação |
| `browser.responseTimeout` | `DISCOVERY_RESPONSE_TIMEOUT` | `20000` | Tempo máximo esperando uma resposta específica |
| `network.saveUnknownEndpoints` | `DISCOVERY_SAVE_UNKNOWN` | `true` | Salva em `cache/discovery/unknown/` respostas que não bateram com o esperado |
| `site.baseUrl` | `DISCOVERY_BASE_URL` | `https://www.sofascore.com` | Base das URLs (site e API) |
| `logLevel` | `DISCOVERY_LOG_LEVEL` | `info` | `debug`, `info`, `warn`, `error`, `silent` |

Exemplo (defina em `scraper/.env` antes de subir o servidor com `npm start`):

```bash
DISCOVERY_HEADLESS=false DISCOVERY_LOG_LEVEL=debug
```

Este projeto não tem uma CLI própria para descoberta (só para coleta de uma partida isolada, ver
`cli.js`) — a descoberta é sempre acionada via HTTP (`POST /api/discover`, `/api/discover/batch`
em `server/app.js`) pela página Admin > Coleta Automática, ou chamando `discoverTournament()`
diretamente em código Node, como abaixo.

## API pública / exemplos de uso

```js
import discovery from './discovery/index.js'; // a partir da raiz de scraper/

// forma posicional
const result = await discovery.discoverTournament('Premier League', '2025/2026');

// forma por objeto
const result2 = await discovery.discoverTournament({
  tournament: 'Brasileirão Série A',
  season: '2025',
});

// { tournament, season, matches, queue, report }
console.log(result.matches.length, 'partidas encontradas');
console.log(result.queue.filter((i) => i.state === 'PENDING').length, 'pendentes');
console.log(result.report);
```

`result.tournament` e `result.season` são os objetos normalizados localizados (ver
`normalizers.js`); `result.matches` é a lista de partidas desta execução (sem itens de fila
antigos); `result.queue` é a fila completa já mesclada com execuções anteriores; `result.report`
traz o resumo (partidas encontradas, rodadas com falha, alterações na fila).

Também é possível instanciar o engine (ex.: para descobertas em lote, ver
["Pontos de extensão"](#pontos-de-extensão)):

```js
import { DiscoveryEngine } from './discovery/index.js';

const engine = new DiscoveryEngine();
for (const { tournament, season } of listaDeCompeticoes) {
  await engine.discoverTournament(tournament, season);
}
```

### Descoberta em lote

Não existe uma CLI de arquivo (`competitions.txt`) neste projeto — o lote é feito via HTTP,
`POST /api/discover/batch` (`server/app.js`), que chama `server/discoveryService.js#runDiscoveryBatch`
com a lista `[{ tournament, season }, ...]` vinda da página Admin > Coleta Automática. Essa função
reaproveita **uma única** `DiscoverySession` para o lote inteiro (ver
["Pontos de extensão"](#pontos-de-extensão)) e nunca interrompe o lote por causa de uma falha
isolada: cada par é tentado independentemente, e o resultado final traz `{ tournament, season,
ok, report }` ou `{ tournament, season, ok: false, error }` por item.

`urlExport.js` (`mergeUrlsIntoFile`, `urlsFileName`, `urlsFilePathFor`) ainda existe no módulo mas
não é usado por esta integração — o fluxo real não passa por um arquivo `urls.txt` intermediário:
as partidas descobertas vão direto da resposta HTTP para a página Admin, que envia as selecionadas
para `POST /api/collect/batch` (`server/jobQueue.js#enqueueBatch`), sem tocar em disco.

## Formato da fila

Cada partida na fila (`queue/{campeonato}-{temporada}.json`) tem este formato:

```json
{
  "eventId": 15237890,
  "url": "https://www.sofascore.com/football/match/liverpool-arsenal/AbCdEf1",
  "tournament": "Premier League",
  "country": "England",
  "season": "2025/2026",
  "round": 1,
  "stage": null,
  "homeTeam": "Liverpool",
  "awayTeam": "Arsenal",
  "kickoff": "2025-08-17T15:00:00.000Z",
  "status": { "code": 0, "description": "Not started", "type": "not_started" },
  "slug": "liverpool-arsenal",
  "urlIsFallback": false,
  "extra": { "homeScore": null, "awayScore": null, "venue": null, "referee": null, "winnerCode": null },
  "state": "PENDING",
  "discoveredAt": "2026-07-03T12:00:00.000Z",
  "updatedAt": "2026-07-03T12:00:00.000Z",
  "attempts": 0,
  "lastError": null
}
```

Campos de domínio (`eventId` até `extra`) vêm de `normalizers.normalizeMatch` e são sempre
atualizados a cada nova descoberta (ex.: se uma partida for adiada, `kickoff` muda). Campos de
processamento (`state`, `attempts`, `lastError`, `discoveredAt`) pertencem ao ciclo de vida da
fila e **nunca são sobrescritos** por uma nova descoberta — só o próprio coletor (ou quem estiver
consumindo a fila) deve alterá-los, usando `transitionItem()` de `queueBuilder.js`:

```js
import { transitionItem, QUEUE_STATES } from './discovery/queueBuilder.js';

let item = transitionItem(item, QUEUE_STATES.RUNNING);
// ... processa a partida ...
item = transitionItem(item, QUEUE_STATES.COMPLETED);
// ou, em caso de falha:
item = transitionItem(item, QUEUE_STATES.FAILED, { error: err.message });
```

Estados possíveis: `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`.

`queueBuilder.nextPending(items)` devolve o próximo item ainda não processado — é assim que o
processo retoma exatamente de onde parou após ser encerrado e reiniciado: como o arquivo é
recarregado do disco (`queueStore.loadQueue`) e os estados são preservados, itens já
`COMPLETED` nunca são reprocessados.

## Cache

`cache.js` implementa um cache simples em disco, particionado por namespace
(`tournaments`, `seasons`, `rounds`, `matches`), cada entrada com `updatedAt` e TTL próprio
(`config.cache.ttl` para os três primeiros, `config.cache.matchesTtl` para partidas — mais
curto, porque placar/status mudam com frequência). Uma camada em memória (`Map`) evita reler o
disco repetidamente dentro da mesma execução.

Respostas que não têm o formato esperado (ex.: `seasons` vazio quando deveria haver dados) são
adicionalmente salvas em `cache/discovery/unknown/` (`cache.saveUnknown`), sem participar do
fluxo normal — servem só de registro para facilitar o ajuste caso o Sofascore mude algo (ver
[Limitações conhecidas](#limitações-conhecidas--como-adaptar)).

Desativar completamente: `DISCOVERY_CACHE_ENABLED=false`.

## Atualização incremental

Com `ENABLE_INCREMENTAL_DISCOVERY=true` (padrão), a descoberta de **partidas** sempre busca
dados atualizados na rede, ignorando o cache — mesmo que o TTL ainda não tenha vencido — para
poder detectar partidas novas em temporadas em andamento. Campeonato, temporada e rodadas
continuam usando cache normalmente (mudam raramente). O fluxo típico:

```
Executa discoverTournament()  → 380 partidas encontradas → queue/premier-league-2526.json criado
     (uma semana depois)
Executa discoverTournament() novamente → 390 partidas encontradas na rede
     → queueBuilder mescla por eventId → 380 já existiam (estado preservado) + 10 novas (PENDING)
     → nenhuma duplicata
```

Para uma temporada já encerrada (nada mais muda), defina `ENABLE_INCREMENTAL_DISCOVERY=false`
para que o cache de partidas também seja respeitado — reexecuções dentro do TTL não fazem
nenhuma requisição de rede.

## Tratamento de erros

Hierarquia em `errors.js` (`DiscoveryError` como base): `TournamentNotFoundError`,
`AmbiguousTournamentError`, `SeasonNotFoundError`, `RoundsDiscoveryError`,
`MatchesDiscoveryError`, `ValidationError`, `ResponseTimeoutError`, `BlockedResponseError`
(status HTTP fora de 2xx capturado via CDP, ver `browserSession.js#fetchApiJson`),
`SearchBoxNotFoundError` (caixa de busca não apareceu na página, ver ["Quando a própria caixa de
busca não aparece"](#quando-a-própria-caixa-de-busca-não-aparece)).

- Falhas **fundamentais** (campeonato ou temporada não encontrados) interrompem a descoberta e
  propagam o erro para quem chamou `discoverTournament()`.
- Falha ao obter a **lista de rodadas** não é fatal: `discoveryEngine` captura
  `RoundsDiscoveryError` e usa `matchesService.discoverAllViaPagination` como alternativa.
- Falha em uma **rodada específica** é registrada e a descoberta continua com as demais rodadas
  (`matchesService.discoverByRounds` acumula erros por rodada em vez de interromper o `for`).

Ao final, `result.report` traz o resumo, no espírito de:

```
Discovery concluído: 380 partida(s) encontrada(s), 37 processada(s), 1 falharam.
```

(`report.matchesFound`, `report.unitsAttempted`, `report.unitsFailed`, `report.errors`).

## Pesquisa de campeonatos

`tournamentService.searchTournaments(session, query)` aceita:

- **Nome**: `"Premier League"`
- **Slug**: `"premier-league"`
- **ID**: `"17"`
- **Sigla conhecida**: `"EPL"` (expandida para `"premier league"` — ver `config.aliases`)

### Por que a busca por nome NUNCA usa `/api/v1/search/*`

Ao contrário dos outros dados (temporadas, rodadas, partidas), a busca por nome de campeonato
**não** navega direto para o endpoint de busca da Sofascore. Esse endpoint costuma responder
`HTTP 403` em IPs de datacenter/nuvem (ex.: Railway) — confirmado com dados reais: o mesmo
código, rodando de uma rede residencial, funciona normalmente; rodando do Railway, é bloqueado
consistentemente. Em vez disso, `browserSearch.js` **digita de verdade** na caixa de pesquisa
visível no cabeçalho do site (que já vem aberta, sem precisar clicar em nenhuma lupa) e lê os
resultados **já renderizados pela própria SPA** como links:

```
<a href="/football/tournament/england/premier-league/17">...</a>
```

`tournamentId`, `slug`, `sport` e `country` vêm direto desse `href` — nenhuma dependência de
`__NEXT_DATA__` ou de qualquer outra estrutura interna do site, que pode mudar sem aviso. A
digitação é caractere a caractere com pausas aleatórias, o mouse se move até os elementos antes
de clicar, e o resultado escolhido é clicado de verdade (não só `page.goto()` no href) — ver
`config.humanLike` para todos os intervalos usados.

Se o próprio site disparar alguma chamada de rede internamente enquanto reage à nossa digitação
(comportamento normal de autocomplete), isso é tráfego orgânico do site respondendo a uma
interação real — não é este código chamando a API.

`pickTournamentMatch` (em `validator.js`) prioriza, nessa ordem: id exato → slug exato → nome
exato → nome parcial, com empates decididos por popularidade (contagem de seguidores, extraída
do próprio resultado da busca). Em caso de ambiguidade real sem um vencedor claro, lança
`AmbiguousTournamentError` com a lista de candidatos, em vez de adivinhar — e se a busca não
encontrar nada, o erro sempre lista os candidatos encontrados (se houver) e uma sugestão, nunca
só "Falhou" (ver `tournamentService.findTournament`).

### Cache permanente

Antes de abrir o navegador, `findTournament` consulta a tabela `tournaments` no Supabase (ver
`tournamentCache.js`, migration `20260710090000_create_discovery_tournaments_cache.sql`). Se o
campeonato já foi descoberto antes (mesmo termo de busca normalizado), o resultado cacheado é
usado direto — nenhuma busca via UI é refeita. A entrada é gravada/atualizada automaticamente
após toda descoberta bem-sucedida, e invalidada automaticamente (forçando uma nova busca via UI)
se a temporada não for encontrada para o `tournament_id` cacheado — sinal de que ele ficou
desatualizado (ver `discoveryEngine.js#resolveTournamentAndSeason`).

Buscar por **país** (retornando todos os campeonatos daquele país) é suportado por
`tournamentService.searchTournamentsByCountry(session, country)` — ponto de extensão hoje
implementado sobre a mesma busca geral (ver ["Pontos de extensão"](#pontos-de-extensão)).

### Quando a própria caixa de busca não aparece

Antes mesmo de digitar, `browserSearch.js` precisa localizar o campo de busca no header. Se ele
não aparecer (layout diferente, carregamento lento, ou um desafio anti-bot servido no lugar da
página normal — mais comum em IPs de datacenter como Railway), o comportamento é:

1. Tenta o placeholder exato conhecido (`"Search matches..."`), depois um placeholder genérico
   em outros idiomas, depois qualquer `input` visível dentro de `header`/`nav`/`[role="search"]`
   (`findSearchInput`, ordem de confiança decrescente).
2. Se nada funcionar, recarrega a página do zero e tenta tudo de novo (até 2 tentativas no
   total) — cobre tanto uma lentidão pontual quanto um desafio anti-bot que às vezes passa na
   segunda carga.
3. Se ainda assim falhar, lança `SearchBoxNotFoundError` (`errors.js`) com diagnóstico: título da
   página, URL final (após redirects), `document.readyState`, quantidade de elementos em
   `<body>`/`<script>`, contagem de requisições de rede iniciadas/concluídas/pendentes
   (`trackRequests`) e se algum indício textual de bloqueio/desafio (Cloudflare, PerimeterX,
   DataDome etc.) foi encontrado no HTML — nunca só a mensagem genérica de timeout do Playwright
   (ver `diagnosePageState`). Esse diagnóstico é o que aparece em `results[].error` na resposta de
   `/api/discover/batch`, e a mensagem final já classifica automaticamente o cenário mais
   provável: rede travada (poucas requisições concluídas, muitas pendentes — sinal de conexões
   sendo seguradas sem resposta, diferente de um 403 explícito), SPA travada no meio da
   inicialização (`readyState` nunca chega a `"complete"` mesmo com requisições concluídas), ou
   carregamento normal com layout/seletor desatualizado (tudo concluiu e terminou de carregar, mas
   nenhum seletor bateu).

`browserSession.js` também fixa `locale: 'en-US'`, `timezoneId` e o header `Accept-Language`,
desliga `navigator.webdriver` via `--disable-blink-features=AutomationControlled`, usa
`--disable-dev-shm-usage` (evita degradação do Chromium em containers Docker com `/dev/shm`
pequeno) e aborta requests de imagem/mídia/fonte via `page.route()` — nenhuma dessas mitigações
tem custo/risco, mas nenhuma delas resolveu sozinha um caso real visto em produção (Railway) com
CPU do serviço praticamente ociosa durante a falha, o que descarta lentidão de renderização por
falta de CPU como causa única.

Depuração real em produção, em ordem: (1) CPU do serviço praticamente zerada durante a falha
descartou "renderização lenta por falta de CPU"; (2) o diagnóstico de rede (`trackRequests`)
mostrou só **1 requisição no total**, concluída, `readyState="complete"`; (3) o HTML capturado
(`htmlSnippet`) revelou a causa real: `<pre>{"error": {"code": 403, "reason": "Forbidden"}}</pre>`
— a **própria home** (`https://www.sofascore.com/`, não um endpoint de API) devolvendo HTTP 403
para o IP do servidor. Um bloqueio de verdade, só que agora no domínio inteiro, não só em
`/api/v1/search/*` como antes.

Por isso `searchTournamentsViaUI` agora checa o status HTTP da navegação principal direto
(`response.ok()`/`response.status()`) **antes** de gastar tempo procurando a caixa de busca — se a
home já veio bloqueada, não adianta esperar 45s por um elemento que nunca vai aparecer, e a 2ª
tentativa (reload) é pulada de propósito: recarregar contra um bloqueio de IP ativo não muda nada,
só gera mais tráfego para um host que já está bloqueando essa origem. O erro final nesse caso é
imediato e inequívoco (`SearchBoxNotFoundError` com `details.httpStatus` preenchido), em vez de
esperar os 90s completos das duas tentativas para só então relatar um diagnóstico por heurística.

Isso é um problema de **reputação de IP**, não de código — nenhuma técnica de "parecer humano"
(digitação lenta, mouse, cookies) contorna um bloqueio a nível de servidor/WAF. Se acontecer com
frequência, as opções são: espaçar mais as descobertas (menos requisições por período reduz a
chance de re-acionar o bloqueio), aguardar o bloqueio expirar (a maioria é temporária), ou rotear
a descoberta por um IP de saída diferente (proxy dedicado) do IP usado pelo coletor principal —
assim uma descoberta bloqueada não arrisca a reputação do IP que faz a coleta de partidas.

## Integração com o coletor principal

O Discovery Engine **não importa** nada de `collector/`, e o coletor **não importa** nada de
`discovery/` — o acoplamento entre os dois é feito só pelo servidor HTTP, nunca por chamada de
função direta entre os módulos:

```
server/discoveryService.js#runDiscovery(Batch)   → chama discovery.discoverTournament()
        │  devolve { matches: [{ eventId, url, ... }] } (já anotado com alreadyImported)
        ▼
Admin > Coleta Automática (AdminColeta.tsx)       → usuário revisa e seleciona as partidas
        │  POST /api/collect/batch  { matches: [{ url, eventId, kickoff, status }] }
        ▼
server/jobQueue.js#enqueueBatch                   → computePriority() + enfileira um job por URL
        │
        ▼
collector/collector.js#processMatch(url, ...)     → mesmo caminho de qualquer job da fila
```

Esse desacoplamento é intencional (o mesmo espírito do protótipo original de onde este módulo foi
portado, que também não fazia o Discovery Engine chamar o coletor diretamente): o coletor
continua recebendo só uma URL por job, sem saber que ela veio de uma descoberta, e o Discovery
Engine pode evoluir, ser testado ou até ser reaproveitado por outro projeto sem nenhuma mudança em
`collector/collector.js`, `server/jobQueue.js` ou `collector/browser.js`. (`collector/queue.js` é
um utilitário de fila do protótipo original que não está ligado a este fluxo — quem enfileira jobs
de coleta neste projeto é `server/jobQueue.js`.)

## Pontos de extensão

A arquitetura foi desenhada para crescer sem precisar ser refeita:

- **Descobrir todos os campeonatos disponíveis**: novo método em `tournamentService.js` (ex.:
  `listAllTournaments()`), reaproveitando `browserSession`/`cache` existentes.
- **Descobrir todas as temporadas de um campeonato**: já existe —
  `seasonService.listSeasons(session, tournament)` devolve todas, `findSeason` só escolhe uma.
- **Descobrir automaticamente novas temporadas**: comparar `listSeasons()` mais recente com o
  cache anterior; uma temporada com `id` novo é candidata a "temporada nova".
- **Descoberta em lote de dezenas de campeonatos**: passe `{ session }` (uma `DiscoverySession`
  já aberta, ver `discovery/index.js`) para `discoverTournament` em cada chamada do lote — reusa
  a mesma aba/navegador em vez de abrir um Chromium por competição (ver
  `server/discoveryService.js#runDiscoveryBatch` para o exemplo real usado pela página de
  admin). Sem esse parâmetro, o comportamento é o original: cada chamada abre/fecha sua própria
  sessão.
- **Alimentar automaticamente o coletor sem passar pela página Admin**: um processo agendado
  (cron/scheduler) pode chamar `runDiscoveryBatch` (`server/discoveryService.js`) diretamente e
  enfileirar as partidas retornadas via `jobQueue.enqueueBatch` (`server/jobQueue.js`), reusando
  exatamente o mesmo caminho que a página Admin usa hoje — sem precisar de uma requisição HTTP.

## Limitações conhecidas / como adaptar

- **Estrutura da busca por UI**: `browserSearch.js` assume que os resultados da caixa de
  pesquisa são links `<a href="/{sport}/tournament/{countrySlug}/{slug}/{id}">` com 4 `<span>`
  filhos (nome, seguidores, país, esporte), e que o campo de busca tem um placeholder contendo
  "search matches" (case-insensitive). Se o Sofascore reestruturar essa página, ajuste
  `RESULT_HREF_RE`/`SEARCH_PLACEHOLDER_RE` e `extractRawCandidates()` nesse arquivo — nenhum
  outro módulo depende da estrutura exata da página de busca.
- **URL da partida sem `customId`**: quando o evento não traz `customId` (campo curto usado nas
  URLs reais do Sofascore), `normalizers.buildMatchUrl` cai para o `eventId` numérico como
  último segmento da URL (`urlIsFallback: true` no item da fila). Essa URL abre a partida
  normalmente, mas não é a URL "canônica" que o navegador mostraria. Se isso for um problema
  para o coletor, o ponto de ajuste é `buildMatchUrl` em `normalizers.js`.
- **`customId` pode ser reaproveitado entre partidas diferentes**: confirmado com dados reais —
  o mesmo `customId` (ex.: `Uskb`) pode identificar o jogo de ida e o de volta entre os mesmos
  times na mesma temporada, e até partidas de temporadas diferentes (ex.: Bournemouth x Liverpool
  usa `Uskb` em 2025/26 **e** em 2026/27). Por isso toda URL gerada aqui termina em
  `#id:{eventId}` — `eventId` é o único campo garantidamente único. O coletor
  (`src/collector.js`) sabe ler esse fragmento antes de abrir a página para não travar na
  partida "dona" atual do `customId` caso ela carregue primeiro (ver README raiz, "Organização
  por temporada"). Se algum outro consumidor for feito para essas URLs, ele também precisa
  respeitar esse fragmento — não é cosmético.
- **Competições sem "rodada"**: fases de mata-mata costumam não ter rodadas numeradas. Nesses
  casos, `roundsService` devolve lista vazia e `matchesService.discoverAllViaPagination` assume,
  via paginação nativa da API (`events/last/{page}` e `events/next/{page}`).
- **Qualquer mudança de caminho da API**: o único arquivo que precisa ser tocado é
  `endpoints.js` — nenhum serviço constrói caminhos por conta própria.
- **Projeto dentro de uma pasta sincronizada (OneDrive/Dropbox/etc.)**: se o processo de
  sincronização bloquear `queue/*.json` no momento exato de uma leitura, `queueStore.loadQueue`
  registra um **aviso explícito** (nunca falha silenciosamente) e trata a fila como vazia nessa
  execução — o que recriaria os itens como `PENDING` mesmo já tendo sido processados antes. Se
  esse aviso aparecer nos logs, rode a descoberta de novo (o cache best-effort em `cache.js`,
  por outro lado, trata o mesmo tipo de erro como um simples cache miss, sem aviso, porque nunca
  é a fonte de verdade).
