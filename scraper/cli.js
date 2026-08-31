// CLI mínima para testar a coleta sem subir o servidor/admin web — útil para depuração local.
//
// Uso:
//   npm run collect -- "https://www.sofascore.com/football/match/..." --competition "Premier League" --season <season_id>
import 'dotenv/config';
import { launchBrowser } from './collector/browser.js';
import { processMatch } from './collector/collector.js';
import { ResilienceEngine } from './resilience/index.js';
import { syncMatchToDb } from './sync/matchSync.js';
import logger from './core/logger.js';

function parseArgs(argv) {
  const opts = { url: null, competitionName: null, seasonId: null, matchday: null };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--competition') opts.competitionName = argv[++i];
    else if (arg === '--season') opts.seasonId = argv[++i];
    else if (arg === '--matchday') opts.matchday = Number.parseInt(argv[++i], 10);
    else if (arg.startsWith('http')) opts.url = arg;
  }
  return opts;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.url || !opts.competitionName) {
    console.error('Uso: npm run collect -- "<url da partida>" --competition "<nome exato>" [--season <id>] [--matchday <n>]');
    process.exit(1);
  }

  const resilience = process.env.RESILIENCE_ENABLED !== 'false' ? new ResilienceEngine() : null;
  const browser = await launchBrowser();

  try {
    if (resilience) await resilience.beforeMatch();
    const collected = await processMatch(browser, opts.url, { resilience });
    if (resilience) await resilience.afterMatch();

    if (!collected.matchId) {
      logger.error('Nenhum dado relevante foi capturado para esta partida.');
      process.exitCode = 1;
      return;
    }

    const result = await syncMatchToDb(collected, opts);
    logger.success(
      `Sincronizado: matchId=${result.match.id} — ` +
        `${result.playerStatsImported} jogador(es), ${result.statsImported} estatística(s), ${result.eventsImported} evento(s).`,
    );
    if (result.warnings.length > 0) {
      result.warnings.forEach((w) => logger.warn(w));
    }
  } finally {
    if (resilience) await resilience.session.close();
    await browser.close();
  }
}

main().catch((err) => {
  logger.error(`Erro fatal: ${err.message}`);
  process.exit(1);
});
