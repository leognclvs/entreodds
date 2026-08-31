import logger from './logger.js';
import cache from './cache.js';
import { endpoints } from './endpoints.js';
import { normalizeSeason } from './normalizers.js';
import { findMatchingSeason } from './validator.js';

/** Lista todas as temporadas conhecidas de um campeonato (com cache por TTL padrão). */
export async function listSeasons(session, tournament) {
  const cacheKey = `tournament:${tournament.id}:seasons`;
  const cached = await cache.get('seasons', cacheKey);
  if (cached) return cached;

  const json = await session.fetchApiJson(
    endpoints.seasons(tournament.id),
    `temporadas de ${tournament.name}`,
  );

  const rawSeasons = json?.seasons ?? [];
  if (rawSeasons.length === 0) {
    await cache.saveUnknown(`seasons-${tournament.id}`, json);
  }

  const seasons = rawSeasons.map(normalizeSeason);
  await cache.set('seasons', cacheKey, seasons);
  return seasons;
}

/**
 * Localiza a temporada de um campeonato que corresponde ao rótulo informado pelo usuário
 * (ex.: "2025/2026", "2025"). Lança `SeasonNotFoundError` (via `findMatchingSeason`) se nenhuma
 * temporada disponível corresponder.
 */
export async function findSeason(session, tournament, seasonLabel) {
  logger.info(`Localizando temporada "${seasonLabel}" de ${tournament.name}...`);
  const seasons = await listSeasons(session, tournament);
  const season = findMatchingSeason(seasonLabel, seasons);
  logger.success(`Temporada localizada: ${season.name ?? season.year} (id=${season.id})`);
  return season;
}
