import { randomInt, sleep } from './delay.js';

const MINUTE_MS = 60 * 1000;
const HOUR_MS = 60 * MINUTE_MS;

/**
 * Controla a velocidade da coleta usando duas janelas deslizantes independentes
 * (MAX_MATCHES_PER_MINUTE e MAX_MATCHES_PER_HOUR) mais um delay aleatório entre partidas.
 * O limite nunca é um "throttle" fixo por intervalo fixo: cada chamada a `acquire()` olha
 * para os timestamps reais das últimas coletas e calcula quanto falta para abrir uma vaga.
 */
export class RateLimiter {
  /**
   * @param {import('./config.js').ResilienceConfig} config
   * @param {ReturnType<import('./logger.js').createLogger>} logger
   */
  constructor(config, logger) {
    this.config = config;
    this.logger = logger;
    /** @type {number[]} timestamps (ms) de início de cada partida, mantidos por até 1h */
    this.startTimestamps = [];
  }

  _prune(now) {
    const cutoff = now - HOUR_MS;
    this.startTimestamps = this.startTimestamps.filter((t) => t > cutoff);
  }

  _countSince(now, windowMs) {
    const since = now - windowMs;
    return this.startTimestamps.filter((t) => t > since).length;
  }

  /**
   * Bloqueia até que haja uma vaga respeitando MAX_MATCHES_PER_MINUTE e
   * MAX_MATCHES_PER_HOUR. Deve ser chamado imediatamente antes de iniciar uma partida.
   * @returns {Promise<void>}
   */
  async acquire() {
    for (;;) {
      const now = Date.now();
      this._prune(now);

      const perMinute = this._countSince(now, MINUTE_MS);
      const perHour = this.startTimestamps.length;

      const withinMinuteLimit = perMinute < this.config.MAX_MATCHES_PER_MINUTE;
      const withinHourLimit = perHour < this.config.MAX_MATCHES_PER_HOUR;

      if (withinMinuteLimit && withinHourLimit) {
        this.startTimestamps.push(now);
        return;
      }

      const waitMs = this._msUntilNextSlot(now);
      this.logger.warn(
        `Limite de taxa atingido (min=${perMinute}/${this.config.MAX_MATCHES_PER_MINUTE}, ` +
          `hora=${perHour}/${this.config.MAX_MATCHES_PER_HOUR}). Aguardando ${Math.ceil(waitMs / 1000)}s...`,
      );
      // eslint-disable-next-line no-await-in-loop
      await sleep(waitMs);
    }
  }

  _msUntilNextSlot(now) {
    const sorted = [...this.startTimestamps].sort((a, b) => a - b);
    const candidates = [];

    if (this._countSince(now, MINUTE_MS) >= this.config.MAX_MATCHES_PER_MINUTE) {
      const oldestInMinute = sorted.find((t) => t > now - MINUTE_MS);
      if (oldestInMinute) candidates.push(oldestInMinute + MINUTE_MS - now);
    }
    if (sorted.length >= this.config.MAX_MATCHES_PER_HOUR) {
      candidates.push(sorted[0] + HOUR_MS - now);
    }

    return Math.max(1000, ...candidates, 1000);
  }

  /**
   * Espera aleatória (MIN_DELAY..MAX_DELAY) a ser aguardada logo após concluir uma partida
   * e antes de iniciar a próxima, simulando o ritmo de leitura/navegação de um humano.
   * @returns {Promise<number>} tempo aguardado, em ms
   */
  async waitBetweenMatches() {
    const ms = randomInt(this.config.MIN_DELAY, this.config.MAX_DELAY);
    this.logger.info(`Delay: ${ms} ms`);
    await sleep(ms);
    return ms;
  }
}

export default RateLimiter;
