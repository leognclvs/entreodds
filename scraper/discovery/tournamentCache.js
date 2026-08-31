// Cache PERMANENTE (arquivo `cache/discovery/tournaments.json`) de campeonatos já descobertos —
// evita repetir a busca via UI (browserSearch.js) toda vez que o mesmo campeonato for solicitado
// de novo. Diferente de cache.js (cache em disco, com TTL, para dados que mudam com frequência
// como rodadas/partidas), esta entrada só é invalidada explicitamente (ver invalidate() abaixo).
//
// Antes gravava numa tabela Postgres (sync/db.js) — trocado por um arquivo local (mesmo padrão de
// discovery/queueStore.js: leitura/escrita atômica via discovery/utils.js) para que o Discovery
// Engine continue de verdade independente do resto do projeto (ver README.md, "Arquitetura"): não
// precisa mais de credencial de banco nenhuma para cachear campeonatos.
import path from 'node:path';
import config from './config.js';
import { normalizeText, readJsonFile, writeJsonFile } from './utils.js';
import logger from './logger.js';

function storeFilePath() {
  return path.join(config.cache.dir, 'tournaments.json');
}

// Formato do arquivo: { byId: { [tournament_id]: row }, bySearchTerm: { [termo_normalizado]: tournament_id } }
async function loadStore() {
  const store = await readJsonFile(storeFilePath(), { byId: {}, bySearchTerm: {} });
  return { byId: store.byId ?? {}, bySearchTerm: store.bySearchTerm ?? {} };
}

async function saveStore(store) {
  await writeJsonFile(storeFilePath(), store);
}

function toRow(tournament, searchTerm) {
  return {
    tournament_id: tournament.id,
    season_id: tournament.seasonId ?? null,
    slug: tournament.slug,
    sport: tournament.sport ?? 'football',
    country: tournament.country ?? null,
    display_name: tournament.name,
    search_term: searchTerm ? normalizeText(searchTerm) : null,
    last_verified: new Date().toISOString(),
  };
}

function fromRow(row) {
  return {
    id: Number(row.tournament_id),
    name: row.display_name,
    slug: row.slug,
    country: row.country,
    countrySlug: row.country ? normalizeText(row.country).replace(/\s+/g, '-') : null,
    sport: row.sport,
    seasonId: row.season_id != null ? Number(row.season_id) : null,
    raw: { userCount: 0, cached: true, lastVerified: row.last_verified },
  };
}

// Busca por termo de pesquisa normalizado (ex.: "premier league", "epl" já expandido) — o
// caminho rápido usado por tournamentService.findTournament antes de abrir o navegador.
export async function getCachedBySearchTerm(term) {
  try {
    const store = await loadStore();
    const tournamentId = store.bySearchTerm[normalizeText(term)];
    const row = tournamentId != null ? store.byId[tournamentId] : null;
    return row ? fromRow(row) : null;
  } catch (err) {
    logger.debug(`Falha ao consultar cache de campeonatos por termo: ${err.message}`);
    return null;
  }
}

export async function getCachedByTournamentId(tournamentId) {
  try {
    const store = await loadStore();
    const row = store.byId[tournamentId];
    return row ? fromRow(row) : null;
  } catch (err) {
    logger.debug(`Falha ao consultar cache de campeonatos por id: ${err.message}`);
    return null;
  }
}

// Grava/atualiza a entrada — chamado depois de toda descoberta bem-sucedida via UI. Upsert por
// tournament_id garante que buscar o mesmo campeonato por termos diferentes ("premier league",
// "epl") não crie duplicatas.
export async function saveTournament(tournament, searchTerm) {
  const row = toRow(tournament, searchTerm);
  try {
    const store = await loadStore();
    store.byId[row.tournament_id] = row;
    if (row.search_term) store.bySearchTerm[row.search_term] = row.tournament_id;
    await saveStore(store);
    logger.debug(`Campeonato cacheado: ${tournament.name} (tournament_id=${tournament.id}).`);
  } catch (err) {
    logger.warn(`Falha ao gravar campeonato no cache permanente: ${err.message}`);
  }
}

export async function touchVerified(tournamentId) {
  const store = await loadStore();
  const row = store.byId[tournamentId];
  if (!row) return;
  row.last_verified = new Date().toISOString();
  await saveStore(store);
}

// Chamado quando um tournament_id/season_id cacheado se mostra inválido (ex.: a temporada mudou
// e o id antigo não existe mais) — força a próxima chamada a redescobrir via UI.
export async function invalidate(tournamentId) {
  try {
    const store = await loadStore();
    delete store.byId[tournamentId];
    for (const [term, id] of Object.entries(store.bySearchTerm)) {
      if (id === tournamentId) delete store.bySearchTerm[term];
    }
    await saveStore(store);
    logger.info(`[DISCOVERY] Cache do campeonato ${tournamentId} invalidado — será redescoberto na próxima busca.`);
  } catch (err) {
    logger.debug(`Falha ao invalidar cache do campeonato ${tournamentId}: ${err.message}`);
  }
}
