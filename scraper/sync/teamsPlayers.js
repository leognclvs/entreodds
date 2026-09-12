// CRUD de times/jogadores contra o backend Django — adaptado de teamsPlayers.js (que falava SQL
// direto com o Postgres local, ver git history). Sem paginação manual pra montar: djangoClient.
// listAll já segue o `next` do DRF e devolve a lista inteira, do mesmo jeito que a query
// `SELECT * FROM x` sem WHERE fazia antes.
import { listAll, post, patch, del } from './djangoClient.js';

// FK no Django é exposta pelo nome do campo (`team`), não `team_id` — o resto do scraper (parsers
// puros, matchSync.js) ainda pensa em `team_id` internamente, então a tradução fica só aqui, na
// borda de I/O. `photo_url` também não existe no Django (Player.photo é upload de arquivo, não
// texto) — descartado aqui; quem grava foto de verdade é sync/playerPhotos.js, via multipart.
function toPlayerPayload({ team_id, photo_url, ...rest }) {
  return team_id !== undefined ? { ...rest, team: team_id } : rest;
}

// ─── Teams ────────────────────────────────────────────────────────────────────

export async function getTeams() {
  return listAll('/catalog/teams/');
}

export async function createTeam(t) {
  return post('/catalog/teams/', t);
}

export async function updateTeam(id, t) {
  return patch(`/catalog/teams/${id}/`, t);
}

export async function deleteTeam(id) {
  await del(`/catalog/teams/${id}/`);
}

// ─── Players ──────────────────────────────────────────────────────────────────
// O serializer do Django (PlayerSerializer) já devolve `team_name` — não precisa de um segundo
// JOIN manual como no antigo attachTeamName().

export async function getPlayers() {
  return listAll('/catalog/players/');
}

export async function createPlayer(p) {
  return post('/catalog/players/', toPlayerPayload(p));
}

export async function updatePlayer(id, p) {
  return patch(`/catalog/players/${id}/`, toPlayerPayload(p));
}

export async function deletePlayer(id) {
  await del(`/catalog/players/${id}/`);
}

// ─── Competitions / Seasons (somente leitura — usados no formulário de coleta) ────────

export async function getCompetitions() {
  return listAll('/catalog/competitions/');
}

export async function getSeasons() {
  return listAll('/catalog/seasons/');
}
