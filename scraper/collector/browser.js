import { chromium } from 'playwright';
import config from '../core/config.js';
import logger from '../core/logger.js';
import { RetryableError } from '../resilience/index.js';

export async function launchBrowser() {
  logger.info(`Iniciando navegador (${config.browserType}, headless=${config.headless})...`);
  return chromium.launch({ headless: config.headless });
}

// Abre a partida em uma aba e liga a captura de rede via Chrome DevTools Protocol:
// Network.responseReceived identifica respostas JSON e Network.getResponseBody busca o corpo
// depois que Network.loadingFinished confirma que a resposta terminou de chegar (buscar o
// corpo antes disso pode falhar ou vir incompleto).
//
// Quando `options.resilience` é informado, a aba é aberta dentro do contexto persistente do
// Resilience Engine (mesmo cookie jar/localStorage/User-Agent reaproveitados entre partidas)
// em vez de um contexto novo por partida. Sem esse parâmetro, o comportamento é idêntico ao
// original: um BrowserContext isolado por partida.
export async function goToMatch(browser, url, onJson, options = {}) {
  const { resilience } = options;

  const context = resilience
    ? await resilience.session.ensureContext(browser, { userAgent: config.userAgent })
    : await browser.newContext({ userAgent: config.userAgent });
  const page = resilience ? await resilience.session.newPage() : await context.newPage();
  page.setDefaultTimeout(config.timeouts.selector);

  const client = await context.newCDPSession(page);
  await client.send('Network.enable');

  const pendingJsonResponses = new Map(); // requestId -> { url, status }

  client.on('Network.responseReceived', (event) => {
    const { requestId, response } = event;
    if (!response?.mimeType?.includes('json')) return;
    pendingJsonResponses.set(requestId, { url: response.url, status: response.status });
  });

  client.on('Network.loadingFinished', async (event) => {
    const meta = pendingJsonResponses.get(event.requestId);
    pendingJsonResponses.delete(event.requestId);
    if (!meta) return;

    try {
      const { body, base64Encoded } = await client.send('Network.getResponseBody', {
        requestId: event.requestId,
      });
      const text = base64Encoded ? Buffer.from(body, 'base64').toString('utf-8') : body;
      const json = JSON.parse(text);
      await onJson(meta.url, json, meta.status);
    } catch (err) {
      logger.debug(`Corpo indisponível para ${meta.url}: ${err.message}`);
    }
  });

  const response = await page.goto(url, {
    waitUntil: 'domcontentloaded',
    timeout: config.timeouts.navigation,
  });

  // Erros HTTP temporários (403/429/500-504) na navegação principal viram um RetryableError,
  // que o Resilience Engine (quando presente) sabe reconhecer para acionar retry + backoff.
  if (resilience && response && resilience.isRetryableStatus(response.status())) {
    throw new RetryableError(`HTTP ${response.status()} ao abrir ${url}`, { status: response.status() });
  }

  await page.waitForTimeout(config.delays.afterLoad);

  return { page, context, client, ownsContext: !resilience };
}

export async function closeMatchPage({ page, context, ownsContext = true }) {
  try {
    await page.close();
  } catch (err) {
    logger.debug(`Erro ao fechar página: ${err.message}`);
  }
  // Com sessão persistente (Resilience Engine), o contexto é compartilhado entre partidas e
  // só é fechado explicitamente ao final da coleta (ver resilience.session.close() em index.js).
  if (!ownsContext) return;
  try {
    await context.close();
  } catch (err) {
    logger.debug(`Erro ao fechar contexto: ${err.message}`);
  }
}
