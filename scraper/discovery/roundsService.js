import config from './config.js';
import logger from './logger.js';
import cache from './cache.js';
import { endpoints } from './endpoints.js';
import { normalizeRound } from './normalizers.js';
import { withRetries } from './utils.js';
import { RoundsDiscoveryError } from './errors.js';

/**
 * Descobre as rodadas de uma temporada. Nem todo campeonato tem o conceito de "rodada" (ex.:
 * fases mata-mata de copas costumam não ter) — quando o endpoint não retorna rodadas, a lista
 * volta vazia; quem chama (`discoveryEngine`) decide então usar a estratégia de paginação de
 * `matchesService.discoverAllViaPagination` como alternativa.
 */
export async function discoverRounds(session, tournament, season) {
  const cacheKey = `tournament:${tournament.id}:season:${season.id}:rounds`;
  const cached = await cache.get('rounds', cacheKey);
  if (cached) return cached;

  try {
    const json = await withRetries(
      () =>
        session.fetchApiJson(
          endpoints.rounds(tournament.id, season.id),
          `rodadas de ${tournament.name} ${season.name ?? season.year}`,
        ),
      {
        maxRetries: config.maxRetries,
        delayMs: config.discoveryDelay,
        onRetry: (err, attempt) => logger.warn(`Nova tentativa (${attempt}) ao buscar rodadas: ${err.message}`),
      },
    );

    const rawRounds = json?.rounds ?? [];
    const rounds = rawRounds.map(normalizeRound).filter((r) => r.round != null);

    logger.info(`Encontradas ${rounds.length} rodada(s).`);
    await cache.set('rounds', cacheKey, rounds);
    return rounds;
  } catch (err) {
    logger.warn(
      `Não foi possível obter a lista de rodadas (${err.message}). ` +
        'O Discovery Engine tentará descobrir as partidas por paginação de eventos.',
    );
    throw new RoundsDiscoveryError(err.message, { tournamentId: tournament.id, seasonId: season.id, cause: err });
  }
}
