# Coleta de odds do Oddspedia

Preenche `match_market_odds` (abertura/máxima/mínima/fechamento por mercado) automaticamente,
pra partidas **já cadastradas no EntreOdds** — sem precisar mais colar JSON manualmente na aba
Mercados da Central de Inteligência. Controlado pela mesma página **Admin → Coleta Automática**
(`/admin/coleta`) do Sofascore, numa seção própria "Odds — Oddspedia".

## Por que isso só roda local (nunca deployado numa nuvem separada)

Ao contrário do scraper do Sofascore — que lança um Chromium headless próprio e roda sozinho
num container —, o Oddspedia bloqueia qualquer navegador lançado por automação (Cloudflare
Managed Challenge entra em loop infinito mesmo com `headless:false`). A única forma que
funciona é **conectar** (`connectOverCDP`) num Chrome comum, de verdade, que um humano abriu
manualmente — nunca lançar um novo.

Isso significa que o Chrome real e o servidor deste scraper **precisam estar na mesma
máquina** (o endereço de conexão é sempre `localhost:9222`). Se um dia o servidor for
deployado num VPS/Railway separado do seu computador, "localhost" ali vai apontar pro
container, não pro seu Chrome — não vai funcionar sem manter um Chrome real (com display)
rodando naquele mesmo host, o que é bem mais trabalho do que vale a pena por enquanto. Por
isso, por decisão consciente, **este scraper roda só localmente**, do seu computador, quando
você quiser coletar.

## Passo a passo

### 1. Abrir o Chrome manualmente com o debug port

Feche todas as janelas do Chrome primeiro (senão ele reaproveita um processo já aberto sem a
flag). Depois abra assim:

**Windows** (PowerShell ou `Executar`):
```
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\chrome-oddspedia-profile"
```

`--user-data-dir` aponta pra um perfil separado do seu perfil pessoal (evita conflito e mantém
o login do Oddspedia salvo entre sessões — só precisa logar de novo se limpar essa pasta).

Navegue até `https://oddspedia.com`, faça login (se tiver conta) e, se aparecer o desafio do
Cloudflare, resolva manualmente uma vez. Depois disso pode navegar livremente — inclusive pra
outras abas, não precisa ficar na aba do Oddspedia.

### 2. Subir o servidor do scraper local

```bash
cd scraper
npm run dev
```

Confirme no `.env` que `ODDSPEDIA_CDP_ENDPOINT=http://localhost:9222` e
`ODDSPEDIA_BOOKMAKERS=bet365` estão definidos (ver `.env.example`) — sem `SCRAPER_API_KEY`
definida, tudo bem, é o modo padrão pra uso local.

### 3. No site, abrir Admin → Coleta Automática

Confirme que a página aponta pro `http://localhost:4310` (mesmo scraper que já usa pro
Sofascore — engrenagem no topo da página). Role até a seção **"Odds — Oddspedia"**:

- O badge no topo mostra **"Chrome conectado"** (verde) ou **"Chrome desconectado"** (vermelho)
  — se estiver desconectado, confira se o Chrome do passo 1 ainda está aberto.
- **Escolha o campeonato** (lista dos já cadastrados no EntreOdds) e cole a **URL dele no
  Oddspedia** (ex.: `https://oddspedia.com/br/futebol/brasil/brasileirao-serie-a`) — só
  precisa colar uma vez por campeonato, fica salva.
- **"Buscar partidas"** — abre a página do campeonato no seu Chrome, lista as partidas
  encontradas lá e tenta casar cada uma com uma partida já cadastrada no EntreOdds (por nome de
  time — nunca por aproximação, então times com nome bem diferente do cadastrado, ex. "Clube do
  Remo" vs. "Remo", aparecem como sem correspondência e não entram pra seleção automática).
- Revise a lista, marque as partidas que quer coletar (as já casadas vêm pré-marcadas) e clique
  **"Coletar selecionadas"**.
- Acompanhe o progresso (via SSE, mesmo padrão do Sofascore). Se o Cloudflare pedir verificação
  no meio da coleta, o job avisa "aguardando verificação manual" — vá até o Chrome, resolva, a
  coleta continua sozinha.

### 4. Conferir o resultado

Central de Inteligência → partida → aba Mercados: os mercados coletados do bet365 (Fim de Jogo e,
quando a Oddspedia oferecer, 1º/2º Tempo — este último vira mercado próprio no catálogo, sufixado
com o período) aparecem preenchidos (badge "Completo"), com abertura/máxima/mínima/fechamento.

## Escopo desta versão

- Mercados de **Fim de Jogo, 1º Tempo e 2º Tempo** (o que a Oddspedia oferecer para cada um —
  ver `extractOffers` em `client.js`).
- Só **bet365** por padrão (`ODDSPEDIA_BOOKMAKERS` no `.env` aceita mais de uma, separadas por
  vírgula, se quiser estender).
- Rodar a coleta de novo pra uma partida já coletada **atualiza** os valores (não duplica) —
  útil pra pegar o movimento mais recente perto do apito inicial.
- Casamento de partida é sempre por nome de time exato (via `teamNamesMatch`), nunca fuzzy —
  partidas sem correspondência aparecem na lista mas não ficam pré-marcadas; conferir
  manualmente antes de marcar.

## Problemas comuns

- **"Chrome conectado" nunca aparece**: confirme que abriu o Chrome com a flag
  `--remote-debugging-port=9222` (não é o Chrome "normal" do dia a dia) e que nenhum outro
  processo já está usando essa porta.
- **Job de coleta falha com erro do Cloudflare**: o Chrome perdeu a sessão/cookie de
  verificação — volte pra alguma aba do Oddspedia nesse Chrome, resolva o desafio manualmente,
  rode a coleta de novo.
- **Coleta lenta na primeira vez de um campeonato**: normal — cada mercado/seleção novo
  precisa ser criado no catálogo (várias idas ao Supabase). Coletas seguintes, com o catálogo já
  populado, são bem mais rápidas.
