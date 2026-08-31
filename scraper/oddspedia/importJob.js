import { randomUUID } from 'node:crypto';
import logger from '../core/logger.js';
import config from '../core/config.js';
import { broadcast } from '../server/sse.js';
import { connect } from './cdpSession.js';
import { collectMatchOffers, RetryableError, CloudflareChallengeError } from './client.js';
import { linkCompetitionMatches } from './discovery.js';
import { upsertOffersForMatch, setOddspediaUrl } from './sync.js';
import { resolveMarketName, resolveSelectionLabel } from './marketCatalog.js';

// Rastreador de job próprio em memória, mesmo padrão já usado (e removido) em
// scraper/catalog/importJob.js: Map em memória + broadcast() de server/sse.js com um nome de
// evento próprio (`oddspedia-import-update`), sem mexer em server/jobQueue.js (hardcoded pro
// fluxo Sofascore/Playwright).
const jobs = new Map();
const cancelledJobIds = new Set();

function patchJob(id, patch) {
  const next = { ...jobs.get(id), ...patch };
  jobs.set(id, next);
  broadcast('oddspedia-import-update', next);
  return next;
}

export function listImportJobs() {
  return [...jobs.values()].sort((a, b) => (b.createdAt > a.createdAt ? 1 : -1));
}

export function getImportJob(id) {
  return jobs.get(id) ?? null;
}

export function cancelImportJob(id) {
  const job = jobs.get(id);
  if (!job) return null;
  if (job.state === 'completed' || job.state === 'failed' || job.state === 'cancelled') return job;
  cancelledJobIds.add(id);
  return job;
}

// ── Job de descoberta/vínculo (não grava nada — só devolve pares pro admin revisar) ──────────

// `roundLabel` (opcional, ex.: "Rodada 24" — igual aparece no seletor do Oddspedia) busca só
// essa rodada em vez da temporada inteira; vazio/nulo busca só a rodada atual (a que já aparece
// ao abrir a página, sem nenhuma navegação — o caminho mais rápido). Pra temporada inteira, use
// roundLabel: 'all' explicitamente (ver runDiscover).
export function enqueueDiscoverJob({ competitionId, competitionName, competitionUrl, roundLabel }) {
  const id = randomUUID();
  const job = {
    id,
    kind: 'discover',
    state: 'running',
    competitionId,
    competitionName,
    roundLabel: roundLabel || null,
    progress: { done: 0, total: 0 },
    error: null,
    results: null,
    createdAt: new Date().toISOString(),
    startedAt: new Date().toISOString(),
    finishedAt: null,
  };
  jobs.set(id, job);
  broadcast('oddspedia-import-update', job);

  runDiscover(job, competitionUrl, roundLabel).catch((err) => {
    logger.error(`Descoberta Oddspedia ${id} falhou: ${err.message}`);
    patchJob(id, { state: 'failed', error: err.message, finishedAt: new Date().toISOString() });
  });

  return job;
}

async function runDiscover(job, competitionUrl, roundLabel) {
  const browser = await connect();
  try {
    const context = browser.contexts()[0];
    if (!context) throw new Error('Chrome conectado, mas sem nenhuma janela/aba aberta — abra uma aba nele antes.');
    const page = await context.newPage();
    try {
      const onProgress = ({ phase, done, total }) => patchJob(job.id, { progress: { phase, done, total } });
      // 'all' pede a temporada inteira (linkCompetitionMatches sem 5º argumento = comportamento
      // padrão de discoverAllSeasonMatchUrls); qualquer outro valor (inclusive vazio/nulo, que
      // vira "rodada atual" dentro de discoverRoundMatchUrls) busca só aquela rodada.
      const results = roundLabel === 'all'
        ? await linkCompetitionMatches(page, job.competitionName, competitionUrl, onProgress)
        : await linkCompetitionMatches(page, job.competitionName, competitionUrl, onProgress, roundLabel ?? '');
      patchJob(job.id, { state: 'completed', finishedAt: new Date().toISOString(), results });
    } finally {
      await page.close().catch(() => {});
    }
  } finally {
    await browser.close().catch(() => {});
  }
}

// ── Job de coleta (grava odds pras partidas já confirmadas) ─────────────────────────────────

const MAX_RETRIES = 3;

async function collectWithRetry(page, url, bookmakers, onWaiting) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await collectMatchOffers(page, url, bookmakers, { onWaitingForChallenge: onWaiting });
    } catch (err) {
      if (!(err instanceof RetryableError) || attempt >= MAX_RETRIES) throw err;
      const waitS = 3 * 2 ** attempt;
      logger.warn(`Retry #${attempt + 1} (${err.message}) — aguardando ${waitS}s...`);
      await new Promise((resolve) => setTimeout(resolve, waitS * 1000));
    }
  }
}

// `pairs`: [{ matchId (EntreOdds), oddspediaUrl }] — já confirmados, seja pela descoberta acima
// ou por já terem `matches.oddspedia_url` salvo de uma coleta anterior.
export function enqueueCollectJob({ pairs }) {
  const id = randomUUID();
  const job = {
    id,
    kind: 'collect',
    state: 'running',
    progress: { done: 0, total: pairs.length },
    waitingForChallenge: false,
    error: null,
    summary: null,
    createdAt: new Date().toISOString(),
    startedAt: new Date().toISOString(),
    finishedAt: null,
  };
  jobs.set(id, job);
  broadcast('oddspedia-import-update', job);

  runCollect(job, pairs).catch((err) => {
    logger.error(`Coleta Oddspedia ${id} falhou: ${err.message}`);
    patchJob(id, { state: 'failed', error: err.message, finishedAt: new Date().toISOString() });
  });

  return job;
}

async function runCollect(job, pairs) {
  const browser = await connect();
  let done = 0;
  let oddsWritten = 0;
  let matchesFailed = 0;

  try {
    const context = browser.contexts()[0];
    if (!context) throw new Error('Chrome conectado, mas sem nenhuma janela/aba aberta — abra uma aba nele antes.');

    for (const pair of pairs) {
      if (cancelledJobIds.has(job.id)) {
        cancelledJobIds.delete(job.id);
        patchJob(job.id, { state: 'cancelled', finishedAt: new Date().toISOString() });
        return;
      }

      const page = await context.newPage();
      try {
        const offersWithMovements = await collectWithRetry(
          page,
          pair.oddspediaUrl,
          config.oddspedia.targetBookmakers,
          () => patchJob(job.id, { waitingForChallenge: true }),
        );
        patchJob(job.id, { waitingForChallenge: false });

        const written = await upsertOffersForMatch(pair.matchId, offersWithMovements, {
          resolveMarketName,
          resolveSelectionLabel,
        });
        oddsWritten += written;
        await setOddspediaUrl(pair.matchId, pair.oddspediaUrl);
      } catch (err) {
        matchesFailed += 1;
        patchJob(job.id, { waitingForChallenge: false });
        const label = err instanceof CloudflareChallengeError ? 'Cloudflare não resolvido a tempo' : err.message;
        logger.warn(`Falha ao coletar ${pair.oddspediaUrl}: ${label}`);
      } finally {
        await page.close().catch(() => {});
      }

      done += 1;
      patchJob(job.id, { progress: { done, total: pairs.length } });

      if (done < pairs.length) await new Promise((resolve) => setTimeout(resolve, 2000 + Math.random() * 3000));
    }

    patchJob(job.id, {
      state: 'completed',
      finishedAt: new Date().toISOString(),
      summary: { matchesCollected: pairs.length - matchesFailed, matchesFailed, oddsWritten },
    });
  } finally {
    await browser.close().catch(() => {});
  }
}
