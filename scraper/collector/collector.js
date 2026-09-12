import logger from '../core/logger.js';
import config from '../core/config.js';
import { sleep } from './utils.js';
import { goToMatch, closeMatchPage } from './browser.js';
import { navigateTabs } from './tabs.js';
import { createState, handleResponse, flush, parseExpectedMatchId } from './captureState.js';
import { collectViaApi } from './apiCollector.js';

function abortError() {
  const err = new Error('Cancelado pelo usuário.');
  err.name = 'AbortError';
  return err;
}

// `options.resilience` (instância de ResilienceEngine, ver resilience/) é opcional e
// puramente aditivo: sem ele, o comportamento é idêntico ao original (sem retry, sem
// micro-delays, um BrowserContext novo por partida). Com ele, a abertura da partida e a
// navegação pelas abas passam a rodar dentro de `runWithRetry` (retry com backoff exponencial
// em caso de timeout/erro de rede/HTTP temporário) e ganham pausas humanizadas.
//
// `options.onEvent` (opcional) recebe uma notificação estruturada a cada marco relevante da
// coleta — usado pelo backend web (server/jobQueue.js) para progresso/log em tempo real na
// interface. Nunca afeta o resultado da coleta em si.
//
// `options.signal` (opcional, AbortSignal) permite cancelar uma coleta em andamento — usado
// pela página de admin (botão "Cancelar", ver server/jobQueue.js#cancelJob). Quando abortado,
// interrompe a espera de retry/backoff imediatamente e para de tentar de novo, em vez de deixar
// o Resilience Engine terminar as tentativas sozinho (que pode levar minutos).
export async function processMatch(browser, url, options = {}) {
  const { resilience, onEvent, signal } = options;
  const emit = (type, payload = {}) => {
    try {
      onEvent?.({ type, ...payload });
    } catch {
      // Um assinante com bug nunca deve interromper a coleta.
    }
  };

  logger.info(`Abrindo partida... ${url}`);
  const expectedMatchId = parseExpectedMatchId(url);
  emit('start', { url, expectedMatchId });
  if (expectedMatchId) {
    logger.info(`Partida esperada (via URL): matchId=${expectedMatchId}`);
  }

  if (signal?.aborted) throw abortError();

  // ── Caminho rápido: navega direto aos endpoints /api/v1/... (collector/apiCollector.js) ──
  // Só tentado quando já sabemos o eventId (URLs vindas da descoberta sempre trazem #id:) e
  // ENABLE_JSON_API está ligado (padrão). Se capturar dados insuficientes ou falhar, cai para
  // o caminho tradicional abaixo — nunca perde dados por causa desse atalho.
  if (config.jsonApi.enabled && expectedMatchId) {
    try {
      emit('trying-api');
      const apiState = await collectViaApi(browser, expectedMatchId, { resilience, onEvent: emit, signal });
      if (apiState.targetMatchId && apiState.captured.size > 0) {
        emit('flushing');
        const result = await flush(apiState);
        logger.success(`Partida concluída via API${result.matchId ? ` (matchId=${result.matchId})` : ''}.`);
        emit('done', { result });
        return result;
      }
      logger.debug('Caminho de API não retornou dados suficientes — caindo para navegação por abas.');
    } catch (err) {
      if (err?.name === 'AbortError') throw err;
      logger.warn(`Falha no caminho de API (${err.message}) — caindo para navegação por abas.`);
    }

    if (!config.playwrightFallback.enabled) {
      const result = await flush(createState(expectedMatchId, emit));
      emit('done', { result });
      return result;
    }
  }

  if (signal?.aborted) throw abortError();

  // ── Caminho tradicional: página humana + navegação por abas (fallback, comportamento original) ──
  const state = createState(expectedMatchId, emit);

  const attemptOnce = async () => {
    let pageHandle;
    try {
      if (resilience) await resilience.microDelay('MICRO_DELAY_BEFORE_OPEN');

      pageHandle = await goToMatch(
        browser,
        url,
        async (responseUrl, json, status) => {
          try {
            await handleResponse(state, responseUrl, json, status);
          } catch (err) {
            logger.error(`Erro ao processar resposta de rede (${responseUrl}): ${err.message}`);
          }
        },
        { resilience },
      );

      if (resilience) await resilience.microDelay('MICRO_DELAY_AFTER_OPEN');

      emit('navigating-tabs');
      await navigateTabs(pageHandle.page, { resilience, signal });
      await sleep(config.delays.trailingNetwork);
      emit('tabs-done');

      // O endpoint base da partida (categoria 'match') é do que depende identificar o
      // campeonato/temporada para organizar matches/{temporada}/ (ver flush()). Na prática, nem
      // toda partida expõe essa chamada como uma resposta de rede "nova" durante a navegação
      // normal (ex.: o Chromium pode servi-la do cache HTTP local em vez de baixá-la de novo) —
      // por isso, se ainda não foi capturada, forçamos uma navegação direta a ela na mesma
      // página/sessão CDP já aberta, o que a faz passar pelo mesmo `handleResponse` de sempre.
      if (state.targetMatchId && !state.captured.has('match')) {
        try {
          await pageHandle.page.goto(`${config.network.baseUrl}/api/v1/event/${state.targetMatchId}`, {
            waitUntil: 'domcontentloaded',
            timeout: config.timeouts.navigation,
          });
          await sleep(1500);
        } catch (err) {
          logger.debug(`Falha ao forçar captura do endpoint base da partida: ${err.message}`);
        }
      }

      // Mesma lógica acima, pro mercado 1X2 (odds) — pra Central de Análises (admin). A aba
      // "Odds" já é clicada por navigateTabs() (ver core/config.js#tabs.names), mas nem toda
      // partida dispara essa chamada de rede de novo durante a navegação normal (cache do
      // Chromium, mercado ainda não carregado no momento do clique, etc.) — força direto se não
      // veio sozinho. Categoria dinâmica `odds_1_all`, ver collector/parser.js#classifyUrl.
      if (state.targetMatchId && ![...state.captured.keys()].some((k) => k.startsWith('odds_'))) {
        try {
          await pageHandle.page.goto(`${config.network.baseUrl}/api/v1/event/${state.targetMatchId}/odds/1/all`, {
            waitUntil: 'domcontentloaded',
            timeout: config.timeouts.navigation,
          });
          await sleep(1500);
        } catch (err) {
          logger.debug(`Falha ao forçar captura de odds: ${err.message}`);
        }
      }
    } finally {
      if (pageHandle) await closeMatchPage(pageHandle);
    }
  };

  try {
    if (resilience) {
      await resilience.runWithRetry(attemptOnce, `Partida ${url}`, signal);
    } else {
      await attemptOnce();
    }
  } catch (err) {
    if (err?.name === 'AbortError') {
      logger.warn(`Coleta de ${url} cancelada pelo usuário.`);
      throw err;
    }
    logger.error(`Erro ao carregar a partida ${url}: ${err.message}`);
    state.warnings.push(`Erro ao carregar a página: ${err.message}`);
    emit('error', { message: err.message });
  }

  emit('flushing');
  const result = await flush(state);
  logger.success(`Partida concluída${result.matchId ? ` (matchId=${result.matchId})` : ''}.`);
  emit('done', { result });
  return result;
}
