// Caminho rápido de coleta: navega o navegador DIRETO aos endpoints /api/v1/... da Sofascore
// (mesma técnica de discovery/browserSession.js#fetchApiJson — ainda um Chromium real
// controlando cookies/TLS/fingerprint, nunca um fetch/axios cru fora do navegador) em vez de
// renderizar a página humana da partida e clicar em cada aba. Só é possível quando o eventId já
// é conhecido de antemão (toda URL vinda da descoberta traz #id:{eventId} — ver
// discovery/normalizers.js e collector/captureState.js#parseExpectedMatchId).
//
// Cobre as categorias que sync/matchSync.js efetivamente usa (match, statistics, incidents,
// lineups, odds 1X2) — dados adicionais (h2h, standings, outros provedores de odds...) continuam
// exigindo o caminho por abas (collector/tabs.js), usado como fallback em collector/collector.js
// quando este caminho falha ou captura dados insuficientes.
import config from '../core/config.js';
import logger from '../core/logger.js';
import { sleep } from '../resilience/delay.js'; // versão abort-aware (ver options.signal abaixo)
import { createState, handleResponse } from './captureState.js';

const ENDPOINTS = [
  { category: 'match', path: (id) => `/api/v1/event/${id}` },
  { category: 'lineups', path: (id) => `/api/v1/event/${id}/lineups` },
  { category: 'statistics', path: (id) => `/api/v1/event/${id}/statistics` },
  { category: 'incidents', path: (id) => `/api/v1/event/${id}/incidents` },
  // Odds 1X2 pré-jogo (mercado "Full time", provider 1 — confirmado com payload real da
  // Sofascore) — pra Central de Análises (admin). `odds_1_all` é a categoria que
  // collector/parser.js#classifyUrl já monta pra esse caminho exato (odds/{provider}/{market}),
  // não é um nome novo inventado aqui.
  { category: 'odds_1_all', path: (id) => `/api/v1/event/${id}/odds/1/all` },
];

const RESPONSE_TIMEOUT_MS = 8000;
const POLL_INTERVAL_MS = 150;

async function waitForCapture(state, category, signal) {
  const deadline = Date.now() + RESPONSE_TIMEOUT_MS;
  while (Date.now() < deadline) {
    if (signal?.aborted) return false;
    if (state.captured.has(category)) return true;
    // A resposta já chegou mas foi descartada por status HTTP (ver captureState.js) — não faz
    // sentido continuar esperando o timeout inteiro achando que ela "ainda vai chegar".
    if (state.blockedCategories.has(category)) return false;
    // eslint-disable-next-line no-await-in-loop
    await sleep(POLL_INTERVAL_MS, { signal }).catch(() => {});
  }
  return false;
}

export async function collectViaApi(browser, expectedMatchId, options = {}) {
  const { resilience, onEvent, signal } = options;
  const state = createState(expectedMatchId, onEvent);

  const context = resilience
    ? await resilience.session.ensureContext(browser, { userAgent: config.userAgent })
    : await browser.newContext({ userAgent: config.userAgent });
  const page = resilience ? await resilience.session.newPage() : await context.newPage();
  page.setDefaultTimeout(config.timeouts.selector);

  const client = await context.newCDPSession(page);
  await client.send('Network.enable');
  const pendingJsonResponses = new Map();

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
      const { body, base64Encoded } = await client.send('Network.getResponseBody', { requestId: event.requestId });
      const text = base64Encoded ? Buffer.from(body, 'base64').toString('utf-8') : body;
      const json = JSON.parse(text);
      await handleResponse(state, meta.url, json, meta.status);
    } catch (err) {
      logger.debug(`Corpo indisponível para ${meta.url}: ${err.message}`);
    }
  });

  try {
    for (const { category, path } of ENDPOINTS) {
      if (signal?.aborted) break;
      if (resilience) await resilience.microDelay('MICRO_DELAY_BEFORE_TAB');
      try {
        // eslint-disable-next-line no-await-in-loop
        await page.goto(`${config.network.baseUrl}${path(expectedMatchId)}`, {
          waitUntil: 'domcontentloaded',
          timeout: config.timeouts.navigation,
        });
      } catch (err) {
        logger.debug(`Falha ao navegar direto para ${category} via API: ${err.message}`);
        continue;
      }
      // eslint-disable-next-line no-await-in-loop
      const captured = await waitForCapture(state, category, signal);
      if (!captured) logger.debug(`Sem resposta para ${category} via API dentro do tempo esperado.`);
    }
  } finally {
    try {
      await page.close();
    } catch (err) {
      logger.debug(`Erro ao fechar página (caminho API): ${err.message}`);
    }
    if (!resilience) {
      try {
        await context.close();
      } catch (err) {
        logger.debug(`Erro ao fechar contexto (caminho API): ${err.message}`);
      }
    }
  }

  return state;
}
