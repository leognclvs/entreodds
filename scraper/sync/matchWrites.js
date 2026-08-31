// Escrita de matches/match_events/player_match_stats contra o backend Django — adaptado de
// matchWrites.js (que falava SQL direto com o Postgres local, ver git history). A permissão de
// escrita no Django (IsStaffOrReadOnly, ver backend-eo/apps/core/permissions.py) já cobre o papel
// que a service role/role apostas_app cumpria antes: só precisa autenticar como staff.
import { get, post, patch, del, listAll } from './djangoClient.js';

export async function findMatchBySofascoreId(sofascoreId) {
  if (!sofascoreId) return null;
  const { results } = await get('/catalog/matches/', { sofascore_id: sofascoreId });
  return results[0] ?? null;
}

// Versão enxuta de findMatchBySofascoreId, por id em vez de sofascore_id — usada quando
// options.matchId já é conhecido (recoleta forçada de uma partida específica), pra saber se
// finished_at já foi gravado antes de decidir se grava de novo agora.
export async function getMatchStateById(id) {
  if (!id) return null;
  try {
    return await get(`/catalog/matches/${id}/`);
  } catch {
    return null;
  }
}

// Consulta em lote (usada pra anotar resultados de descoberta com "já importada" antes do admin
// selecionar o que coletar). O endpoint não suporta `IN (...)`, então uma requisição por id —
// aceitável aqui: só roda quando o admin abre a tela de descoberta, nunca no caminho de coleta.
export async function findMatchesBySofascoreIds(sofascoreIds) {
  const ids = sofascoreIds.filter((id) => id != null);
  if (ids.length === 0) return new Map();
  const found = await Promise.all(
    ids.map(async (id) => {
      const { results } = await get('/catalog/matches/', { sofascore_id: id });
      return results[0] ?? null;
    }),
  );
  return new Map(found.filter(Boolean).map((row) => [row.sofascore_id, row]));
}

// "Modo Ao Vivo" — partidas marcadas pra re-coleta automática, excluindo as já finalizadas. Sem
// filtro dedicado de `live_tracking_enabled` no backend — a lista de partidas é pequena o
// bastante (nunca todo o histórico, só o que está em aberto) pra filtrar em memória em vez de
// pedir um filtro novo só para isso.
export async function listLiveTrackedMatches() {
  const all = await listAll('/catalog/matches/', { status: 'live' });
  const scheduled = await listAll('/catalog/matches/', { status: 'scheduled' });
  return [...all, ...scheduled].filter((m) => m.live_tracking_enabled);
}

export async function clearLiveTracking(matchIds) {
  const ids = matchIds.filter((id) => id != null);
  await Promise.all(
    ids.map((id) => patch(`/catalog/matches/${id}/`, { live_tracking_enabled: false, live_tracking_delay_until: null })),
  );
}

export async function upsertMatch(matchId, payload) {
  if (matchId) return patch(`/catalog/matches/${matchId}/`, payload);
  return post('/catalog/matches/', payload);
}

// player_id nas linhas vindas dos parsers puros vira `player` (nome do campo FK no Django).
function toEventPayload({ player_id, ...rest }) {
  return player_id !== undefined ? { ...rest, player: player_id } : rest;
}

// extra_stats é NOT NULL DEFAULT dict no Django (JSONField) — applyImportResult() (reaproveitado
// do parser original) usa `null` pra "sem estatísticas extras"; convertemos aqui pra `{}`.
function toPlayerStatPayload({ id, player_id, extra_stats, ...rest }) {
  const payload = { ...rest, extra_stats: extra_stats ?? {} };
  return player_id !== undefined ? { ...payload, player: player_id } : payload;
}

export async function replaceMatchEvents(matchId, events) {
  const existing = await listAll('/catalog/match-events/', { match: matchId });
  await Promise.all(existing.map((e) => del(`/catalog/match-events/${e.id}/`)));
  if (events.length === 0) return;
  await Promise.all(events.map((e) => post('/catalog/match-events/', { ...toEventPayload(e), match: matchId })));
}

export async function replacePlayerMatchStats(matchId, stats) {
  const existing = await listAll('/catalog/player-match-stats/', { match: matchId });
  await Promise.all(existing.map((s) => del(`/catalog/player-match-stats/${s.id}/`)));
  if (stats.length === 0) return;
  await Promise.all(
    stats.map((s) => post('/catalog/player-match-stats/', { ...toPlayerStatPayload(s), match: matchId })),
  );
}
