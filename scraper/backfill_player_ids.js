// Corrige retroativamente match_events.player_id e player_match_stats.player_id — ambos ficaram
// NULL em tudo que foi coletado antes de sync/playerLinking.js existir (mesmo motivo/mesmo padrão
// do bug já corrigido em matches.home_team_id/away_team_id). Reaproveita a MESMA função de
// matching usada nas coletas novas (sync/playerLinking.js), então o critério nunca diverge entre
// "dado novo" e "dado corrigido retroativamente".
import 'dotenv/config';
import { query } from './sync/db.js';
import { resolvePlayerId } from './sync/playerLinking.js';
import logger from './core/logger.js';

async function backfillTable(table, matchTeamColumnExpr) {
  const { rows: pending } = await query(
    `SELECT e.id, e.player_name, e.team, ${matchTeamColumnExpr} AS team_id
     FROM ${table} e
     JOIN matches m ON m.id = e.match_id
     WHERE e.player_id IS NULL AND e.player_name IS NOT NULL AND e.player_name != ''`,
  );
  logger.info(`[BACKFILL-PLAYERS] ${table}: ${pending.length} linha(s) pendente(s).`);
  if (pending.length === 0) return { updated: 0, unmatched: 0 };

  const { rows: allPlayers } = await query('SELECT id, name, team_id FROM players');

  let updated = 0;
  let unmatched = 0;
  for (const row of pending) {
    const playerId = resolvePlayerId(allPlayers, row.player_name, row.team_id);
    if (playerId) {
      // eslint-disable-next-line no-await-in-loop
      await query(`UPDATE ${table} SET player_id = $1 WHERE id = $2`, [playerId, row.id]);
      updated += 1;
    } else {
      unmatched += 1;
    }
  }
  logger.success(`[BACKFILL-PLAYERS] ${table}: ${updated} linkada(s), ${unmatched} sem correspondência (jogador nunca cadastrado nesse time).`);
  return { updated, unmatched };
}

async function main() {
  // match_events.team já é 'home'/'away' — resolve pro id do time certo via o próprio match.
  await backfillTable('match_events', "(CASE WHEN e.team = 'home' THEN m.home_team_id ELSE m.away_team_id END)");
  await backfillTable('player_match_stats', "(CASE WHEN e.team = 'home' THEN m.home_team_id ELSE m.away_team_id END)");
  logger.success('[BACKFILL-PLAYERS] Concluído.');
  process.exit(0);
}

main().catch((err) => {
  logger.error(`[BACKFILL-PLAYERS] Erro fatal: ${err.message}`);
  process.exit(1);
});
