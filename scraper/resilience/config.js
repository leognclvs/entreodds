/**
 * Configuração central do Resilience Engine.
 *
 * Este módulo é intencionalmente autocontido (sem importar nada do resto do projeto) para
 * que a pasta `resilience/` possa ser copiada para qualquer outro coletor baseado em
 * Playwright sem trazer dependências externas além do próprio Node.js.
 *
 * @typedef {Object} DelayRange
 * @property {number} min - Limite inferior (ms), inclusive.
 * @property {number} max - Limite superior (ms), inclusive.
 *
 * @typedef {Object} ResilienceConfig
 * @property {boolean} HEADLESS - Usado apenas quando o engine é responsável por lançar o navegador (uso standalone).
 * @property {number} MIN_DELAY - Menor espera (ms) entre o fim de uma partida e o início da próxima.
 * @property {number} MAX_DELAY - Maior espera (ms) entre o fim de uma partida e o início da próxima.
 * @property {number} MAX_RETRIES - Número máximo de novas tentativas por partida antes de desistir.
 * @property {number} MAX_PARALLEL_MATCHES - Quantas partidas podem ser processadas simultaneamente.
 * @property {number} MAX_MATCHES_PER_MINUTE - Teto de partidas iniciadas em qualquer janela de 60s.
 * @property {number} MAX_MATCHES_PER_HOUR - Teto de partidas iniciadas em qualquer janela de 1h.
 * @property {boolean} USER_AGENT_ROTATION - Sorteia um User-Agent novo a cada sessão de navegador.
 * @property {boolean} ENABLE_BACKOFF - Ativa o backoff exponencial entre tentativas de retry.
 * @property {boolean} ENABLE_RANDOM_DELAYS - Ativa as micro-pausas aleatórias durante a navegação.
 * @property {DelayRange} MICRO_DELAY_BEFORE_OPEN - Pausa antes de abrir a partida.
 * @property {DelayRange} MICRO_DELAY_AFTER_OPEN - Pausa depois que a página termina de carregar.
 * @property {DelayRange} MICRO_DELAY_BEFORE_TAB - Pausa antes de clicar em cada aba.
 * @property {DelayRange} MICRO_DELAY_AFTER_TAB - Pausa depois que uma aba termina de carregar.
 * @property {number} RETRY_BASE_DELAY_MS - Base do backoff exponencial (tentativa 1 = este valor).
 * @property {number} RETRY_JITTER_RATIO - Variação aleatória (+/-) aplicada ao backoff, ex.: 0.2 = ±20%.
 * @property {number[]} RETRYABLE_HTTP_STATUS - Códigos HTTP tratados como falhas temporárias.
 * @property {string} LOG_LEVEL - 'debug' | 'info' | 'warn' | 'error' | 'silent'.
 */

function toBool(value, fallback) {
  if (value === undefined) return fallback;
  return ['1', 'true', 'yes'].includes(String(value).toLowerCase());
}

function toInt(value, fallback) {
  const parsed = Number.parseInt(value, 10);
  return Number.isNaN(parsed) ? fallback : parsed;
}

/** @type {ResilienceConfig} */
const defaultConfig = {
  HEADLESS: false,

  MIN_DELAY: toInt(process.env.RESILIENCE_MIN_DELAY, 3000),
  MAX_DELAY: toInt(process.env.RESILIENCE_MAX_DELAY, 8000),

  MAX_RETRIES: toInt(process.env.RESILIENCE_MAX_RETRIES, 5),
  MAX_PARALLEL_MATCHES: toInt(process.env.RESILIENCE_MAX_PARALLEL_MATCHES, 1),

  MAX_MATCHES_PER_MINUTE: toInt(process.env.RESILIENCE_MAX_MATCHES_PER_MINUTE, 8),
  MAX_MATCHES_PER_HOUR: toInt(process.env.RESILIENCE_MAX_MATCHES_PER_HOUR, 250),

  USER_AGENT_ROTATION: toBool(process.env.RESILIENCE_UA_ROTATION, true),
  ENABLE_BACKOFF: toBool(process.env.RESILIENCE_ENABLE_BACKOFF, true),
  ENABLE_RANDOM_DELAYS: toBool(process.env.RESILIENCE_ENABLE_RANDOM_DELAYS, true),

  MICRO_DELAY_BEFORE_OPEN: { min: 400, max: 1500 },
  MICRO_DELAY_AFTER_OPEN: { min: 800, max: 2200 },
  MICRO_DELAY_BEFORE_TAB: { min: 300, max: 1200 },
  MICRO_DELAY_AFTER_TAB: { min: 500, max: 1800 },

  RETRY_BASE_DELAY_MS: toInt(process.env.RESILIENCE_RETRY_BASE_DELAY_MS, 30000),
  RETRY_JITTER_RATIO: 0.2,
  RETRYABLE_HTTP_STATUS: [403, 429, 500, 502, 503, 504],

  LOG_LEVEL: process.env.RESILIENCE_LOG_LEVEL || 'info',
};

/**
 * Mescla overrides parciais sobre a configuração padrão, sem mutar o objeto original.
 * @param {Partial<ResilienceConfig>} [overrides]
 * @returns {ResilienceConfig}
 */
export function mergeConfig(overrides = {}) {
  return {
    ...defaultConfig,
    ...overrides,
    MICRO_DELAY_BEFORE_OPEN: { ...defaultConfig.MICRO_DELAY_BEFORE_OPEN, ...overrides.MICRO_DELAY_BEFORE_OPEN },
    MICRO_DELAY_AFTER_OPEN: { ...defaultConfig.MICRO_DELAY_AFTER_OPEN, ...overrides.MICRO_DELAY_AFTER_OPEN },
    MICRO_DELAY_BEFORE_TAB: { ...defaultConfig.MICRO_DELAY_BEFORE_TAB, ...overrides.MICRO_DELAY_BEFORE_TAB },
    MICRO_DELAY_AFTER_TAB: { ...defaultConfig.MICRO_DELAY_AFTER_TAB, ...overrides.MICRO_DELAY_AFTER_TAB },
  };
}

export default defaultConfig;
