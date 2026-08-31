/**
 * Constrói e mescla a fila de processamento a partir das partidas descobertas.
 *
 * Regra central (descoberta incremental, ver README.md): a mesclagem é sempre uma união por
 * `eventId`. Uma partida já conhecida nunca é duplicada, e seu estado de processamento
 * (`state`, `attempts`, `lastError`) é sempre preservado — só os dados factuais da partida em
 * si (data, status, rodada...) são atualizados, para refletir remarcações/adiamentos sem perder
 * o progresso já feito pelo coletor.
 */
export const QUEUE_STATES = Object.freeze({
  PENDING: 'PENDING',
  RUNNING: 'RUNNING',
  COMPLETED: 'COMPLETED',
  FAILED: 'FAILED',
  SKIPPED: 'SKIPPED',
});

function toQueueItem(match, now) {
  const { extra, urlIsFallback, ...rest } = match;
  return {
    ...rest,
    extra,
    urlIsFallback,
    state: QUEUE_STATES.PENDING,
    discoveredAt: now,
    updatedAt: now,
    attempts: 0,
    lastError: null,
  };
}

/**
 * Mescla as partidas recém-descobertas com a fila persistida anteriormente.
 * @param {Array} discoveredMatches partidas normalizadas encontradas nesta execução
 * @param {Array} existingItems itens da fila carregados de `queueStore.loadQueue`
 * @returns {{ items: Array, added: number, updated: number, unchanged: number }}
 */
export function buildQueue(discoveredMatches, existingItems = []) {
  const now = new Date().toISOString();
  const existingByEventId = new Map(existingItems.map((item) => [String(item.eventId), item]));
  const seen = new Set();

  let added = 0;
  let updated = 0;
  let unchanged = 0;

  const merged = discoveredMatches.map((match) => {
    const key = String(match.eventId);
    seen.add(key);
    const existing = existingByEventId.get(key);

    if (!existing) {
      added += 1;
      return toQueueItem(match, now);
    }

    const factualChanged =
      existing.kickoff !== match.kickoff ||
      existing.status?.type !== match.status?.type ||
      existing.round !== match.round ||
      existing.url !== match.url;

    if (factualChanged) updated += 1;
    else unchanged += 1;

    return {
      ...existing,
      // Dados factuais: sempre atualizados com o que foi descoberto agora.
      url: match.url,
      tournament: match.tournament,
      country: match.country,
      season: match.season,
      round: match.round,
      stage: match.stage,
      homeTeam: match.homeTeam,
      awayTeam: match.awayTeam,
      kickoff: match.kickoff,
      status: match.status,
      slug: match.slug,
      urlIsFallback: match.urlIsFallback,
      extra: match.extra,
      updatedAt: factualChanged ? now : existing.updatedAt,
      // Progresso de processamento do coletor: nunca sobrescrito pela descoberta.
      state: existing.state,
      attempts: existing.attempts ?? 0,
      lastError: existing.lastError ?? null,
    };
  });

  // Partidas que já estavam na fila mas não vieram na descoberta atual (ex.: uma rodada falhou
  // nesta execução) são preservadas — a união nunca remove itens, só adiciona/atualiza.
  const preserved = existingItems.filter((item) => !seen.has(String(item.eventId)));

  return { items: [...merged, ...preserved], added, updated, unchanged };
}

/** Transição pura de estado de um item da fila — usada pelo coletor ao processar a fila. */
export function transitionItem(item, state, extra = {}) {
  return {
    ...item,
    state,
    updatedAt: new Date().toISOString(),
    attempts: state === QUEUE_STATES.RUNNING ? (item.attempts ?? 0) + 1 : item.attempts ?? 0,
    lastError: state === QUEUE_STATES.FAILED ? extra.error ?? item.lastError : item.lastError,
  };
}

/** Encontra o próximo item ainda não processado (para retomar exatamente de onde parou). */
export function nextPending(items) {
  return items.find((item) => item.state === QUEUE_STATES.PENDING) ?? null;
}

export function summarize(items) {
  const summary = { total: items.length };
  for (const state of Object.values(QUEUE_STATES)) {
    summary[state] = items.filter((item) => item.state === state).length;
  }
  return summary;
}
