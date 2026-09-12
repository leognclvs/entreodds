import { chromium } from 'playwright';
import config from './config.js';
import logger from './logger.js';
import { sleep } from './utils.js';
import { ResponseTimeoutError, BlockedResponseError } from './errors.js';

// Mesmo padrão de título usado em oddspedia/client.js#CLOUDFLARE_TITLE_PATTERN — o Cloudflare
// Managed Challenge troca o título da página por uma dessas variações enquanto resolve.
const CHALLENGE_TITLE_PATTERN = /just a moment|um momento|attention required|checking your browser/i;

/**
 * Sessão de navegador dedicada à descoberta. Não compartilha nada com `collector/browser.js` (usado
 * pelo coletor) — o Discovery Engine é um módulo independente e mantém seu próprio ciclo de
 * vida de navegador (um Chromium leve, aberto sob demanda e fechado ao final da descoberta).
 *
 * A técnica de captura é a mesma usada pelo coletor: escutar a rede via Chrome DevTools
 * Protocol (`Network.responseReceived` / `Network.getResponseBody`) em vez de fazer chamadas
 * HTTP manuais ou depender da estrutura HTML da página. Isso significa que o Discovery Engine
 * "vê" exatamente os mesmos dados que o navegador real do usuário veria — se o Sofascore mudar
 * um endpoint, ele continua sendo capturado (cai na categoria `unknown`, ver endpointRules.js);
 * só é preciso ajustar a regra de classificação, nunca a captura em si.
 */
export class DiscoverySession {
  constructor() {
    this.browser = null;
    this.context = null;
    this.page = null;
    this.client = null;
    /** @type {Array<{url: string, json: any, receivedAt: number}>} */
    this.responses = [];
    this.warmedUp = false;
  }

  async open() {
    logger.debug('Abrindo navegador de descoberta...');
    // `--disable-blink-features=AutomationControlled` some `navigator.webdriver`, que alguns
    // sistemas anti-bot checam antes de qualquer coisa. `--disable-dev-shm-usage` evita que o
    // Chromium fique lento/trave em containers Docker com pouco `/dev/shm` (o padrão do Railway
    // e de praticamente qualquer host de container) — sem essa flag, o Chromium tenta usar
    // memória compartilhada que pode ser minúscula no container, degradando MUITO a renderização
    // (sintoma visto em produção: `document.title` continua vazio mesmo minutos depois do
    // `goto()`, mesmo com as respostas de rede chegando normalmente — a página nunca termina de
    // hidratar). `locale`/`timezoneId`/`Accept-Language` fixos evitam que o idioma da página (e
    // portanto o texto do placeholder da busca) varie conforme a região do servidor.
    this.browser = await chromium.launch({
      headless: config.browser.headless,
      args: ['--disable-blink-features=AutomationControlled', '--disable-dev-shm-usage'],
    });
    this.context = await this.browser.newContext({
      userAgent: config.browser.userAgent,
      locale: 'en-US',
      timezoneId: 'America/Sao_Paulo',
      extraHTTPHeaders: { 'Accept-Language': 'en-US,en;q=0.9' },
    });
    this.page = await this.context.newPage();

    // Bloqueia imagens/fontes/mídia — a página de busca do Sofascore carrega escudos de times,
    // banners e fontes que não têm nenhuma relação com localizar/ler a caixa de busca ou os
    // resultados (que são só texto e um `href`). Em um host com CPU limitada (containers como o
    // do Railway), baixar e decodificar essas dezenas de imagens é uma fatia grande do tempo até
    // a página ficar interativa — cortar isso acelera a hidratação da SPA sem tocar em nenhum
    // script/XHR/fetch (só esses três tipos de recurso são abortados).
    await this.page.route('**/*', (route) => {
      const type = route.request().resourceType();
      if (type === 'image' || type === 'media' || type === 'font') return route.abort();
      return route.continue();
    });

    this.client = await this.context.newCDPSession(this.page);
    await this.client.send('Network.enable');

    const pending = new Map(); // requestId -> { url, status }

    this.client.on('Network.responseReceived', (event) => {
      const { requestId, response } = event;
      if (!response?.mimeType?.includes('json')) return;
      pending.set(requestId, { url: response.url, status: response.status });
    });

    this.client.on('Network.loadingFinished', async (event) => {
      const meta = pending.get(event.requestId);
      pending.delete(event.requestId);
      if (!meta) return;

      try {
        const { body, base64Encoded } = await this.client.send('Network.getResponseBody', {
          requestId: event.requestId,
        });
        const text = base64Encoded ? Buffer.from(body, 'base64').toString('utf-8') : body;
        const json = JSON.parse(text);
        this.responses.push({ url: meta.url, status: meta.status, json, receivedAt: Date.now() });
      } catch (err) {
        logger.debug(`Corpo indisponível para ${meta.url}: ${err.message}`);
      }
    });

    return this;
  }

  /** Limpa as respostas capturadas até agora, mantendo a mesma página/sessão CDP aberta. */
  clearResponses() {
    this.responses = [];
  }

  /**
   * Visita a home da Sofascore antes da 1ª chamada de API da sessão. Necessário porque navegar
   * DIRETO para uma URL de `/api/v1/...` como a primeiríssima ação do navegador (sem nenhuma
   * página carregada antes, sem cookies, sem passar pelo desafio JS que o Cloudflare costuma
   * disparar no primeiro acesso) é visto por muitos WAFs como tráfego de bot — visto em produção:
   * `fetchTournamentById` (usado quando o usuário informa o id numérico direto) navegava direto
   * pra `/api/v1/unique-tournament/{id}` sem aquecimento nenhum e levava HTTP 403
   * `{"reason":"challenge"}`, enquanto a busca por texto (que sempre visita a home primeiro via
   * `searchTournamentsViaUI`) não tinha esse problema. Um `page.goto` na home resolve o desafio JS
   * (se houver) e deixa o cookie de "clearance" já setado pra navegação seguinte. Roda só uma vez
   * por sessão (`warmedUp`) — sessões são reaproveitadas por todo o fluxo de descoberta (ver
   * discoveryEngine.js), então isso não repete a cada chamada de API.
   */
  async warmUp() {
    if (this.warmedUp) return;
    logger.info('[DISCOVERY] Visitando a home da Sofascore antes da 1ª chamada de API (aquecimento de sessão)...');
    try {
      await this.page.goto(config.site.baseUrl, {
        waitUntil: 'domcontentloaded',
        timeout: config.browser.navigationTimeout,
      });
      await sleep(800 + Math.floor(Math.random() * 700));

      // A espera fixa acima às vezes não é suficiente pro desafio JS do Cloudflare terminar de
      // resolver sozinho antes da 1ª chamada de API — visto em produção: mesmo aquecendo, a
      // chamada seguinte levava HTTP 403 {"reason":"challenge"}, sinal de que o cookie de
      // "clearance" ainda não tinha sido setado quando seguimos em frente. Confere o título (o
      // Cloudflare Managed Challenge sempre troca pra algo como "Just a moment..." enquanto
      // resolve) e dá mais alguns segundos, checando de novo, antes de considerar aquecido.
      // Limitado (não espera pra sempre) — um desafio que EXIGE interação humana (captcha real,
      // não o managed challenge automático) nunca vai resolver sozinho, então não adianta
      // insistir além de um teto curto; melhor seguir e deixar a chamada de API confirmar o
      // bloqueio de forma explícita (HTTP 403) do que travar a sessão inteira esperando.
      const deadline = Date.now() + 8000;
      while (Date.now() < deadline) {
        // eslint-disable-next-line no-await-in-loop
        const title = await this.page.title().catch(() => '');
        if (!CHALLENGE_TITLE_PATTERN.test(title)) break;
        logger.debug(`[DISCOVERY] Home ainda em desafio anti-bot ("${title}") — aguardando mais um pouco...`);
        // eslint-disable-next-line no-await-in-loop
        await sleep(1000);
      }
    } catch (err) {
      logger.debug(`Aquecimento de sessão falhou (seguindo mesmo assim): ${err.message}`);
    }
    this.warmedUp = true;
  }

  /**
   * Navega o navegador diretamente até um endpoint JSON público da API do Sofascore
   * (`/api/v1/...`) e devolve o corpo já parseado, capturado via CDP — a MESMA técnica usada com
   * sucesso pelo caminho rápido do coletor de partidas (ver `collector/apiCollector.js`, que
   * navega direto pra `/api/v1/event/{id}` etc. e captura a resposta do mesmo jeito). Não é uma
   * chamada HTTP manual fora do navegador — é o navegador real (mesmos cookies, TLS, User-Agent,
   * execução de eventuais desafios JS) navegando pra essa URL, e a captura lê exatamente o que
   * esse navegador recebeu.
   *
   * (Uma tentativa anterior trocou isso por um `fetch()` disparado via `page.evaluate` de dentro
   * da página, na teoria de que a navegação direta de documento seria discriminada por um WAF —
   * não resolveu o HTTP 403 observado e foi revertida. O caminho abaixo é o mesmo que já funciona
   * de forma comprovada na coleta de partidas.)
   *
   * @param {string} apiPath caminho começando com `/api/v1/...`
   * @param {string} description usado apenas para mensagens de erro/log
   */
  async fetchApiJson(apiPath, description) {
    await this.warmUp();

    const url = `${config.site.baseUrl}${apiPath}`;
    logger.debug(`Buscando endpoint via navegador (${description}): ${url}`);
    this.clearResponses();

    await this.page.goto(url, {
      waitUntil: 'domcontentloaded',
      timeout: config.browser.navigationTimeout,
    });

    const basePath = url.split('?')[0];
    const deadline = Date.now() + config.browser.responseTimeout;
    let captured = this.responses.find((r) => r.url.startsWith(basePath));
    while (!captured && Date.now() < deadline) {
      // eslint-disable-next-line no-await-in-loop
      await sleep(150);
      captured = this.responses.find((r) => r.url.startsWith(basePath));
    }

    if (!captured) {
      throw new ResponseTimeoutError(
        `Tempo esgotado aguardando o corpo da resposta de "${description}" (${url})`,
        { url, description },
      );
    }

    // Um status fora de 2xx (ex.: 403/429/503) com corpo JSON passa despercebido pela captura
    // por CDP se não checarmos explicitamente — o corpo é lido normalmente e pareceria uma
    // resposta válida, só que vazia/de erro, escondendo um bloqueio anti-bot atrás de um erro
    // genérico de "não encontrado" mais adiante na cadeia de chamadas. Deixamos isso bem visível
    // aqui, o quanto antes, com o status e um trecho do corpo da resposta.
    if (captured.status != null && (captured.status < 200 || captured.status >= 300)) {
      const bodySnippet = JSON.stringify(captured.json).slice(0, 300);
      logger.warn(`HTTP ${captured.status} ao buscar "${description}" (${url}) — corpo: ${bodySnippet}`);
      throw new BlockedResponseError(
        `HTTP ${captured.status} ao buscar "${description}". Provável bloqueio/rate-limit da ` +
          `Sofascore para este IP (comum em hospedagens como Railway) — não é um erro de busca. ` +
          `Corpo da resposta: ${bodySnippet}`,
        { url, description, status: captured.status, bodySnippet },
      );
    }

    return captured.json;
  }

  async close() {
    try {
      if (this.page) await this.page.close();
    } catch (err) {
      logger.debug(`Erro ao fechar página de descoberta: ${err.message}`);
    }
    try {
      if (this.context) await this.context.close();
    } catch (err) {
      logger.debug(`Erro ao fechar contexto de descoberta: ${err.message}`);
    }
    try {
      if (this.browser) await this.browser.close();
    } catch (err) {
      logger.debug(`Erro ao fechar navegador de descoberta: ${err.message}`);
    }
  }
}
