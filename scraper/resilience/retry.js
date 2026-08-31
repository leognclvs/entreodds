import { sleep } from './delay.js';

/**
 * Erro que sinaliza explicitamente uma falha temporária (ex.: HTTP 429/503) — lançar este
 * erro dentro de uma função executada por `withRetry` garante que ela seja tentada de novo,
 * independentemente de o texto da mensagem "parecer" um erro de rede.
 */
export class RetryableError extends Error {
  /**
   * @param {string} message
   * @param {{status?: number}} [details]
   */
  constructor(message, { status } = {}) {
    super(message);
    this.name = 'RetryableError';
    this.status = status;
  }
}

function isNavigationOrTimeoutError(err) {
  const message = String(err?.message || '');
  return (
    err?.name === 'TimeoutError' ||
    /timeout/i.test(message) ||
    /net::ERR_/.test(message) ||
    /Navigation failed/i.test(message) ||
    /Target (page|closed)/i.test(message) ||
    /disconnected/i.test(message)
  );
}

/**
 * Decide se um erro justifica uma nova tentativa: erros de rede/timeout do Playwright,
 * ou um `RetryableError`/status HTTP presente na lista configurada de códigos temporários.
 * @param {Error & {status?: number}} err
 * @param {import('./config.js').ResilienceConfig} config
 * @returns {boolean}
 */
export function isRetryable(err, config) {
  if (err instanceof RetryableError) return true;
  if (typeof err?.status === 'number' && config.RETRYABLE_HTTP_STATUS.includes(err.status)) return true;
  return isNavigationOrTimeoutError(err);
}

/**
 * Backoff exponencial com jitter: tentativa 1 = RETRY_BASE_DELAY_MS, tentativa 2 = 2x,
 * tentativa 3 = 4x, etc., com uma variação aleatória de +/- RETRY_JITTER_RATIO para evitar
 * que múltiplas coletas retomem exatamente no mesmo instante.
 * @param {number} attempt - 1-based
 * @param {import('./config.js').ResilienceConfig} config
 * @returns {number} ms
 */
export function backoffDelay(attempt, config) {
  const base = config.RETRY_BASE_DELAY_MS * 2 ** (attempt - 1);
  const jitter = base * config.RETRY_JITTER_RATIO * (Math.random() * 2 - 1);
  return Math.max(1000, Math.round(base + jitter));
}

/**
 * Executa `fn` com retry automático e backoff exponencial. `fn` recebe o número da tentativa
 * atual (0-based) e deve lançar um erro para acionar uma nova tentativa.
 * @template T
 * @param {(attemptIndex: number) => Promise<T>} fn
 * @param {{config: import('./config.js').ResilienceConfig, logger: ReturnType<import('./logger.js').createLogger>, label?: string, signal?: AbortSignal}} options
 *   `signal`, quando informado e abortado, interrompe a espera de backoff imediatamente (em vez
 *   de aguardar até 480s+) e para de tentar de novo — usado para cancelar uma coleta em
 *   andamento (ver server/jobQueue.js#cancelJob). Puramente aditivo.
 * @returns {Promise<T>}
 */
export async function withRetry(fn, { config, logger, label = 'operação', signal }) {
  let attempt = 0;

  for (;;) {
    if (signal?.aborted) {
      logger.warn(`${label}: cancelado pelo usuário.`);
      const err = new Error('Cancelado pelo usuário.');
      err.name = 'AbortError';
      throw err;
    }
    try {
      // eslint-disable-next-line no-await-in-loop
      return await fn(attempt);
    } catch (err) {
      if (err?.name === 'AbortError') throw err; // nunca tenta de novo um cancelamento

      attempt += 1;
      const retryable = isRetryable(err, config);

      if (!retryable || attempt > config.MAX_RETRIES) {
        logger.error(`${label}: falha definitiva após ${attempt - 1} nova(s) tentativa(s) — ${err.message}`);
        throw err;
      }

      logger.warn(`Retry #${attempt} — ${label}: ${err.message}`);

      if (!config.ENABLE_BACKOFF) {
        continue;
      }

      const waitMs = backoffDelay(attempt, config);
      logger.info(`Esperando ${Math.round(waitMs / 1000)} segundos antes da nova tentativa...`);
      // eslint-disable-next-line no-await-in-loop
      await sleep(waitMs, { signal });
      logger.info('Coleta retomada.');
    }
  }
}

export default withRetry;
