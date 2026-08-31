// Contadores simples em memória — expostos em GET /metrics (ver server/app.js) e usados nos
// logs estruturados de cada job (ver server/jobQueue.js#processJob).
import { engineStatus } from './engineContext.js';
import { queueStatus, activeCount } from './jobQueue.js';

let completedJobs = 0;
let failedJobs = 0;
let skippedJobs = 0;
let viaApi = 0;
let viaBrowser = 0;
let totalCollectionMs = 0;
let collectionSamples = 0;
let lastCollectionAt = null;
const startedAt = Date.now();

// Janela deslizante de 1 min para "jobsPerMinute" — mesma ideia de resilience/rateLimiter.js.
const completionTimestamps = [];

export function recordSuccess(elapsedMs, via) {
  completedJobs += 1;
  totalCollectionMs += elapsedMs;
  collectionSamples += 1;
  lastCollectionAt = new Date().toISOString();
  if (via === 'api') viaApi += 1;
  else if (via === 'browser') viaBrowser += 1;
  completionTimestamps.push(Date.now());
  pruneTimestamps();
}

export function recordFailure() {
  failedJobs += 1;
}

export function recordSkip() {
  skippedJobs += 1;
}

function pruneTimestamps() {
  const cutoff = Date.now() - 60_000;
  while (completionTimestamps.length > 0 && completionTimestamps[0] < cutoff) {
    completionTimestamps.shift();
  }
}

function formatDuration(ms) {
  if (ms < 1000) return `${ms}ms`;
  const s = ms / 1000;
  if (s < 60) return `${s.toFixed(1)}s`;
  return `${Math.floor(s / 60)}m${Math.round(s % 60)}s`;
}

export function snapshot() {
  pruneTimestamps();
  const q = queueStatus();
  const mem = process.memoryUsage();
  return {
    browserRunning: engineStatus().running,
    queueSize: q.size,
    runningJobs: q.running,
    activeJobs: activeCount(),
    completedJobs,
    failedJobs,
    skippedJobs,
    collectedViaApi: viaApi,
    collectedViaBrowser: viaBrowser,
    averageCollectionTime: collectionSamples > 0 ? formatDuration(totalCollectionMs / collectionSamples) : null,
    memoryUsage: `${Math.round(mem.rss / 1024 / 1024)}MB (rss)`,
    browserUptime: engineStatus().running ? formatDuration(engineStatus().uptimeMs) : null,
    lastCollection: lastCollectionAt,
    jobsPerMinute: completionTimestamps.length,
    serverUptime: formatDuration(Date.now() - startedAt),
  };
}
