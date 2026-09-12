import { pickRandomUserAgent } from './userAgent.js';

/**
 * Mantém um único BrowserContext do Playwright vivo por toda a coleta, em vez de um novo
 * contexto por partida. Isso garante que cookies, localStorage e sessionStorage acumulados
 * ao longo da navegação (ex.: preferências de idioma/país, flags de consentimento) persistam
 * entre partidas, exatamente como aconteceria com um usuário humano navegando de partida em
 * partida na mesma aba — em vez de "chegar do zero" a cada coleta, o que é um sinal forte de
 * automação para sistemas anti-bot.
 *
 * O User-Agent é sorteado uma única vez, na criação do contexto, e reutilizado em todas as
 * partidas subsequentes da mesma sessão (ver userAgent.js).
 */
export class ResilientSession {
  /**
   * @param {import('./config.js').ResilienceConfig} config
   * @param {ReturnType<import('./logger.js').createLogger>} logger
   */
  constructor(config, logger) {
    this.config = config;
    this.logger = logger;
    /** @type {import('playwright').BrowserContext | null} */
    this.context = null;
    /** @type {string | null} */
    this.userAgent = null;
  }

  /**
   * Cria o contexto persistente na primeira chamada; chamadas seguintes reaproveitam o
   * mesmo contexto (e portanto o mesmo cookie jar / storage).
   * @param {import('playwright').Browser} browser
   * @param {import('playwright').BrowserContextOptions} [contextOptions]
   * @returns {Promise<import('playwright').BrowserContext>}
   */
  async ensureContext(browser, contextOptions = {}) {
    if (this.context) return this.context;

    this.userAgent = this.config.USER_AGENT_ROTATION
      ? pickRandomUserAgent()
      : contextOptions.userAgent || null;

    this.logger.info('Sessão iniciada.');
    if (this.userAgent) {
      this.logger.info(`User-Agent: ${this.userAgent}`);
    }

    this.context = await browser.newContext({
      ...contextOptions,
      ...(this.userAgent ? { userAgent: this.userAgent } : {}),
    });

    return this.context;
  }

  /**
   * Abre uma nova aba (página) dentro do contexto persistente. Cada partida usa sua própria
   * aba, mas todas compartilham o mesmo cookie jar / storage do contexto.
   * @returns {Promise<import('playwright').Page>}
   */
  async newPage() {
    if (!this.context) {
      throw new Error('Sessão ainda não iniciada — chame ensureContext(browser) primeiro.');
    }
    return this.context.newPage();
  }

  /**
   * Encerra o contexto persistente (fim da coleta). Não fecha o Browser em si.
   * @returns {Promise<void>}
   */
  async close() {
    if (!this.context) return;
    await this.context.close();
    this.context = null;
    this.userAgent = null;
  }
}

export default ResilientSession;
