import { mergeConfig } from './config.js';
import { createLogger } from './logger.js';
import { RateLimiter } from './rateLimiter.js';
import { withRetry, isRetryable, RetryableError } from './retry.js';
import { ResilientSession } from './session.js';
import { randomDelay } from './delay.js';

export { RetryableError, isRetryable };

/**
 * Fachada única do Resilience Engine. Reúne rate limiting, delays humanizados, rotação de
 * User-Agent, sessão persistente, retry com backoff exponencial e controle de concorrência
 * atrás de uma API pequena, para que um coletor baseado em Playwright precise conhecer
 * apenas esta classe.
 *
 * Uso típico:
 * ```js
 * const engine = new ResilienceEngine({ MAX_MATCHES_PER_MINUTE: 8 });
 * const release = await engine.acquireSlot();       // controle de concorrência
 * try {
 *   await engine.beforeMatch();                       // rate limiter (min/hora)
 *   await engine.runWithRetry(async () => {
 *     const context = await engine.session.ensureContext(browser);
 *     const page = await engine.session.newPage();
 *     await engine.microDelay('MICRO_DELAY_BEFORE_OPEN');
 *     await page.goto(url);
 *     // ...captura...
 *   }, `Partida ${url}`);
 * } finally {
 *   release();
 * }
 * await engine.afterMatch();                          // delay humanizado até a próxima
 * ```
 */
export class ResilienceEngine {
  /**
   * @param {Partial<import('./config.js').ResilienceConfig>} [overrides]
   */
  constructor(overrides = {}) {
    this.config = mergeConfig(overrides);
    this.logger = createLogger(this.config.LOG_LEVEL);
    this.rateLimiter = new RateLimiter(this.config, this.logger);
    this.session = new ResilientSession(this.config, this.logger);

    this._activeSlots = 0;
    /** @type {Array<() => void>} */
    this._slotWaiters = [];
  }

  // ---- Controle de concorrência (MAX_PARALLEL_MATCHES) ------------------------------
  //
  // Semáforo simples e genérico: qualquer coletor pode usar `acquireSlot()`/`release()`
  // para limitar quantas partidas rodam ao mesmo tempo. Aumentar MAX_PARALLEL_MATCHES no
  // futuro não exige nenhuma mudança de código, apenas de configuração.

  /**
   * Aguarda até haver uma vaga livre (respeitando MAX_PARALLEL_MATCHES) e a reserva.
   * @returns {Promise<() => void>} função `release()` — deve ser chamada ao terminar.
   */
  async acquireSlot() {
    if (this._activeSlots < this.config.MAX_PARALLEL_MATCHES) {
      this._activeSlots += 1;
      return () => this._releaseSlot();
    }
    await new Promise((resolve) => this._slotWaiters.push(resolve));
    this._activeSlots += 1;
    return () => this._releaseSlot();
  }

  _releaseSlot() {
    this._activeSlots = Math.max(0, this._activeSlots - 1);
    const next = this._slotWaiters.shift();
    if (next) next();
  }

  // ---- Rate limiting + delay entre partidas ------------------------------------------

  /**
   * Deve ser chamado imediatamente antes de abrir uma partida: bloqueia até respeitar
   * MAX_MATCHES_PER_MINUTE e MAX_MATCHES_PER_HOUR.
   * @returns {Promise<void>}
   */
  async beforeMatch() {
    await this.rateLimiter.acquire();
  }

  /**
   * Deve ser chamado logo após concluir uma partida (sucesso ou falha definitiva): aguarda
   * um tempo aleatório entre MIN_DELAY e MAX_DELAY antes de liberar a próxima.
   * @returns {Promise<number>} ms aguardados
   */
  async afterMatch() {
    return this.rateLimiter.waitBetweenMatches();
  }

  // ---- Micro-delays humanizados -------------------------------------------------------

  /**
   * Aguarda uma pausa aleatória curta em um ponto específico da navegação (antes de abrir a
   * partida, depois de abrir, antes/depois de clicar em uma aba). O nome deve corresponder a
   * uma das chaves `MICRO_DELAY_*` da configuração.
   * @param {'MICRO_DELAY_BEFORE_OPEN'|'MICRO_DELAY_AFTER_OPEN'|'MICRO_DELAY_BEFORE_TAB'|'MICRO_DELAY_AFTER_TAB'} name
   * @returns {Promise<number>} ms aguardados (0 se ENABLE_RANDOM_DELAYS estiver desligado)
   */
  async microDelay(name) {
    const range = this.config[name];
    if (!range) return 0;
    return randomDelay(range.min, range.max, {
      enabled: this.config.ENABLE_RANDOM_DELAYS,
      logger: this.logger,
      label: name,
    });
  }

  // ---- Retry com backoff exponencial ---------------------------------------------------

  /**
   * Executa `fn` com retry automático (erros de rede/timeout ou HTTP em
   * RETRYABLE_HTTP_STATUS) e backoff exponencial com jitter, até MAX_RETRIES tentativas.
   * @template T
   * @param {(attemptIndex: number) => Promise<T>} fn
   * @param {string} [label]
   * @param {AbortSignal} [signal] - quando abortado, cancela a coleta em vez de continuar
   *   tentando (interrompe até uma espera de backoff em andamento imediatamente).
   * @returns {Promise<T>}
   */
  async runWithRetry(fn, label, signal) {
    return withRetry(fn, { config: this.config, logger: this.logger, label, signal });
  }

  /**
   * @param {number} status - código de status HTTP da resposta principal da navegação
   * @returns {boolean}
   */
  isRetryableStatus(status) {
    return this.config.RETRYABLE_HTTP_STATUS.includes(status);
  }
}

export default ResilienceEngine;
