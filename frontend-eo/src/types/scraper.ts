/**
 * Formas devolvidas pelo servidor LOCAL do scraper (`scraper/server`) —
 * nada disso vem do backend Django. Só os campos que a tela Admin > Coleta
 * Automática realmente usa (ver `scraper/server/jobQueue.js` e
 * `scraper/discovery/README.md`, seção "Formato da fila", para a forma completa).
 */

export interface DiscoveredMatch {
  eventId: number;
  url: string;
  homeTeam: string;
  awayTeam: string;
  kickoff: string | null;
  /** `type` normalizado pelo scraper (ver `discovery/normalizers.js#normalizeStatus`): `not_started`/`in_progress`/`finished`/`postponed`/`canceled`/`interrupted`/`suspended`/`abandoned`/`delayed`/`unknown`. */
  status: { code: number; description: string; type: string };
  round: number | null;
  /** Fase, quando distinta do nome do campeonato (ex.: "Quarterfinals", "Group A") — `null` em rodadas normais de liga, onde `round` já basta. */
  stage: string | null;
  /** Presente quando esta partida já existe no catálogo (ver server/discoveryService.js#annotateAlreadyImported). */
  alreadyImported: {
    status: "scheduled" | "live" | "finished";
    homeScore: number;
    awayScore: number;
    missingNewFields: boolean;
    missingStats: boolean;
  } | null;
}

export interface DiscoverResult {
  tournament: { id: number; name: string; country: string | null };
  season: { id: number; name: string | null; year: string | null };
  matches: DiscoveredMatch[];
  report: {
    matchesFound: number;
    unitsAttempted: number;
    unitsFailed: number;
    errors: string[];
  };
}

export interface DiscoverBatchItemResult {
  tournament: string;
  season: string;
  ok: boolean;
  report?: DiscoverResult["report"];
  error?: string;
}

export interface DiscoverBatchResult {
  results: DiscoverBatchItemResult[];
  matches: DiscoveredMatch[];
}

export type RunState = "waiting" | "running" | "syncing" | "completed" | "failed" | "skipped";

export interface ScraperRun {
  id: string;
  url: string;
  eventId: number | null;
  batchId: string | null;
  state: RunState;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  attempts: number;
  maxAttempts: number;
  warnings: string[];
  error: string | null;
  matchRowId: string | null;
  summary: {
    teamsCreated: number;
    playersCreated: number;
    statsImported: number;
    eventsImported: number;
    playerStatsImported: number;
  } | null;
  collectedVia: "api" | "browser" | null;
}

export interface ScraperStatus {
  engine: { running: boolean; [k: string]: unknown };
  activeRuns: number;
  queue: { size: number; running: number; maxConcurrentPages: number };
}
