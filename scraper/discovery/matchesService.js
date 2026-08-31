import config from './config.js';
import logger from './logger.js';
import cache from './cache.js';
import { endpoints } from './endpoints.js';
import { normalizeMatch } from './normalizers.js';
import { withRetries, sleep } from './utils.js';
import { MatchesDiscoveryError } from './errors.js';

// Limite de segurança contra loop infinito caso a API pare de reportar `hasNextPage: false`
// por algum motivo inesperado (ex.: mudança de contrato). Nenhuma competição real do Sofascore
// chega perto de 200 páginas de eventos em uma única temporada.
const MAX_PAGINATION_PAGES = 200;

async function fetchEventsForRound(session, tournament, season, round, matchContext) {
  const cacheKey = `tournament:${tournament.id}:season:${season.id}:round:${round}`;

  if (!config.enableIncrementalDiscovery) {
    const cached = await cache.get('matches', cacheKey);
    if (cached) return cached;
  }

  const json = await withRetries(
    () =>
      session.fetchApiJson(
        endpoints.eventsByRound(tournament.id, season.id, round),
        `partidas da rodada ${round}`,
      ),
    {
      maxRetries: config.maxRetries,
      delayMs: config.discoveryDelay,
      onRetry: (err, attempt) =>
        logger.warn(`Nova tentativa (${attempt}) ao buscar rodada ${round}: ${err.message}`),
    },
  );

  const rawEvents = json?.events ?? [];
  const matches = rawEvents.map((event) => normalizeMatch(event, matchContext));
  await cache.set('matches', cacheKey, matches);
  return matches;
}

/**
 * Descobre as partidas de todas as rodadas informadas. Falhas em uma rodada específica são
 * registradas e não interrompem as demais — o chamador recebe tanto as partidas encontradas
 * quanto a lista de rodadas que falharam, para compor o relatório final (ver README.md,
 * "Tratamento de erros").
 */
export async function discoverByRounds(session, tournament, season, rounds, matchContext) {
  const matches = [];
  const roundErrors = [];

  for (const { round } of rounds) {
    try {
      // eslint-disable-next-line no-await-in-loop
      const roundMatches = await fetchEventsForRound(session, tournament, season, round, matchContext);
      matches.push(...roundMatches);
      logger.debug(`Rodada ${round}: ${roundMatches.length} partida(s).`);
    } catch (err) {
      const message = `Falha ao descobrir a rodada ${round}: ${err.message}`;
      logger.error(message);
      roundErrors.push({ round, error: message });
    }
    // eslint-disable-next-line no-await-in-loop
    await sleep(config.discoveryDelay);
  }

  return { matches, roundErrors };
}

/**
 * Descoberta alternativa para competições sem o conceito de "rodada" (tipicamente fases
 * eliminatórias de copas): percorre a paginação nativa de eventos passados/futuros da
 * temporada até as duas direções se esgotarem.
 */
export async function discoverAllViaPagination(session, tournament, season, matchContext) {
  const matches = [];
  const pageErrors = [];

  for (const direction of ['last', 'next']) {
    let page = 0;
    let hasNextPage = true;

    while (hasNextPage && page < MAX_PAGINATION_PAGES) {
      const cacheKey = `tournament:${tournament.id}:season:${season.id}:${direction}:${page}`;
      let json;
      try {
        if (!config.enableIncrementalDiscovery) {
          const cached = await cache.get('matches', cacheKey);
          if (cached) {
            ({ json } = cached);
          }
        }
        if (!json) {
          // eslint-disable-next-line no-await-in-loop
          json = await withRetries(
            () => session.fetchApiJson(endpoints.eventsPage(tournament.id, season.id, direction, page), `página ${direction}/${page}`),
            { maxRetries: config.maxRetries, delayMs: config.discoveryDelay },
          );
          // eslint-disable-next-line no-await-in-loop
          await cache.set('matches', cacheKey, { json });
        }
      } catch (err) {
        const message = `Falha ao descobrir página ${direction}/${page}: ${err.message}`;
        logger.error(message);
        pageErrors.push({ page: `${direction}/${page}`, error: message });
        break;
      }

      const rawEvents = json?.events ?? [];
      matches.push(...rawEvents.map((event) => normalizeMatch(event, matchContext)));
      hasNextPage = json?.hasNextPage === true && rawEvents.length > 0;
      page += 1;
      // eslint-disable-next-line no-await-in-loop
      await sleep(config.discoveryDelay);
    }
  }

  if (matches.length === 0 && pageErrors.length > 0) {
    throw new MatchesDiscoveryError(
      'Não foi possível descobrir partidas nem por rodada nem por paginação.',
      { tournamentId: tournament.id, seasonId: season.id, pageErrors },
    );
  }

  return { matches, roundErrors: pageErrors.map((e) => ({ round: e.page, error: e.error })) };
}
