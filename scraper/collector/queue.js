import logger from '../core/logger.js';
import config from '../core/config.js';
import { processMatch } from './collector.js';

// Fila simples de URLs de partidas. Processa sequencialmente por padrão
// (config.concurrency = 1); aumentar a concorrência abre várias abas em paralelo,
// cada uma com seu próprio contexto de captura isolado.
//
// `resilience` (opcional, instância de ResilienceEngine — ver resilience/) é puramente
// aditivo: quando presente, o limite de concorrência passa a ser
// `resilience.config.MAX_PARALLEL_MATCHES` (em vez de `config.concurrency`) e cada partida é
// cercada por `resilience.beforeMatch()` (rate limiting por minuto/hora) e
// `resilience.afterMatch()` (delay humanizado antes da próxima). Sem esse parâmetro, o
// comportamento é idêntico ao original.
export class MatchQueue {
  constructor(browser, options = {}) {
    this.browser = browser;
    this.resilience = options.resilience || null;
    this.items = [];
    this.activeWorkers = 0;
    this.idleWaiters = [];
  }

  add(url) {
    this.items.push(url.trim());
    this._drain();
  }

  _concurrencyLimit() {
    return this.resilience ? this.resilience.config.MAX_PARALLEL_MATCHES : config.concurrency;
  }

  _drain() {
    while (this.activeWorkers < this._concurrencyLimit() && this.items.length > 0) {
      const url = this.items.shift();
      this.activeWorkers += 1;
      this._run(url);
    }
  }

  async _run(url) {
    try {
      if (this.resilience) await this.resilience.beforeMatch();
      await processMatch(this.browser, url, { resilience: this.resilience });
      if (this.resilience) await this.resilience.afterMatch();
    } catch (err) {
      logger.error(`Falha inesperada ao processar ${url}: ${err.message}`);
    } finally {
      this.activeWorkers -= 1;
      if (this.items.length > 0) {
        this._drain();
      } else if (this.activeWorkers === 0) {
        this._resolveIdle();
      }
    }
  }

  // Resolve quando a fila estiver vazia e nenhum worker estiver ativo.
  onIdle() {
    if (this.activeWorkers === 0 && this.items.length === 0) {
      return Promise.resolve();
    }
    return new Promise((resolve) => this.idleWaiters.push(resolve));
  }

  _resolveIdle() {
    const waiters = this.idleWaiters;
    this.idleWaiters = [];
    waiters.forEach((resolve) => resolve());
  }
}
