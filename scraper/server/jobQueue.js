// Fila de coleta única (Job Queue) — substitui o antigo "dispara tudo de uma vez e deixa o
// Resilience Engine throttlar" por um modelo explícito:
//
//   solicitações -> fila (waiting, ordenada por prioridade) -> worker pool (até
//   MAX_CONCURRENT_PAGES simultâneos, todos no MESMO Browser/BrowserContext) -> Playwright
//   (ou API direta, ver collector/apiCollector.js) -> Postgres local (sync/matchSync.js)
//
// Estados de um job: waiting -> running -> (syncing) -> completed | failed | skipped.
// Falha completa (esgotado o retry interno do Resilience Engine dentro de UMA tentativa) volta
// o job para "waiting" com backoff curto (1s/2s/4s — config.queue.retryBaseDelayMs) até
// config.queue.maxRetries tentativas; depois disso vira "failed" definitivo e a fila segue para
// o próximo job (um job ruim nunca trava os demais).
//
// O timer de desligamento do navegador (engineContext.js#scheduleIdleShutdown) só é armado
// quando a fila fica REALMENTE vazia (nenhum job waiting/running) — nunca entre jobs de um
// mesmo lote.
import { randomUUID } from 'node:crypto';
import config from '../core/config.js';
import logger from '../core/logger.js';
import { processMatch } from '../collector/collector.js';
import { parseExpectedMatchId } from '../collector/captureState.js';
import { syncMatchToDb } from '../sync/matchSync.js';
import { findMatchBySofascoreId } from '../sync/matchWrites.js';
import { ensureEngine, acquirePageSlot, scheduleIdleShutdown } from './engineContext.js';
import { broadcast } from './sse.js';
import * as metrics from './metrics.js';

const jobs = new Map(); // id -> job (histórico completo, para /api/runs)
const waiting = []; // ids aguardando execução, nunca ordenado in-place — reordenado a cada pump()
const activeEventIds = new Set(); // eventIds em waiting OU running — evita coleta duplicada
const controllers = new Map(); // id -> AbortController, só existe enquanto o job está rodando
const cancelledJobIds = new Set(); // ids cancelados enquanto aguardavam um retry com backoff
const MAX_JOBS_KEPT = 500;

let activeWorkers = 0;

function nowIso() {
  return new Date().toISOString();
}

// ── Prioridade ────────────────────────────────────────────────────────────────────────────
// 0 = ao vivo, 1 = hoje, 2 = amanhã, 3 = futuro, 4 = passado/antigo, 5 = desconhecido (URL
// avulsa colada manualmente, sem metadados de descoberta).
const PRIORITY = { live: 0, today: 1, tomorrow: 2, future: 3, past: 4, unknown: 5 };

function startOfDay(d) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

export function computePriority({ kickoff, statusType } = {}) {
  const type = String(statusType ?? '').toLowerCase();
  if (type === 'inprogress' || type === 'in_progress' || type === 'live') return PRIORITY.live;
  if (!kickoff) return PRIORITY.unknown;
  const kickoffDate = new Date(kickoff);
  if (Number.isNaN(kickoffDate.getTime())) return PRIORITY.unknown;
  const diffDays = Math.round((startOfDay(kickoffDate) - startOfDay(new Date())) / 86400000);
  if (diffDays < 0) return PRIORITY.past;
  if (diffDays === 0) return PRIORITY.today;
  if (diffDays === 1) return PRIORITY.tomorrow;
  return PRIORITY.future;
}

// ── Registro (histórico) ─────────────────────────────────────────────────────────────────

function putJob(job) {
  jobs.set(job.id, job);
  pruneJobs();
  return job;
}

function patchJob(id, patch) {
  const prev = jobs.get(id);
  if (!prev) return null;
  const partial = typeof patch === 'function' ? patch(prev) : patch;
  const next = { ...prev, ...partial };
  jobs.set(id, next);
  broadcast('run-update', next);
  return next;
}

function pruneJobs() {
  if (jobs.size <= MAX_JOBS_KEPT) return;
  const finished = [...jobs.values()]
    .filter((j) => ['completed', 'failed', 'skipped'].includes(j.state))
    .sort((a, b) => (a.finishedAt || '').localeCompare(b.finishedAt || ''));
  while (jobs.size > MAX_JOBS_KEPT && finished.length > 0) {
    jobs.delete(finished.shift().id);
  }
}

export function getRun(id) {
  return jobs.get(id) ?? null;
}

export function listRuns({ limit = 100, batchId } = {}) {
  let all = [...jobs.values()].sort((a, b) => (b.createdAt || '').localeCompare(a.createdAt || ''));
  if (batchId) all = all.filter((j) => j.batchId === batchId);
  return all.slice(0, limit);
}

export function activeCount() {
  return [...jobs.values()].filter((j) => j.state === 'waiting' || j.state === 'running' || j.state === 'syncing').length;
}

export function queueStatus() {
  return { size: waiting.length, running: activeWorkers, maxConcurrentPages: config.queue.maxConcurrentPages };
}

// Cancela um job em qualquer estado não-terminal:
//   - "waiting" parado na fila (nunca começou, ou entre tentativas de retry): removido
//     imediatamente, sem gastar navegador com ele.
//   - "running"/"syncing": aborta o AbortSignal passado a collector/collector.js — interrompe
//     uma espera de retry/backoff em andamento imediatamente (ver resilience/retry.js), ou o
//     job termina assim que o passo atual (ex.: uma navegação já em curso) concluir.
// Devolve false se o job não existe ou já está num estado terminal (nada para cancelar).
export function cancelJob(id) {
  const job = jobs.get(id);
  if (!job) return false;
  if (['completed', 'failed', 'skipped'].includes(job.state)) return false;

  cancelledJobIds.add(id);

  if (job.state === 'waiting') {
    const idx = waiting.indexOf(id);
    if (idx !== -1) waiting.splice(idx, 1);
    patchJob(id, { state: 'failed', finishedAt: nowIso(), error: 'Cancelado pelo usuário.' });
    finishJob(job);
    return true;
  }

  const controller = controllers.get(id);
  if (controller) controller.abort();
  patchJob(id, { warnings: [...job.warnings, 'Cancelamento solicitado — parando assim que possível.'] });
  return true;
}

// ── Enfileiramento ────────────────────────────────────────────────────────────────────────

// `meta.kickoff`/`meta.statusType` alimentam a prioridade (ver computePriority); ambos
// opcionais — uma URL colada manualmente sem esses dados cai na prioridade mais baixa
// ("unknown"), exceto quando `meta.urgent` é passado (usado pela coleta manual avulsa, que
// deve furar a fila por ser uma ação explícita do admin agora).
export function enqueue(url, syncOptions = {}, meta = {}) {
  const eventId = meta.eventId ?? parseExpectedMatchId(url);

  if (eventId && activeEventIds.has(eventId)) {
    const existing = [...jobs.values()].find(
      (j) => j.eventId === eventId && (j.state === 'waiting' || j.state === 'running' || j.state === 'syncing'),
    );
    if (existing) {
      logger.debug(`Job para eventId=${eventId} já está na fila/rodando — ignorando duplicata.`);
      return existing;
    }
  }

  if (waiting.length >= config.queue.sizeLimit) {
    throw new Error(`Fila cheia (limite de ${config.queue.sizeLimit} — ver QUEUE_SIZE_LIMIT).`);
  }

  const job = {
    id: randomUUID(),
    url,
    eventId,
    batchId: meta.batchId ?? null,
    priority: meta.urgent ? PRIORITY.live : computePriority(meta),
    state: 'waiting',
    createdAt: nowIso(),
    startedAt: null,
    finishedAt: null,
    attempts: 0,
    maxAttempts: 1 + config.queue.maxRetries,
    events: [],
    capturedCategories: [],
    sofascoreMatchId: null,
    matchRowId: null,
    warnings: [],
    error: null,
    summary: null,
    collectedVia: null,
    syncOptions,
  };

  putJob(job);
  if (eventId) activeEventIds.add(eventId);
  waiting.push(job.id);
  broadcast('run-update', job);
  // `pump()` pode ter iniciado processJob(job) de forma síncrona (até seu primeiro await), que
  // já grava um estado mais novo no Map via patchJob — devolvemos essa versão mais fresca em
  // vez do objeto `job` local, que pode estar defasado.
  pump();
  return jobs.get(job.id) ?? job;
}

export function enqueueBatch(items, syncOptions = {}) {
  const batchId = randomUUID();
  const created = items.map(({ url, kickoff, statusType, eventId }) =>
    enqueue(url, syncOptions, { batchId, kickoff, statusType, eventId }),
  );
  return { batchId, jobs: created };
}

// ── Worker pool ───────────────────────────────────────────────────────────────────────────
// Nunca abre um segundo Chromium: `activeWorkers` limita quantos jobs rodam ao mesmo tempo,
// todos compartilhando o único Browser/BrowserContext geridos por engineContext.js — cada
// worker adquire sua própria página (aba) dentro dele via acquirePageSlot().

function dequeueNext() {
  if (waiting.length === 0) return null;
  let bestIdx = 0;
  for (let i = 1; i < waiting.length; i += 1) {
    const a = jobs.get(waiting[i]);
    const b = jobs.get(waiting[bestIdx]);
    if (!a) continue;
    if (!b || a.priority < b.priority || (a.priority === b.priority && a.createdAt < b.createdAt)) bestIdx = i;
  }
  const [id] = waiting.splice(bestIdx, 1);
  return jobs.get(id);
}

function pump() {
  while (activeWorkers < config.queue.maxConcurrentPages && waiting.length > 0) {
    const job = dequeueNext();
    if (!job) break;
    activeWorkers += 1;
    processJob(job)
      .catch((err) => logger.error(`Erro inesperado processando job ${job.id}: ${err.message}`))
      .finally(() => {
        activeWorkers -= 1;
        pump();
      });
  }
  if (activeWorkers === 0 && waiting.length === 0) {
    scheduleIdleShutdown();
  }
}

function finishJob(job) {
  if (job.eventId) activeEventIds.delete(job.eventId);
}

async function shouldSkip(job) {
  if (job.syncOptions.skipIfFinished === false) return null;
  if (job.syncOptions.matchId) return null;
  if (!job.eventId) return null;
  const existing = await findMatchBySofascoreId(Number(job.eventId));
  if (existing?.status === 'finished') return existing;
  return null;
}

async function processJob(job) {
  // `job` é a referência devolvida por dequeueNext() — pode já estar desatualizada em relação
  // ao registro canônico (jobs.get(job.id)), já que patchJob() sempre grava um objeto NOVO no
  // Map em vez de mutar. Por isso nunca escrevemos em `job.*` diretamente aqui: o contador de
  // tentativas vive só nesta variável local, e cada leitura de estado usa jobs.get(job.id).
  const attempts = job.attempts + 1;
  patchJob(job.id, { state: 'running', startedAt: job.startedAt ?? nowIso(), attempts });

  const controller = new AbortController();
  controllers.set(job.id, controller);

  const onEvent = (evt) => {
    const current = jobs.get(job.id);
    if (!current) return;
    const patch = { events: [...current.events, { ...evt, at: nowIso() }] };
    if (evt.type === 'match-identified') patch.sofascoreMatchId = evt.matchId;
    if (evt.type === 'captured') patch.capturedCategories = [...new Set([...current.capturedCategories, evt.category])];
    if (evt.type === 'trying-api') patch.collectedVia = 'api';
    if (evt.type === 'navigating-tabs') patch.collectedVia = 'browser';
    patchJob(job.id, patch);
  };

  let release;
  const startedAt = Date.now();
  try {
    const alreadyFinished = await shouldSkip(job);
    if (alreadyFinished) {
      patchJob(job.id, {
        state: 'skipped',
        finishedAt: nowIso(),
        matchRowId: alreadyFinished.id,
        warnings: ['Já importada e finalizada — coleta pulada para economizar recursos.'],
      });
      metrics.recordSkip();
      finishJob(job);
      return;
    }

    const { browser, resilience } = await ensureEngine();
    release = await acquirePageSlot();

    if (resilience) await resilience.beforeMatch();
    const collected = await processMatch(browser, job.url, { resilience, onEvent, signal: controller.signal });
    if (resilience) await resilience.afterMatch();

    if (!collected.matchId) {
      throw new Error('Nenhum dado relevante foi capturado para esta partida.');
    }

    patchJob(job.id, { state: 'syncing' });
    const syncResult = await syncMatchToDb(collected, job.syncOptions);
    const elapsedMs = Date.now() - startedAt;

    patchJob(job.id, {
      state: 'completed',
      finishedAt: nowIso(),
      warnings: [...collected.warnings, ...syncResult.warnings],
      matchRowId: syncResult.match.id,
      summary: {
        teamsCreated: syncResult.teamOutcomes.filter((t) => t.action === 'created').length,
        playersCreated: syncResult.playerOutcomes.filter((p) => p.action === 'created').length,
        statsImported: syncResult.statsImported,
        eventsImported: syncResult.eventsImported,
        playerStatsImported: syncResult.playerStatsImported,
      },
    });
    logger.info(
      `Job concluído em ${(elapsedMs / 1000).toFixed(1)}s via ${jobs.get(job.id)?.collectedVia ?? '?'} ` +
        `(${jobs.get(job.id)?.capturedCategories.length ?? 0} categorias, ${syncResult.playerStatsImported} jogador(es)).`,
    );
    metrics.recordSuccess(elapsedMs, jobs.get(job.id)?.collectedVia);
    finishJob(job);
  } catch (err) {
    if (err?.name === 'AbortError' || cancelledJobIds.has(job.id)) {
      // Cancelamento explícito do admin (ver cancelJob acima) — nunca tenta de novo.
      logger.warn(`Job ${job.url} cancelado pelo usuário.`);
      patchJob(job.id, { state: 'failed', finishedAt: nowIso(), error: 'Cancelado pelo usuário.' });
      cancelledJobIds.delete(job.id);
      finishJob(job);
    } else if (attempts < job.maxAttempts) {
      const delayMs = config.queue.retryBaseDelayMs * 2 ** (attempts - 1);
      logger.warn(
        `Job ${job.url} falhou (tentativa ${attempts}/${job.maxAttempts}): ${err.message}. ` +
          `Nova tentativa em ${delayMs}ms.`,
      );
      patchJob(job.id, { state: 'waiting', error: err.message });
      setTimeout(() => {
        // O job pode ter sido cancelado enquanto esperava o backoff — nesse caso cancelJob()
        // já marcou "failed"; só falta limpar a flag e não reenfileirar.
        if (cancelledJobIds.has(job.id)) {
          cancelledJobIds.delete(job.id);
          return;
        }
        waiting.push(job.id);
        pump();
      }, delayMs).unref?.();
    } else {
      logger.error(`Job ${job.url} falhou definitivamente após ${attempts} tentativa(s): ${err.message}`);
      patchJob(job.id, { state: 'failed', finishedAt: nowIso(), error: err.message });
      metrics.recordFailure();
      finishJob(job);
    }
  } finally {
    controllers.delete(job.id);
    if (release) release();
  }
}
