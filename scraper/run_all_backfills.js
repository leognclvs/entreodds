// Roda o backfill de TODAS as competições listadas em competitions-manifest.json (gerado por
// resolve-names.js), uma competição atrás da outra, mas coletando VÁRIAS PARTIDAS EM PARALELO
// dentro de cada competição (até RESILIENCE_MAX_PARALLEL_MATCHES simultâneas, todas como abas do
// MESMO navegador — nunca um Chromium por partida). Sem intervenção manual — encadeia tudo numa
// única execução longa, registrando progresso em run_all_backfills.log.
//
// Auto-recuperação: se o Chromium crashar ou fechar de vez (erros "Target crashed"/"Target ...
// has been closed"), o navegador é relançado automaticamente em vez de ficar tentando pra sempre
// contra um processo morto (o que já aconteceu uma vez em produção local — ver histórico).
//
// Uso:
//   npm run backfill:all
//   npm run backfill:all -- --status all      (inclui jogos futuros/agendados, não só finished)
//
// Resumível: se for interrompido, rode de novo — cada competição já concluída (todas as partidas
// elegíveis já no banco) é detectada e pulada rapidamente pelo próprio script.
import 'dotenv/config';
import { readFile } from 'node:fs/promises';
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
  const opts = { status: 'finished' };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--status') opts.status = argv[++i];
  }
  return opts;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const raw = await readFile('competitions-manifest.json', 'utf-8');
  const manifest = JSON.parse(raw).filter((c) => c.ok);

  logger.info(`[ALL] ${manifest.length} competição(ões) no manifesto.`);

  const holder = await newEngine();
  const concurrency = holder.resilience ? holder.resilience.config.MAX_PARALLEL_MATCHES : 1;
  logger.info(`[ALL] Concorrência: até ${concurrency} partida(s) simultânea(s).`);

  const totals = { competitions: 0, completed: 0, failed: 0, skippedCompetitions: 0 };

  try {
    for (let c = 0; c < manifest.length; c += 1) {
      const entry = manifest[c];
      logger.info(`\n[ALL] === (${c + 1}/${manifest.length}) ${entry.resolvedName} (${entry.country}) / ${entry.season} ===`);

      let tournament;
      let season;
      let queue;
      try {
        const discovered = await discovery.discoverTournament(entry.resolvedName, entry.season);
        tournament = discovered.tournament;
        season = discovered.season;
        queue = discovered.queue;
      } catch (err) {
        logger.error(`[ALL] Falha na descoberta de "${entry.resolvedName}": ${err.message} — pulando competição.`);
        totals.skippedCompetitions += 1;
        continue;
      }

      let pending = queue.filter((item) => item.state === QUEUE_STATES.PENDING || item.state === QUEUE_STATES.FAILED);
      if (opts.status !== 'all') {
        pending = pending.filter((item) => item.status?.type === 'finished');
      }

      const alreadyImported = await findMatchesBySofascoreIds(pending.map((item) => item.eventId));
      pending = pending.filter((item) => !alreadyImported.has(item.eventId));

      logger.info(`[ALL] ${pending.length} partida(s) pendente(s) (de ${queue.length} na fila).`);
      totals.competitions += 1;
      if (pending.length === 0) continue;

      const itemsByEventId = new Map(queue.map((item) => [String(item.eventId), item]));
      const scheduleSave = createSerialWriter();
      const persist = () =>
        scheduleSave(() => saveQueue(tournament, season, [...itemsByEventId.values()]).catch((err) => {
          logger.error(`[ALL] Falha ao salvar a fila em disco: ${err.message}`);
        }));

      let done = 0;
      // eslint-disable-next-line no-loop-func
      await runPool(pending, concurrency, async (item) => {
        logger.info(`[ALL] (${entry.resolvedName} ${++done}/${pending.length}) ${item.homeTeam} x ${item.awayTeam}`);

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
            `[ALL] OK: matchId=${syncResult.match.id} — ${syncResult.playerStatsImported} jogador(es), ` +
              `${syncResult.statsImported} estatística(s), ${syncResult.eventsImported} evento(s).`,
          );
          itemsByEventId.set(String(item.eventId), transitionItem(itemsByEventId.get(String(item.eventId)), QUEUE_STATES.COMPLETED));
          totals.completed += 1;
        } catch (err) {
          logger.error(`[ALL] Falha em ${item.url}: ${err.message}`);
          itemsByEventId.set(
            String(item.eventId),
            transitionItem(itemsByEventId.get(String(item.eventId)), QUEUE_STATES.FAILED, { error: err.message }),
          );
          totals.failed += 1;
          if (BROWSER_DEAD_PATTERN.test(err.message)) {
            await relaunchEngine(holder, '[ALL] ');
          }
        }

        persist();
      });

      await persist();
      logger.success(`[ALL] Competição concluída: ${entry.resolvedName}.`);
    }
  } finally {
    await closeEngine(holder);
  }

  logger.success(
    `[ALL] TUDO CONCLUÍDO: ${totals.competitions} competição(ões) processada(s), ` +
      `${totals.skippedCompetitions} pulada(s) (falha na descoberta), ` +
      `${totals.completed} partida(s) sincronizada(s), ${totals.failed} falharam.`,
  );
}

main().catch((err) => {
  logger.error(`[ALL] Erro fatal: ${err.message}`);
  process.exit(1);
});
