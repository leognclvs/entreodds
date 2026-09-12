// Coleta em lote: descobre TODAS as partidas de uma competição+temporada via Discovery Engine
// (discovery/) e sincroniza cada uma que ainda não está no banco local. Roda várias partidas EM
// PARALELO (várias abas no MESMO navegador/contexto — nunca um Chromium por partida), até
// RESILIENCE_MAX_PARALLEL_MATCHES simultâneas (ver .env; controla concorrência de verdade,
// separado de RESILIENCE_MAX_MATCHES_PER_MINUTE/HOUR, que só controla o RITMO de novas partidas
// iniciando, ver resilience/index.js).
//
// Uso:
//   npm run backfill -- --competition "Premier League" --season "2025/2026"
//   npm run backfill -- --competition "Brasileirão Série A" --season "2026" --status all --limit 50
//
// Retomável: a fila de descoberta fica salva em disco (discovery/queue/*.json, ver
// discovery/queueStore.js) — interromper (Ctrl+C) e rodar de novo continua de onde parou, sem
// duplicar trabalho. Partidas já gravadas no Postgres local (por sofascore_id) são puladas
// automaticamente, então também é seguro rodar o mesmo comando de novo mais tarde só para pegar
// jogos novos.
import 'dotenv/config';
import discovery from './discovery/index.js';
import { saveQueue } from './discovery/queueStore.js';
import { transitionItem, QUEUE_STATES } from './discovery/queueBuilder.js';
import { processMatch } from './collector/collector.js';
import { syncMatchToDb } from './sync/matchSync.js';
import { findMatchesBySofascoreIds } from './sync/matchWrites.js';
import { runPool, createSerialWriter } from './concurrentPool.js';
import { newEngine, relaunchEngine, closeEngine, BROWSER_DEAD_PATTERN } from './browserEngine.js';
import logger from './core/logger.js';

function parseArgs(argv) {
  const opts = { competition: null, season: null, status: 'finished', limit: null };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--competition') opts.competition = argv[++i];
    else if (arg === '--season') opts.season = argv[++i];
    else if (arg === '--status') opts.status = argv[++i]; // 'finished' (padrão) ou 'all'
    else if (arg === '--limit') opts.limit = Number.parseInt(argv[++i], 10);
  }
  return opts;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.competition || !opts.season) {
    console.error(
      'Uso: npm run backfill -- --competition "<nome exato>" --season "<temporada>" [--status finished|all] [--limit N]',
    );
    process.exit(1);
  }

  logger.info(`[BACKFILL] Descobrindo partidas: "${opts.competition}" / "${opts.season}"...`);
  const { tournament, season, queue } = await discovery.discoverTournament(opts.competition, opts.season);

  let pending = queue.filter((item) => item.state === QUEUE_STATES.PENDING || item.state === QUEUE_STATES.FAILED);
  if (opts.status !== 'all') {
    pending = pending.filter((item) => item.status?.type === 'finished');
  }

  const alreadyImported = await findMatchesBySofascoreIds(pending.map((item) => item.eventId));
  pending = pending.filter((item) => !alreadyImported.has(item.eventId));

  if (opts.limit) pending = pending.slice(0, opts.limit);

  logger.info(`[BACKFILL] ${pending.length} partida(s) pendente(s) para coletar (de ${queue.length} na fila).`);
  if (pending.length === 0) {
    logger.success('[BACKFILL] Nada a fazer — todas as partidas elegíveis já estão no banco.');
    return;
  }

  const holder = await newEngine();
  const concurrency = holder.resilience ? holder.resilience.config.MAX_PARALLEL_MATCHES : 1;

  const itemsByEventId = new Map(queue.map((item) => [String(item.eventId), item]));
  const scheduleSave = createSerialWriter();
  const persist = () =>
    scheduleSave(() => saveQueue(tournament, season, [...itemsByEventId.values()]).catch((err) => {
      logger.error(`[BACKFILL] Falha ao salvar a fila em disco: ${err.message}`);
    }));

  const result = { completed: 0, failed: 0 };
  let done = 0;

  try {
    await runPool(pending, concurrency, async (item) => {
      logger.info(`[BACKFILL] (${++done}/${pending.length}) ${item.homeTeam} x ${item.awayTeam} — ${item.url}`);

      try {
        let release;
        let collected;
        const { resilience } = holder;
        if (resilience) release = await resilience.acquireSlot();
        try {
          if (resilience) await resilience.beforeMatch();
          collected = await processMatch(holder.browser, item.url, { resilience });
        } finally {
          if (release) release();
        }
        if (resilience) await resilience.afterMatch();

        if (!collected.matchId) throw new Error('Nenhum dado relevante capturado.');

        const syncResult = await syncMatchToDb(collected, {
          competitionName: tournament.name,
          matchday: item.round,
        });
        logger.success(
          `[BACKFILL] OK: matchId=${syncResult.match.id} — ${syncResult.playerStatsImported} jogador(es), ` +
            `${syncResult.statsImported} estatística(s), ${syncResult.eventsImported} evento(s).`,
        );
        itemsByEventId.set(String(item.eventId), transitionItem(itemsByEventId.get(String(item.eventId)), QUEUE_STATES.COMPLETED));
        result.completed += 1;
      } catch (err) {
        logger.error(`[BACKFILL] Falha em ${item.url}: ${err.message}`);
        itemsByEventId.set(
          String(item.eventId),
          transitionItem(itemsByEventId.get(String(item.eventId)), QUEUE_STATES.FAILED, { error: err.message }),
        );
        result.failed += 1;
        if (BROWSER_DEAD_PATTERN.test(err.message)) {
          await relaunchEngine(holder, '[BACKFILL] ');
        }
      }

      persist();
    });
  } finally {
    await persist(); // garante que o último estado fica em disco antes de sair
    await closeEngine(holder);
  }

  logger.success(`[BACKFILL] Concluído: ${result.completed} sincronizada(s), ${result.failed} falharam.`);
}

main().catch((err) => {
  logger.error(`[BACKFILL] Erro fatal: ${err.message}`);
  process.exit(1);
});
