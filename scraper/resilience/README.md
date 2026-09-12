# Resilience Engine

Módulo independente e reutilizável que adiciona um comportamento de navegação semelhante ao
de um usuário humano a qualquer coletor baseado em Playwright: rate limiting, delays
aleatórios, rotação de User-Agent, sessão persistente, retry com backoff exponencial e
controle de concorrência — tudo atrás de uma única classe (`ResilienceEngine`) e uma
configuração centralizada.

Vive em `src/resilience/` e **não depende de nenhum outro arquivo do projeto** (apenas de
`playwright` como peer, via os objetos `Browser`/`BrowserContext`/`Page` que você já tem em
mãos). Isso significa que a pasta inteira pode ser copiada para outro coletor Playwright sem
trazer nada além dela mesma.

## Por que existe

Um coletor "ingênuo" abre um navegador novo, dispara requisições no ritmo máximo que a rede
permite, sempre com o mesmo fingerprint, e desiste na primeira falha. Isso é fácil de
identificar e bloquear. O Resilience Engine resolve isso adicionando, de forma configurável:

- **Ritmo variável**: nunca dois delays idênticos, nunca mais que N partidas por minuto/hora.
- **Fingerprint estável por sessão**: um único User-Agent e um único contexto de navegador
  (com cookies/localStorage acumulados) por execução, em vez de "nascer do zero" a cada
  partida.
- **Tolerância a falhas transitórias**: timeouts, quedas de rede e respostas HTTP 403/429/5xx
  não derrubam a coleta — são tratados com novas tentativas espaçadas exponencialmente.

## Arquitetura

```
src/resilience/
├── config.js       # Configuração central + merge de overrides + leitura de env vars
├── logger.js        # Logger próprio (colorido, com nível), isolado do logger do coletor
├── delay.js          # Primitivas: randomInt, sleep, randomDelay
├── userAgent.js      # Lista de User-Agents + seleção aleatória
├── rateLimiter.js    # Janelas deslizantes (por minuto/hora) + delay entre partidas
├── retry.js           # withRetry() com backoff exponencial + jitter, RetryableError
├── session.js         # BrowserContext persistente com User-Agent fixo por sessão
├── index.js            # Fachada ResilienceEngine, une tudo acima
└── README.md           # este arquivo
```

Cada arquivo faz uma coisa e não conhece os outros módulos do coletor — só `index.js` (a
fachada) os conecta. Isso mantém baixo acoplamento e alta coesão: você pode, por exemplo,
usar só `retry.js` em outro contexto sem trazer o resto.

## Uso básico

```js
import { chromium } from 'playwright';
import { ResilienceEngine } from './src/resilience/index.js';

const engine = new ResilienceEngine({
  MAX_MATCHES_PER_MINUTE: 8,
  MAX_MATCHES_PER_HOUR: 250,
});

const browser = await chromium.launch({ headless: true });

for (const url of urls) {
  const release = await engine.acquireSlot();        // controle de concorrência
  try {
    await engine.beforeMatch();                        // rate limiter (min/hora)

    await engine.runWithRetry(async () => {              // retry + backoff exponencial
      const context = await engine.session.ensureContext(browser); // sessão persistente
      const page = await context.newPage();

      await engine.microDelay('MICRO_DELAY_BEFORE_OPEN');
      const response = await page.goto(url);
      if (engine.isRetryableStatus(response.status())) {
        throw new Error(`HTTP ${response.status()}`); // ou lance um RetryableError
      }
      await engine.microDelay('MICRO_DELAY_AFTER_OPEN');

      // ...capturar dados...
      await page.close();
    }, `Partida ${url}`);
  } finally {
    release();
  }
  await engine.afterMatch();                            // delay humanizado até a próxima
}

await engine.session.close();
await browser.close();
```

### Como está integrado neste projeto

O coletor principal (`src/collector.js`, `src/browser.js`, `src/tabs.js`, `src/queue.js`)
recebe o engine como um parâmetro **opcional** (`options.resilience`). A lógica de
captura/classificação/gravação de JSON não foi alterada em nenhuma linha — o engine apenas
envolve os pontos de navegação (abrir a partida, clicar em abas, obter contexto do
navegador) com rate limiting, delays e retry.

Em `index.js` (raiz do projeto), o engine é criado e injetado automaticamente:

```js
const resilience = new ResilienceEngine();
const queue = new MatchQueue(browser, { resilience });
```

Para desativar e voltar ao comportamento original (sem rate limiting/retry/delays), rode com:

```bash
RESILIENCE_ENABLED=false node index.js "https://www.sofascore.com/football/match/..."
```

## Rate Limiter (`rateLimiter.js`)

Controla a velocidade da coleta com **duas janelas deslizantes independentes**, calculadas a
partir dos timestamps reais de início de cada partida (não é um contador fixo por intervalo
fixo, que reiniciaria de forma previsível a cada minuto):

- `MAX_MATCHES_PER_MINUTE`: nenhuma janela de 60s pode conter mais que N partidas iniciadas.
- `MAX_MATCHES_PER_HOUR`: idem para uma janela de 1h.

`engine.beforeMatch()` chama `rateLimiter.acquire()`, que bloqueia até haver uma vaga; se o
limite estiver estourado, calcula exatamente quantos ms faltam para a entrada mais antiga
"sair" da janela e aguarda esse tempo (logando o motivo).

Além disso, `engine.afterMatch()` chama `rateLimiter.waitBetweenMatches()`, que aguarda um
valor aleatório entre `MIN_DELAY` e `MAX_DELAY` — sempre um número diferente, nunca um
intervalo fixo — antes de liberar a próxima partida.

## Delays inteligentes (`delay.js` + micro-delays da config)

`randomDelay(min, max, { enabled, logger, label })` é a primitiva usada em todos os pontos de
pausa curta durante a navegação de uma única partida:

| Ponto | Config | Quando é chamado |
|---|---|---|
| Antes de abrir a partida | `MICRO_DELAY_BEFORE_OPEN` | `collector.js`, antes de `goToMatch` |
| Depois que a página carrega | `MICRO_DELAY_AFTER_OPEN` | `collector.js`, depois de `goToMatch` |
| Antes de clicar em uma aba | `MICRO_DELAY_BEFORE_TAB` | `tabs.js`, antes de cada `tab.click()` |
| Depois que a aba carrega | `MICRO_DELAY_AFTER_TAB` | `tabs.js`, depois de cada `tab.click()` |

Se `ENABLE_RANDOM_DELAYS` for `false`, esses pontos são simplesmente pulados (0 ms) — o
engine nunca substitui um delay aleatório por um valor fixo.

## Rotação de User-Agent (`userAgent.js` + `session.js`)

`USER_AGENTS` é uma lista com entradas recentes de Chrome (Windows, Linux, macOS) e Edge
(Windows). `pickRandomUserAgent()` sorteia uma entrada.

O sorteio acontece **uma única vez por sessão**, dentro de `ResilientSession.ensureContext()`
— a primeira vez que qualquer partida da execução atual precisa de um `BrowserContext`. Esse
mesmo User-Agent é reaproveitado em todas as partidas seguintes da mesma execução, porque
trocar de User-Agent no meio de uma sessão com cookies já estabelecidos é, na prática, um
sinal de automação mais forte do que simplesmente não rotacionar.

Para rotacionar de fato, basta reiniciar o processo (ou instanciar um novo
`ResilienceEngine`) — cada execução sorteia um User-Agent novo se `USER_AGENT_ROTATION` for
`true` (padrão). Com `USER_AGENT_ROTATION: false`, nenhum User-Agent é forçado pelo engine
(o navegador usa o padrão do Playwright ou o que for passado em `contextOptions.userAgent`).

### Adicionando novos User-Agents

Edite `src/resilience/userAgent.js` e acrescente strings nos arrays já existentes
(`CHROME_WINDOWS`, `CHROME_LINUX`, `CHROME_MACOS`, `EDGE_WINDOWS`) ou crie um novo array e
inclua-o no spread de `USER_AGENTS`. Nenhuma outra parte do engine depende do tamanho, da
ordem ou da origem dessa lista.

## Sessão persistente (`session.js`)

`ResilientSession` mantém **um único `BrowserContext`** vivo durante toda a execução, criado
sob demanda na primeira chamada de `ensureContext(browser)`. Cada partida abre apenas uma
nova aba (`context.newPage()`) dentro desse contexto e a fecha ao terminar — o contexto (e,
com ele, cookies/localStorage/sessionStorage) permanece de pé até `session.close()` ser
chamado explicitamente (feito automaticamente no encerramento do `index.js`).

Isso substitui o padrão anterior de "um `browser.newContext()` novo por partida" apenas
quando o engine está presente; sem ele, `src/browser.js` volta a criar um contexto isolado
por partida (comportamento original, preservado para uso sem o Resilience Engine).

## Retry inteligente e Backoff exponencial (`retry.js`)

`withRetry(fn, { config, logger, label })` executa `fn` e, se ela lançar um erro
"retryável", tenta de novo — até `MAX_RETRIES` vezes — aguardando um tempo crescente entre
tentativas:

```
tentativa 1 → RETRY_BASE_DELAY_MS         (padrão: 30s)
tentativa 2 → RETRY_BASE_DELAY_MS × 2      (60s)
tentativa 3 → RETRY_BASE_DELAY_MS × 4      (120s)
tentativa 4 → RETRY_BASE_DELAY_MS × 8      (240s)
tentativa 5 → RETRY_BASE_DELAY_MS × 16     (480s)
```

Cada espera recebe também um jitter aleatório de `± RETRY_JITTER_RATIO` (padrão 20%), para
que múltiplas coletas em paralelo não retomem exatamente no mesmo segundo.

Um erro é considerado retryável (`isRetryable()`) quando:

- é uma instância de `RetryableError` (lançado manualmente, ex.: após checar
  `engine.isRetryableStatus(response.status())`);
- tem um campo `.status` presente em `RETRYABLE_HTTP_STATUS` (`403, 429, 500, 502, 503, 504`
  por padrão);
- "parece" um erro de navegação/timeout do Playwright (`TimeoutError`, `net::ERR_*`,
  "Navigation failed", "Target closed", "disconnected", etc.).

Se `ENABLE_BACKOFF` for `false`, as tentativas continuam acontecendo (até `MAX_RETRIES`), mas
sem esperar entre elas. Se o erro não for retryável, ou o limite de tentativas for atingido,
o erro original é relançado — cabe ao chamador (no coletor, `collector.js`) decidir o que
fazer (aqui: registrar a falha e seguir para a próxima partida, sem derrubar o processo).

## Erros HTTP temporários

`engine.isRetryableStatus(status)` verifica se um código HTTP está em
`RETRYABLE_HTTP_STATUS`. Em `src/browser.js`, a resposta da navegação principal é checada
logo após `page.goto()`: se o status estiver na lista, um `RetryableError` é lançado, o que
aciona automaticamente o fluxo de retry + backoff descrito acima.

## Controle de concorrência (`MAX_PARALLEL_MATCHES`)

`engine.acquireSlot()` retorna uma função `release()` assim que houver uma vaga livre,
respeitando `MAX_PARALLEL_MATCHES`. É um semáforo simples e independente de qualquer fila
específica — aumentar `MAX_PARALLEL_MATCHES` no futuro (para processar várias partidas ao
mesmo tempo, cada uma em sua própria aba) não exige nenhuma mudança de código, só de
configuração.

Neste projeto, `src/queue.js` já usa `resilience.config.MAX_PARALLEL_MATCHES` como limite de
workers simultâneos quando o engine está presente (em vez de `config.concurrency`).

## Logs

O engine tem seu próprio logger (`logger.js`), com o prefixo `[Resilience]`, para que suas
mensagens fiquem claramente distinguíveis das do coletor no terminal:

```
[Resilience] [INFO] Sessão iniciada.
[Resilience] [INFO] User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) ... Chrome/128.0.0.0 ...
[Resilience] [DEBUG] Delay (MICRO_DELAY_BEFORE_TAB): 842 ms
[Resilience] [WARN] Retry #2 — Partida https://...: HTTP 503 ao abrir ...
[Resilience] [INFO] Esperando 62 segundos antes da nova tentativa...
[Resilience] [INFO] Coleta retomada.
[Resilience] [INFO] Delay: 5423 ms
```

O nível é controlado por `LOG_LEVEL` (`debug`, `info`, `warn`, `error`, `silent`), assim como
o `logLevel` do coletor principal, mas de forma independente.

## Configuração

Tudo fica em [`config.js`](config.js), com valores padrão e overrides por variável de
ambiente:

| Campo | Variável de ambiente | Padrão | Descrição |
|---|---|---|---|
| `HEADLESS` | — | `false` | Usado apenas se o engine lançar o navegador (uso standalone); neste projeto, quem controla é `SOFASCORE_HEADLESS` (`src/config.js`) |
| `MIN_DELAY` | `RESILIENCE_MIN_DELAY` | `3000` | Menor espera (ms) entre partidas |
| `MAX_DELAY` | `RESILIENCE_MAX_DELAY` | `8000` | Maior espera (ms) entre partidas |
| `MAX_RETRIES` | `RESILIENCE_MAX_RETRIES` | `5` | Tentativas extras por partida antes de desistir |
| `MAX_PARALLEL_MATCHES` | `RESILIENCE_MAX_PARALLEL_MATCHES` | `1` | Partidas processadas simultaneamente |
| `MAX_MATCHES_PER_MINUTE` | `RESILIENCE_MAX_MATCHES_PER_MINUTE` | `8` | Teto por janela de 60s |
| `MAX_MATCHES_PER_HOUR` | `RESILIENCE_MAX_MATCHES_PER_HOUR` | `250` | Teto por janela de 1h |
| `USER_AGENT_ROTATION` | `RESILIENCE_UA_ROTATION` | `true` | Sorteia um UA por sessão |
| `ENABLE_BACKOFF` | `RESILIENCE_ENABLE_BACKOFF` | `true` | Espera entre tentativas de retry |
| `ENABLE_RANDOM_DELAYS` | `RESILIENCE_ENABLE_RANDOM_DELAYS` | `true` | Ativa os micro-delays de navegação |
| `RETRY_BASE_DELAY_MS` | `RESILIENCE_RETRY_BASE_DELAY_MS` | `30000` | Base do backoff exponencial |
| `RETRY_JITTER_RATIO` | — | `0.2` | Variação aleatória (±) aplicada ao backoff |
| `RETRYABLE_HTTP_STATUS` | — | `[403,429,500,502,503,504]` | Códigos HTTP tratados como temporários |
| `MICRO_DELAY_*` | — | ver `config.js` | Faixas `{min,max}` dos micro-delays de navegação |
| `LOG_LEVEL` | `RESILIENCE_LOG_LEVEL` | `info` | Nível de log do engine |

### Alterando parâmetros

Duas formas, que podem ser combinadas:

1. **Variáveis de ambiente** (bom para ajustes pontuais sem tocar em código):

   ```bash
   RESILIENCE_MAX_MATCHES_PER_MINUTE=4 RESILIENCE_MAX_RETRIES=3 node index.js "https://..."
   ```

2. **Overrides no construtor** (bom para uso programático/embutido em outro projeto):

   ```js
   const engine = new ResilienceEngine({
     MAX_MATCHES_PER_MINUTE: 4,
     MICRO_DELAY_BEFORE_TAB: { min: 200, max: 900 },
   });
   ```

   `mergeConfig()` faz um merge raso no nível superior e um merge dedicado para os objetos
   `MICRO_DELAY_*`, então você pode sobrescrever só o `max` de um deles sem perder o `min`
   padrão.

## Reuso em outro coletor Playwright

Copie a pasta `src/resilience/` inteira para o novo projeto. Ela não importa nada de fora de
si mesma — todos os `import`s dentro da pasta são relativos a arquivos dela própria. No novo
projeto, importe `ResilienceEngine` de `./resilience/index.js` (ou o caminho correspondente)
e siga o exemplo de "Uso básico" acima, adaptando `engine.runWithRetry(...)` para envolver a
sua própria lógica de navegação/captura.
