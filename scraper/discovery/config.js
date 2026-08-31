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

// Configuração central do Discovery Engine. Independente de `core/config.js` (usado pelo
// coletor) de propósito: este módulo deve poder ser extraído/reutilizado sem levar consigo
// nenhuma dependência do motor de coleta.
const config = {
  cache: {
    enabled: toBool(process.env.DISCOVERY_CACHE_ENABLED, true),
    // TTL padrão (ms) para campeonatos/temporadas/rodadas — dados que raramente mudam.
    ttl: toInt(process.env.DISCOVERY_CACHE_TTL, 6 * 60 * 60 * 1000), // 6h
    // TTL específico para partidas. Mais curto porque placares/status mudam com frequência
    // durante uma rodada em andamento.
    matchesTtl: toInt(process.env.DISCOVERY_CACHE_MATCHES_TTL, 15 * 60 * 1000), // 15min
    dir: process.env.DISCOVERY_CACHE_DIR
      ? path.resolve(process.env.DISCOVERY_CACHE_DIR)
      : path.join(projectRoot, 'cache', 'discovery'),
  },

  queue: {
    dir: process.env.DISCOVERY_QUEUE_DIR
      ? path.resolve(process.env.DISCOVERY_QUEUE_DIR)
      : path.join(projectRoot, 'queue'),
  },

  // Pasta onde os arquivos `urls_{campeonato}_{temporada}.txt` são salvos (ver urlExport.js) —
  // exportação simples (só a URL) derivada da fila, uma por competição+temporada, pronta para
  // o coletor consumir com `node index.js --file urls/urls_....txt`.
  urls: {
    dir: process.env.DISCOVERY_URLS_DIR
      ? path.resolve(process.env.DISCOVERY_URLS_DIR)
      : path.join(projectRoot, 'urls'),
  },

  // Delay (ms) entre navegações consecutivas do navegador, para reduzir a chance de bloqueio
  // por excesso de requisições (mesmo espírito do Resilience Engine do coletor, porém mais
  // simples pois a descoberta faz muito menos requisições que a coleta completa).
  discoveryDelay: toInt(process.env.DISCOVERY_DELAY, 1500),

  maxRetries: toInt(process.env.MAX_DISCOVERY_RETRIES, 3),

  // Quando true, a descoberta de partidas ignora o cache e sempre busca dados atualizados na
  // rede, permitindo detectar partidas novas em temporadas em andamento (ver queueBuilder.js
  // para a lógica de mesclagem incremental). Quando false, respeita o TTL normalmente —
  // recomendado para temporadas encerradas, onde nada mais muda.
  enableIncrementalDiscovery: toBool(process.env.ENABLE_INCREMENTAL_DISCOVERY, true),

  browser: {
    headless: toBool(process.env.DISCOVERY_HEADLESS, true),
    // 45s (não 30s): containers com CPU compartilhada/limitada (ex.: Railway) podem levar bem
    // mais tempo para a SPA do Sofascore hidratar do que uma máquina de desenvolvimento local —
    // ver browserSearch.js#findSearchInput e o bloqueio de imagens/fontes em
    // browserSession.js#open, que juntos tentam compensar isso sem precisar de um timeout maior
    // ainda, mas o timeout mais folgado é a rede de segurança final.
    navigationTimeout: toInt(process.env.DISCOVERY_NAV_TIMEOUT, 45000),
    // Tempo extra de espera após o carregamento da página para deixar as chamadas XHR/fetch
    // internas do site terminarem antes de considerarmos a captura de rede completa.
    settleTimeout: toInt(process.env.DISCOVERY_SETTLE_TIMEOUT, 2500),
    // Tempo máximo total esperando por uma resposta específica (endpoint) aparecer na captura
    // de rede antes de desistir e reportar erro para aquela etapa.
    responseTimeout: toInt(process.env.DISCOVERY_RESPONSE_TIMEOUT, 20000),
    userAgent:
      process.env.DISCOVERY_USER_AGENT ||
      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
  },

  network: {
    // Mesmo critério do coletor: aceito por sufixo de host, para tolerar subdomínios.
    apiHostPattern: 'sofascore.com',
    // Persiste em disco (cache/discovery/unknown/) qualquer endpoint capturado que não bata
    // com nenhuma regra conhecida em endpointRules.js — não para uso imediato, mas para
    // facilitar adaptação futura caso o Sofascore altere a API (ver README.md).
    saveUnknownEndpoints: toBool(process.env.DISCOVERY_SAVE_UNKNOWN, true),
  },

  site: {
    baseUrl: process.env.DISCOVERY_BASE_URL || 'https://www.sofascore.com',
  },

  // Busca de campeonatos 100% via UI (ver browserSearch.js) — NUNCA navega para
  // /api/v1/search/*. Este projeto é inteiramente futebol (URLs de partida, regras de
  // classificação de endpoint etc. já são específicas de futebol), então filtramos os
  // resultados da busca a este esporte por padrão.
  search: {
    defaultSport: process.env.DISCOVERY_SEARCH_SPORT || 'football',
    // Tempo máximo esperando os resultados aparecerem na caixa de busca depois de digitar.
    resultsTimeout: toInt(process.env.DISCOVERY_SEARCH_RESULTS_TIMEOUT, 12000),
  },

  // Faixas de espera aleatória usadas em toda a navegação por UI (digitação, cliques, scroll)
  // para não ter nenhum intervalo fixo/previsível — ver browserSearch.js.
  humanLike: {
    typeDelayMs: { min: 60, max: 190 },
    afterLoadMs: { min: 800, max: 1800 },
    beforeClickMs: { min: 150, max: 450 },
    afterClickMs: { min: 400, max: 1000 },
    afterCookiesMs: { min: 300, max: 700 },
  },

  // Pequeno dicionário de siglas/abreviações comuns que não têm nenhuma sobreposição textual
  // com o nome completo (então nenhuma comparação fuzzy por distância/substring resolveria
  // sozinha) — ver validator.js#expandAlias. Fácil de estender.
  aliases: {
    epl: 'premier league',
    ucl: 'champions league',
    uel: 'europa league',
    laliga: 'la liga',
    mls: 'major league soccer',
    bl: 'bundesliga',
  },

  logLevel: process.env.DISCOVERY_LOG_LEVEL || 'info',
};

export default config;
