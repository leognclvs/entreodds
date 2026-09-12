// Resolve, pra cada competição da lista, o NOME EXATO que a Sofascore usa internamente + a
// temporada mais recente disponível — reaproveitando uma única sessão de navegador pra tudo
// (nunca abre um Chromium por competição). Não coleta nenhuma partida, só descobre e imprime um
// manifesto JSON (competitions-manifest.json) que o run_all_backfills.js consome depois.
import 'dotenv/config';
import { DiscoverySession } from './discovery/browserSession.js';
import { findTournament } from './discovery/tournamentService.js';
import { listSeasons } from './discovery/seasonService.js';
import { writeFile } from 'node:fs/promises';
import logger from './core/logger.js';

// Termos de busca — o motor já lida com sufixo de patrocinador (ex.: "Brasileirão Betano" ->
// "Brasileirão") e desambigua por país quando o nome sozinho é genérico demais.
const QUERIES = [
  'Brasileirão Série A',
  'Brasileirão Série B',
  'Brasileirão Série C',
  'Brasileirão Série D',
  'Copa do Brasil',
  'Campeonato Paranaense',
  'Campeonato Paulista',
  'Copa Libertadores',
  'Copa Sudamericana',
  'Premier League',
  'Championship',
  'League One',
  'League Two',
  'EFL Cup',
  'FA Cup',
  'Bundesliga',
  '2. Bundesliga',
  '3. Liga',
  'DFB Pokal',
  'Primeira Liga Portugal',
  'Segunda Liga Portugal',
  'Taça de Portugal',
  'Serie A Italy',
  'Serie B Italy',
  'Coppa Italia',
  'LaLiga',
  'LaLiga2',
  'Copa del Rey',
  'Ligue 1',
  'Ligue 2',
  'Coupe de France',
  'Champions League',
  'Europa League',
  'Europa Conference League',
];

async function main() {
  const session = await new DiscoverySession().open();
  const results = [];

  try {
    for (const query of QUERIES) {
      logger.info(`[RESOLVE] "${query}"...`);
      try {
        const tournament = await findTournament(session, query);
        const seasons = await listSeasons(session, tournament);
        if (seasons.length === 0) throw new Error('Nenhuma temporada encontrada.');
        const latest = seasons[0];
        results.push({
          query,
          ok: true,
          tournamentId: tournament.id,
          resolvedName: tournament.name,
          country: tournament.country,
          season: latest.name ?? String(latest.year),
          seasonId: latest.id,
        });
        logger.success(`[RESOLVE] "${query}" -> ${tournament.name} (${tournament.country}) / ${latest.name ?? latest.year}`);
      } catch (err) {
        results.push({ query, ok: false, error: err.message, candidates: err.details?.candidates ?? null });
        logger.error(`[RESOLVE] "${query}" FALHOU: ${err.message}`);
      }
    }
  } finally {
    await session.close();
  }

  await writeFile('competitions-manifest.json', JSON.stringify(results, null, 2), 'utf-8');
  const ok = results.filter((r) => r.ok);
  const failed = results.filter((r) => !r.ok);
  logger.success(`[RESOLVE] Concluído: ${ok.length} resolvida(s), ${failed.length} falharam. Manifesto salvo em competitions-manifest.json.`);
  if (failed.length > 0) {
    logger.warn(`[RESOLVE] Falharam: ${failed.map((f) => f.query).join(', ')}`);
  }
}

main().catch((err) => {
  logger.error(`[RESOLVE] Erro fatal: ${err.message}`);
  process.exit(1);
});
