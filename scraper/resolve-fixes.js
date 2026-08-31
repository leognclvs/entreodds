// Corrige entradas erradas do competitions-manifest.json (resolve-names.js) — casos em que o
// resolvedByPopularity do Discovery Engine escolheu a competição errada porque o termo de busca
// era genérico demais (ex.: "Campeonato Paranaense" -> "U20 Campeonato Brasileiro", "Copa
// Sudamericana" -> "Copa América"). Aqui usamos busca + filtro MANUAL (país esperado + nome sem
// termos de categorias diferentes tipo Sub-20/feminino), em vez de confiar no desempate por
// popularidade, e ids diretos quando já sabemos o id certo (bypassa a busca textual).
import 'dotenv/config';
import { readFile, writeFile } from 'node:fs/promises';
import { DiscoverySession } from './discovery/browserSession.js';
import { findTournament, searchTournaments } from './discovery/tournamentService.js';
import { listSeasons } from './discovery/seasonService.js';
import { normalizeText } from './discovery/utils.js';
import logger from './core/logger.js';

const FIXES = [
  { key: 'Campeonato Paranaense', query: 'Paranaense', expectCountry: 'Brazil', exclude: /u1[0-9]|u20|youth|women|femin/i },
  { key: 'Campeonato Paulista', query: 'Paulista', expectCountry: 'Brazil', exclude: /u1[0-9]|u20|youth|women|femin|futsal/i },
  { key: 'Copa Libertadores', query: 'CONMEBOL Libertadores', expectCountry: 'South America', exclude: /women|femin|u20|u17/i },
  { key: 'Copa Sudamericana', query: 'CONMEBOL Sudamericana', expectCountry: 'South America', exclude: /women|femin|u20|u17/i },
  { key: 'Primeira Liga Portugal', query: 'Liga Portugal', expectCountry: 'Portugal', exclude: /u1[0-9]|u20|youth|women|femin| 2\b|ii\b/i },
  { key: 'Segunda Liga Portugal', query: 'Liga Portugal 2', expectCountry: 'Portugal', exclude: /u1[0-9]|u20|youth|women|femin/i },
];

// ids diretos (já confirmados no manifesto — LaLiga aparecia como candidato correto na busca por
// "LaLiga2", só não era o resultado ESCOLHIDO para a query "LaLiga" pura).
const DIRECT_IDS = {
  LaLiga: 8,
  LaLiga2: 54,
};

async function resolveBySearch(session, { key, query, expectCountry, exclude }) {
  const candidates = await searchTournaments(session, query);
  const good = candidates.find(
    (c) => normalizeText(c.country) === normalizeText(expectCountry) && !exclude.test(c.name),
  );
  if (!good) {
    logger.error(
      `[FIX] "${key}" (query="${query}") — nenhum candidato bateu (país esperado: ${expectCountry}). ` +
        `Candidatos: ${candidates.map((c) => `${c.name}/${c.country}`).join(', ') || 'nenhum'}`,
    );
    return null;
  }
  return good;
}

async function main() {
  const raw = await readFile('competitions-manifest.json', 'utf-8');
  const manifest = JSON.parse(raw);

  const session = await new DiscoverySession().open();
  try {
    for (const fix of FIXES) {
      const idx = manifest.findIndex((m) => m.query === fix.key);
      if (idx === -1) continue;
      logger.info(`[FIX] Corrigindo "${fix.key}"...`);
      const tournament = await resolveBySearch(session, fix);
      if (!tournament) continue;
      const seasons = await listSeasons(session, tournament);
      if (seasons.length === 0) {
        logger.error(`[FIX] "${fix.key}" -> ${tournament.name} (${tournament.country}) sem temporadas.`);
        continue;
      }
      const latest = seasons[0];
      manifest[idx] = {
        query: fix.key,
        ok: true,
        tournamentId: tournament.id,
        resolvedName: tournament.name,
        country: tournament.country,
        season: latest.name ?? String(latest.year),
        seasonId: latest.id,
      };
      logger.success(`[FIX] "${fix.key}" -> ${tournament.name} (${tournament.country}) / ${latest.name ?? latest.year}`);
    }

    for (const [key, id] of Object.entries(DIRECT_IDS)) {
      const idx = manifest.findIndex((m) => m.query === key);
      if (idx === -1) continue;
      logger.info(`[FIX] Resolvendo "${key}" direto por id=${id}...`);
      const tournament = await findTournament(session, String(id));
      const seasons = await listSeasons(session, tournament);
      const latest = seasons[0];
      manifest[idx] = {
        query: key,
        ok: true,
        tournamentId: tournament.id,
        resolvedName: tournament.name,
        country: tournament.country,
        season: latest.name ?? String(latest.year),
        seasonId: latest.id,
      };
      logger.success(`[FIX] "${key}" -> ${tournament.name} (${tournament.country}) / ${latest.name ?? latest.year}`);
    }
  } finally {
    await session.close();
  }

  await writeFile('competitions-manifest.json', JSON.stringify(manifest, null, 2), 'utf-8');
  logger.success('[FIX] Manifesto atualizado.');
}

main().catch((err) => {
  logger.error(`[FIX] Erro fatal: ${err.message}`);
  process.exit(1);
});
