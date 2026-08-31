import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, '..');

function toBool(value, fallback) {
  if (value === undefined) return fallback;
  return ['1', 'true', 'yes'].includes(String(value).toLowerCase());
}

function toInt(value, fallback) {
  const parsed = Number.parseInt(value, 10);
  return Number.isNaN(parsed) ? fallback : parsed;
}

const config = {
  // Pasta onde cada partida será salva em matches/{temporada}/{matchId}/... — a subpasta de
  // temporada é determinada a partir dos próprios dados da partida (ver collector/saver.js#seasonFolderFor);
  // quando não é possível identificá-la, a partida cai direto em matches/{matchId}/.
  outputDir: process.env.SOFASCORE_OUTPUT_DIR
    ? path.resolve(process.env.SOFASCORE_OUTPUT_DIR)
    : path.join(projectRoot, 'matches'),

  // A captura via CDP (Network.responseReceived / Network.getResponseBody) só é usada no Chromium.
  browserType: 'chromium',

  // Executa sem interface gráfica. Use SOFASCORE_HEADLESS=false para depurar visualmente.
  headless: toBool(process.env.SOFASCORE_HEADLESS, true),

  // 'debug' | 'info' | 'warn' | 'error' | 'silent'
  logLevel: process.env.SOFASCORE_LOG_LEVEL || 'info',

  // Quantas partidas processar simultaneamente (cada uma em sua própria aba/contexto).
  concurrency: toInt(process.env.SOFASCORE_CONCURRENCY, 1),

  timeouts: {
    navigation: toInt(process.env.SOFASCORE_NAV_TIMEOUT, 45000),
    tabClick: 8000,
    selector: 10000,
  },

  delays: {
    // Espera após o carregamento inicial da página, antes de navegar pelas abas.
    afterLoad: 2000,
    // Espera entre o clique em cada aba, para dar tempo das requisições dispararem.
    betweenTabs: 1200,
    // Espera final após percorrer todas as abas, para capturar respostas em atraso.
    trailingNetwork: 2500,
  },

  network: {
    // Sufixo de host cujas respostas JSON nos interessam (a API é servida a partir do próprio
    // www.sofascore.com em /api/v1/..., mas o sufixo também aceita um eventual subdomínio
    // dedicado, ex.: api.sofascore.com). Ajustar aqui caso a Sofascore troque de domínio.
    apiHostPattern: 'sofascore.com',
    // Salva também endpoints não mapeados em CATEGORY_FILENAMES (matches/{id}/misc/*.json).
    saveUnknownEndpoints: true,
    // Base para a busca direta do endpoint da partida (usada para garantir a captura da
    // categoria "match", da qual depende a organização em matches/{temporada}/ — ver
    // collector/collector.js e collector/saver.js#seasonFolderFor).
    baseUrl: 'https://www.sofascore.com',
  },

  tabs: {
    enabled: true,
    // Nomes (PT/EN) usados para localizar as abas por texto/role, sem depender de posição.
    names: [
      'Statistics', 'Estatísticas',
      'Lineups', 'Escalações',
      'H2H',
      'Standings', 'Classificação',
      'Odds',
      'Comments', 'Comentários',
    ],
    // Clica em cada jogador da escalação tentando forçar a chamada do endpoint de estatísticas
    // individuais. Desligado por padrão (mais lento e, na prática, as estatísticas por jogador
    // já vêm embutidas no endpoint de lineups — ver collector/parser.js#extractPlayersFromLineups).
    expandPlayerStats: toBool(process.env.SOFASCORE_EXPAND_PLAYERS, false),
  },

  userAgent:
    process.env.SOFASCORE_USER_AGENT ||
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',

  // ── server/ (fila, worker pool, API-first, cache, métricas) ──────────────────────────────
  // Único lugar de configuração para o servidor web (server/) — nada deve ler process.env
  // diretamente fora daqui para essas opções (ver README.md, seção "Configuração").
  server: {
    port: toInt(process.env.SCRAPER_PORT, 4310),
    apiKey: process.env.SCRAPER_API_KEY || null,
    allowedOrigin: process.env.SCRAPER_ALLOWED_ORIGIN || '*',
    // Navegador é lançado sob demanda e desligado após a fila ficar vazia por este tempo (ms).
    idleShutdownMs: toInt(process.env.SCRAPER_IDLE_SHUTDOWN_MS, 5 * 60 * 1000),
  },

  // "Modo Ao Vivo" — re-coleta automática das partidas que o admin marcou (matches.live_tracking_enabled,
  // ver AdminColeta.tsx), sem precisar clicar em "Coletar" a cada atualização. Desligado por
  // padrão (mesmo espírito de jsonApi.enabled) — só liga conscientemente via env var no Railway
  // (ver server/livePolling.js). Padrão de 90s (não 60s) é deliberado: bloqueio 403 "challenge" da
  // Sofascore observado em produção com 60s — repetir os mesmos poucos IDs com tanta frequência,
  // pra sempre, é um padrão fácil de reconhecer como automação; 90s + o escalonamento/aquecimento
  // de livePolling.js dão uma margem de segurança maior sem perder o "quase tempo real".
  livePolling: {
    enabled: toBool(process.env.LIVE_POLLING_ENABLED, false),
    intervalMs: toInt(process.env.LIVE_POLLING_INTERVAL_MS, 90 * 1000),
  },

  queue: {
    // Quantas páginas (abas) do MESMO Chromium podem coletar partidas ao mesmo tempo — nunca
    // abre um segundo navegador, só distribui trabalho entre abas do único Browser ativo.
    maxConcurrentPages: toInt(process.env.MAX_CONCURRENT_PAGES, 4),
    // Máximo de jobs aguardando na fila; além disso, novas solicitações são rejeitadas com erro
    // (proteção contra uma descoberta gigante engasgar o servidor).
    sizeLimit: toInt(process.env.QUEUE_SIZE_LIMIT, 5000),
    // Tentativas extras por job após uma falha completa (esgotado o retry interno do Resilience
    // Engine dentro de uma tentativa) — backoff curto e fixo (1s, 2s, 4s...), diferente do
    // backoff do Resilience Engine (mais longo, pensado para pacing anti-bot entre partidas).
    maxRetries: toInt(process.env.MAX_RETRIES, 3),
    retryBaseDelayMs: toInt(process.env.QUEUE_RETRY_BASE_DELAY_MS, 1000),
  },

  jsonApi: {
    // Desligado por padrão: quando true, tenta capturar cada categoria navegando direto aos
    // endpoints /api/v1/... da Sofascore (mesma técnica de discovery/browserSession.js — ainda
    // um navegador real via CDP, nunca fetch/axios cru) antes de cair para a navegação por abas
    // na página humana da partida. Mais rápido, mas navegar direto para uma URL de API — sem
    // nunca ter carregado a página humana antes, sem referrer — é um padrão mais fácil de
    // distinguir de um visitante real do que carregar a página e clicar nas abas (tabs.js), que
    // é o único caminho usado com este flag desligado. Ligue só se tiver confirmado que isso não
    // aumenta bloqueios no seu ambiente.
    enabled: toBool(process.env.ENABLE_JSON_API, false),
  },
  playwrightFallback: {
    // Quando false, desativa o fallback de navegação por abas — só use se tiver certeza de que
    // ENABLE_JSON_API cobre tudo que você precisa (partidas sem eventId conhecido não seriam
    // coletadas de jeito nenhum).
    enabled: toBool(process.env.ENABLE_PLAYWRIGHT, true),
  },

  cache: {
    // TTL (ms) do cache em memória de times/jogadores/competições/temporadas (ver sync/cache.js)
    // — evita reconsultar o Supabase a cada partida de um mesmo lote.
    ttlMs: toInt(process.env.CACHE_TTL, 10 * 60 * 1000),
  },

  // Coleta de odds do Oddspedia (scraper/oddspedia/) — nunca lança navegador próprio; sempre se
  // CONECTA via CDP a um Chrome comum aberto manualmente pelo admin (ver oddspedia/cdpSession.js
  // e o plano da feature). Um Chromium lançado por automação (mesmo este próprio Playwright, com
  // headless:false) é detectado pelo Cloudflare Managed Challenge desta instância e entra em
  // loop de verificação infinito — confirmado por teste; só um Chrome iniciado por um humano de
  // verdade passa.
  oddspedia: {
    cdpEndpoint: process.env.ODDSPEDIA_CDP_ENDPOINT || 'http://localhost:9222',
    // Nomes como aparecem em "bookie_name" na resposta da API (comparação case-insensitive,
    // substring) — só estas casas têm suas odds/movimentos coletados.
    targetBookmakers: (process.env.ODDSPEDIA_BOOKMAKERS || 'bet365')
      .split(',').map((s) => s.trim().toLowerCase()).filter(Boolean),
  },
};

export default config;
