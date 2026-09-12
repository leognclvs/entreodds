import logger from './logger.js';
import { DiscoverySession } from './browserSession.js';
import { parseDiscoverArgs } from './validator.js';
import { findTournament } from './tournamentService.js';
import { findSeason } from './seasonService.js';
import { discoverRounds } from './roundsService.js';
import { discoverByRounds, discoverAllViaPagination } from './matchesService.js';
import { loadQueue, saveQueue } from './queueStore.js';
import { buildQueue, summarize } from './queueBuilder.js';
import { RoundsDiscoveryError } from './errors.js';
import { saveTournament, invalidate as invalidateTournamentCache } from './tournamentCache.js';

function dedupeByEventId(matches) {
  const byId = new Map();
  for (const match of matches) byId.set(String(match.eventId), match);
  return [...byId.values()];
}

// Resolve campeonato + temporada, com uma tentativa de recuperação automática: se o campeonato
// veio do cache permanente (tournamentCache.js) e a temporada não é encontrada com o
// tournament_id cacheado (sinal de que o id ficou inválido — ver README.md, "Atualização
// automática"), invalida o cache e refaz a busca via UI uma vez antes de desistir.
async function resolveTournamentAndSeason(session, tournamentQuery, seasonLabel) {
  const tournament = await findTournament(session, tournamentQuery);
  try {
    const season = await findSeason(session, tournament, seasonLabel);
    return { tournament, season };
  } catch (err) {
    if (!tournament.raw?.cached) throw err;
    logger.warn(
      `[DISCOVERY] Temporada não encontrada para o campeonato em cache (id=${tournament.id}) — ` +
        'pode estar desatualizado. Invalidando e buscando de novo via UI.',
    );
    await invalidateTournamentCache(tournament.id);
    const freshTournament = await findTournament(session, tournamentQuery);
    const season = await findSeason(session, freshTournament, seasonLabel);
    return { tournament: freshTournament, season };
  }
}

/**
 * Orquestra o fluxo completo de descoberta: campeonato → temporada → rodadas → partidas → fila.
 * Cada etapa é logada, cada falha parcial (uma rodada específica) é isolada e reportada sem
 * interromper as demais (ver README.md, "Tratamento de erros" e "Fluxo de funcionamento").
 */
export class DiscoveryEngine {
  /**
   * Executa a descoberta completa de uma competição+temporada.
   *
   * @param {string|{tournament: string, season: string}} tournamentOrOptions
   * @param {string} [maybeSeason]
   * @param {{session?: DiscoverySession}} [options] - `session`, quando informado, reaproveita
   *   uma sessão/aba já aberta em vez de lançar um novo navegador (ver README.md, "Reuso de
   *   sessão em lote" — usado por server/discoveryService.js#runDiscoveryBatch para descobrir
   *   vários campeonatos sem abrir um Chromium por par). Sem esse parâmetro, o comportamento é
   *   idêntico ao original: abre e fecha sua própria sessão.
   * @returns {Promise<{tournament: object, season: object, matches: object[], queue: object[], report: object}>}
   */
  async discoverTournament(tournamentOrOptions, maybeSeason, options = {}) {
    const { tournament: tournamentQuery, season: seasonLabel } = parseDiscoverArgs(
      tournamentOrOptions,
      maybeSeason,
    );

    logger.info(`[DISCOVERY] Discovery iniciado: "${tournamentQuery}" / "${seasonLabel}"`);
    const ownsSession = !options.session;
    const session = options.session ?? (await new DiscoverySession().open());

    try {
      const { tournament, season } = await resolveTournamentAndSeason(session, tournamentQuery, seasonLabel);

      // Atualiza o cache permanente com a temporada recém-resolvida (ver tournamentCache.js —
      // a entrada gravada em tournamentService.js#findTournament ainda não conhecia o season_id
      // nesse momento, porque a temporada só é resolvida aqui).
      await saveTournament({ ...tournament, seasonId: season.id }, tournamentQuery);

      const matchContext = {
        tournamentName: tournament.name,
        country: tournament.country,
        seasonLabel: season.name ?? season.year,
      };

      let rounds = [];
      try {
        rounds = await discoverRounds(session, tournament, season);
      } catch (err) {
        if (!(err instanceof RoundsDiscoveryError)) throw err;
        rounds = [];
      }

      let matches;
      let roundErrors;
      let usedPaginationFallback = rounds.length === 0;
      if (!usedPaginationFallback) {
        ({ matches, roundErrors } = await discoverByRounds(session, tournament, season, rounds, matchContext));

        // A lista de rodadas existe e tem nomes corretos (ex.: "Oitavas de Final"), mas o
        // endpoint `events/round/{n}` responde 404 pra TODA rodada em alguns campeonatos —
        // visto em produção com competições em formato de copa/mata-mata (ex.: Copa do Brasil,
        // id=373): a API expõe as fases via `/rounds`, mas só a paginação nativa de eventos
        // (`events/{last,next}/{page}`, já usada abaixo como fallback) realmente lista as
        // partidas desse formato. Sem essa checagem, um campeonato inteiro terminava com 0
        // partidas encontradas mesmo quando a paginação funcionaria normalmente.
        if (matches.length === 0 && roundErrors.length === rounds.length) {
          logger.warn(
            `Nenhuma partida encontrada via rodadas (${roundErrors.length} rodada(s) falharam) — ` +
              'provável campeonato em formato de copa sem suporte a events/round/{n}. ' +
              'Tentando descobrir partidas por paginação de eventos.',
          );
          usedPaginationFallback = true;
          ({ matches, roundErrors } = await discoverAllViaPagination(session, tournament, season, matchContext));
        }
      } else {
        logger.warn('Nenhuma rodada encontrada — descobrindo partidas por paginação de eventos.');
        ({ matches, roundErrors } = await discoverAllViaPagination(session, tournament, season, matchContext));
      }

      const uniqueMatches = dedupeByEventId(matches);
      logger.info(`Encontradas ${uniqueMatches.length} partida(s).`);

      const existingItems = await loadQueue(tournament, season);
      const { items, added, updated, unchanged } = buildQueue(uniqueMatches, existingItems);
      const filePath = await saveQueue(tournament, season, items);
      logger.success(
        `Fila salva em ${filePath} (novas: ${added}, atualizadas: ${updated}, inalteradas: ${unchanged}).`,
      );

      const unitsAttempted = usedPaginationFallback ? roundErrors.length + (uniqueMatches.length > 0 ? 1 : 0) : rounds.length;
      const report = {
        tournament: tournament.name,
        season: season.name ?? season.year,
        usedPaginationFallback,
        roundsFound: rounds.length,
        unitsAttempted,
        unitsFailed: roundErrors.length,
        errors: roundErrors,
        matchesFound: uniqueMatches.length,
        queueSummary: summarize(items),
        queueChanges: { added, updated, unchanged },
      };

      logger.success(
        `[DISCOVERY] Discovery concluído: ${uniqueMatches.length} partida(s) encontrada(s), ` +
          `${unitsAttempted - roundErrors.length} processada(s), ${roundErrors.length} falharam.`,
      );

      return { tournament, season, matches: uniqueMatches, queue: items, report };
    } finally {
      if (ownsSession) await session.close();
    }
  }
}

export default new DiscoveryEngine();
