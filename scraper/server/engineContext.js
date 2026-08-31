// Lança o Browser + ResilienceEngine SOB DEMANDA (no primeiro job da fila), em vez de no boot
// do servidor, e desliga o navegador automaticamente depois que a fila fica vazia por um
// período (ver scheduleIdleShutdown, chamado por server/jobQueue.js).
//
// Também é dono do "pool de páginas": um semáforo simples que garante no máximo
// config.queue.maxConcurrentPages abas abertas ao mesmo tempo, todas dentro do MESMO Browser +
// BrowserContext — nunca um segundo Chromium. Isso é independente do Resilience Engine (que
// continua controlando *ritmo* — partidas por minuto/hora — não *quantas ao mesmo tempo*).
//
// Por quê: num host cobrado por uso de CPU/memória (ex.: Railway), um Chromium headless parado
// 24h/dia sem fazer nada é o maior gerador de custo deste serviço — o processo Express em si é
// praticamente gratuito enquanto ocioso.
import { launchBrowser } from '../collector/browser.js';
import { ResilienceEngine } from '../resilience/index.js';
import config from '../core/config.js';
import logger from '../core/logger.js';

let browser = null;
let resilience = null;
let startedAt = null;
let resilienceEnabledFlag = true;
let idleTimer = null;
let launching = null; // Promise em andamento, evita duas coletas simultâneas lançarem 2 browsers

export function configureEngine({ resilienceEnabled = true } = {}) {
  resilienceEnabledFlag = resilienceEnabled;
}

function clearIdleTimer() {
  if (idleTimer) {
    clearTimeout(idleTimer);
    idleTimer = null;
  }
}

async function launch() {
  if (browser) return;
  if (launching) return launching;
  launching = (async () => {
    resilience = resilienceEnabledFlag ? new ResilienceEngine() : null;
    browser = await launchBrowser();
    startedAt = Date.now();
    logger.info('Navegador iniciado sob demanda (primeiro job da fila desde o boot ou após ficar ocioso).');
  })();
  try {
    await launching;
  } finally {
    launching = null;
  }
}

// Chamado antes de processar qualquer job — garante que o navegador esteja de pé e cancela
// qualquer desligamento por ociosidade que estivesse agendado.
export async function ensureEngine() {
  clearIdleTimer();
  await launch();
  return { browser, resilience };
}

export function getEngine() {
  if (!browser) throw new Error('Motor ainda não inicializado — chame ensureEngine() antes.');
  return { browser, resilience };
}

export function engineStatus() {
  return {
    running: !!browser,
    startedAt,
    uptimeMs: startedAt ? Date.now() - startedAt : 0,
    resilienceEnabled: !!resilience,
    idleShutdownMs: config.server.idleShutdownMs,
    pageSlots: { inUse: pageSlotsInUse, max: config.queue.maxConcurrentPages },
  };
}

// Chamado pela fila (server/jobQueue.js) só quando ela fica realmente vazia (nenhum job
// waiting/running) — agenda o desligamento do navegador daqui a idleShutdownMs. Se um novo job
// chegar antes disso, `ensureEngine()` cancela o timer.
export function scheduleIdleShutdown() {
  clearIdleTimer();
  idleTimer = setTimeout(() => {
    if (!browser) return;
    logger.info(
      `Fila vazia há ${Math.round(config.server.idleShutdownMs / 60000)} min — desligando o navegador para economizar recursos.`,
    );
    shutdownBrowserOnly().catch((err) => logger.error(`Falha ao desligar o navegador ocioso: ${err.message}`));
  }, config.server.idleShutdownMs);
  idleTimer.unref?.();
}

async function shutdownBrowserOnly() {
  const r = resilience;
  const b = browser;
  browser = null;
  resilience = null;
  startedAt = null;
  if (r) await r.session.close();
  if (b) await b.close();
}

// Desligamento completo (usado só no encerramento do processo, ex.: SIGTERM do host).
export async function shutdownEngine() {
  clearIdleTimer();
  await shutdownBrowserOnly();
}

// ── Pool de páginas (MAX_CONCURRENT_PAGES) ──────────────────────────────────────────────────
// Semáforo simples: até config.queue.maxConcurrentPages "vagas" simultâneas. Cada job da fila
// adquire uma vaga antes de abrir sua própria página (nova aba, não uma reaproveitada — ver
// collector/collector.js, que já mantém o mesmo BrowserContext entre partidas via
// ResilienceEngine.session; abrir uma aba nova por partida evita listeners de rede de uma
// partida vazarem para a próxima) e libera ao terminar.

let pageSlotsInUse = 0;
const pageSlotWaiters = [];

export async function acquirePageSlot() {
  if (pageSlotsInUse < config.queue.maxConcurrentPages) {
    pageSlotsInUse += 1;
    return releasePageSlot;
  }
  await new Promise((resolve) => pageSlotWaiters.push(resolve));
  pageSlotsInUse += 1;
  return releasePageSlot;
}

function releasePageSlot() {
  pageSlotsInUse = Math.max(0, pageSlotsInUse - 1);
  const next = pageSlotWaiters.shift();
  if (next) next();
}
