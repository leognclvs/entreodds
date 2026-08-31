// Recoleta partidas já gravadas no banco mas SEM estatísticas de time (home_shots=0 e
// away_shots=0 — na prática, "statistics" nunca foi capturado naquela sincronização original,
// quase sempre por causa da instabilidade de navegador que já corrigimos em browserEngine.js).
// Confirmado com o usuário que a Sofascore TEM os dados pra esses jogos (não é limitação da
// fonte) — então vale a pena recoletar em vez de aceitar como "não disponível".
//
// Reconstrói a URL a partir de home_team_name/away_team_name/sofascore_id (mesmo padrão de
// fallback de discovery/normalizers.js#buildMatchUrl quando não há customId salvo) — funciona
// porque a Sofascore aceita o eventId numérico como último segmento da URL.
//
// Uso:
//   npm run repair-stats
//   npm run repair-stats -- --competition "Brasileirão Série D"
import 'dotenv/config';
import { query } from './sync/db.js';
import { slugify } from './discovery/utils.js';
import { processMatch } from './collector/collector.js';
import { syncMatchToDb } from './sync/matchSync.js';
import { newEngine, relaunchEngine, closeEngine, BROWSER_DEAD_PATTERN } from './browserEngine.js';
import logger from './core/logger.js';

function parseArgs(argv) {
  const opts = { competition: null, limit: null };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--competition') opts.competition = argv[++i];
    else if (argv[i] === '--limit') opts.limit = Number.parseInt(argv[++i], 10);
  }
  return opts;
}

function buildFallbackUrl(homeTeamName, awayTeamName, sofascoreId) {
  const slug = `${slugify(homeTeamName)}-${slugify(awayTeamName)}`;
  return `https://www.sofascore.com/football/match/${slug}/${sofascoreId}#id:${sofascoreId}`;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));

  let sql = `
    SELECT id, sofascore_id, competition_name, home_team_name, away_team_name, matchday
    FROM matches
    WHERE status = 'finished' AND home_shots = 0 AND away_shots = 0 AND sofascore_id IS NOT NULL
  `;
  const params = [];
  if (opts.competition) {
    params.push(opts.competition);
    sql += ` AND competition_name = $${params.length}`;
  }
  sql += ' ORDER BY date';
  if (opts.limit) sql += ` LIMIT ${Number(opts.limit)}`;

  const { rows } = await query(sql, params);
  logger.info(`[REPAIR] ${rows.length} partida(s) com estatísticas faltando pra recoletar.`);
  if (rows.length === 0) return;

  const holder = await newEngine();
  const result = { fixed: 0, stillMissing: 0, failed: 0 };

  try {
    for (let i = 0; i < rows.length; i += 1) {
      const row = rows[i];
      const url = buildFallbackUrl(row.home_team_name, row.away_team_name, row.sofascore_id);
      logger.info(`[REPAIR] (${i + 1}/${rows.length}) ${row.home_team_name} x ${row.away_team_name} — ${url}`);

      try {
        let release;
        const { resilience } = holder;
        if (resilience) release = await resilience.acquireSlot();
        let collected;
        try {
          if (resilience) await resilience.beforeMatch();
          collected = await processMatch(holder.browser, url, { resilience });
        } finally {
          if (release) release();
        }
        if (resilience) await resilience.afterMatch();
        if (!collected.matchId) throw new Error('Nenhum dado relevante capturado.');

        const syncResult = await syncMatchToDb(collected, {
          competitionName: row.competition_name,
          matchId: row.id,
          matchday: row.matchday,
        });
        if (syncResult.statsImported > 0) {
          logger.success(`[REPAIR] OK: ${syncResult.statsImported} estatística(s) agora.`);
          result.fixed += 1;
        } else {
          logger.warn('[REPAIR] Recoletado, mas "statistics" ainda não veio (pode ser instabilidade pontual — tenta de novo depois).');
          result.stillMissing += 1;
        }
      } catch (err) {
        logger.error(`[REPAIR] Falha em ${row.home_team_name} x ${row.away_team_name}: ${err.message}`);
        result.failed += 1;
        if (BROWSER_DEAD_PATTERN.test(err.message)) {
          await relaunchEngine(holder, '[REPAIR] ');
        }
      }
    }
  } finally {
    await closeEngine(holder);
  }

  logger.success(
    `[REPAIR] Concluído: ${result.fixed} corrigida(s), ${result.stillMissing} ainda sem stats, ${result.failed} falharam.`,
  );
}

main().catch((err) => {
  logger.error(`[REPAIR] Erro fatal: ${err.message}`);
  process.exit(1);
});
