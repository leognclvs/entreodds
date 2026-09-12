import discovery, { DiscoverySession } from '../discovery/index.js';
import { findMatchesBySofascoreIds } from '../sync/matchWrites.js';

// Anota cada partida descoberta com o que já existe no Supabase (por sofascore_id) — permite a
// página de admin mostrar "já importada" e deixar de selecioná-la por padrão, evitando gastar
// navegador coletando de novo algo que já está no banco (ver server/jobQueue.js#shouldSkip
// para a checagem equivalente do lado do servidor, que vale mesmo se a UI selecionar mesmo assim).
async function annotateAlreadyImported(matches) {
  const known = await findMatchesBySofascoreIds(matches.map((m) => m.eventId));
  return matches.map((m) => {
    const existing = known.get(m.eventId);
    return {
      ...m,
      alreadyImported: existing
        ? {
            status: existing.status,
            homeScore: existing.home_score,
            awayScore: existing.away_score,
            // true só quando NENHUM dos campos novos (árbitro/estádio/odds — ver migration
            // 20260724090000) veio preenchido, ou seja, a partida nunca passou pelo sync depois
            // dessa migration. Uma partida que já foi recoletada mas legitimamente não tem odds
            // históricas na Sofascore (comum em jogos antigos) não conta como "faltando" — não
            // adianta recoletar de novo pra um dado que a fonte não tem.
            missingNewFields: !existing.referee_name && !existing.venue_name && !existing.odds_home,
            // Partida 'finished' com placar mas SEM estatística nenhuma — só a categoria "match"
            // foi capturada numa coleta anterior (falha parcial: timeout, bloqueio momentâneo,
            // etc. — a categoria "statistics" é opcional em syncMatchToSupabase, então uma coleta
            // incompleta ainda grava o resto normalmente, sem sinalizar erro nenhum pro admin).
            missingStats: Object.keys(existing.stats_total ?? {}).length <= 2,
          }
        : null,
    };
  });
}

export async function runDiscovery(tournament, season) {
  const result = await discovery.discoverTournament(tournament, season);
  return { ...result, matches: await annotateAlreadyImported(result.matches) };
}

// Descobre várias competições+temporadas em sequência, reaproveitando UMA ÚNICA sessão/aba do
// navegador para o lote inteiro (ver discoveryEngine.js#discoverTournament, `options.session`)
// em vez de abrir um Chromium novo por par — o Discovery Engine já se autolimita entre chamadas
// (ver discovery/config.js#discoveryDelay). Devolve tudo combinado numa lista só, para
// revisão/seleção em um único lote em vez de uma descoberta manual por vez.
export async function runDiscoveryBatch(pairs) {
  const results = [];
  const combinedMatches = [];
  const session = await new DiscoverySession().open();

  try {
    for (const { tournament, season } of pairs) {
      try {
        // eslint-disable-next-line no-await-in-loop
        const result = await discovery.discoverTournament(tournament, season, { session });
        results.push({ tournament, season, ok: true, report: result.report });
        combinedMatches.push(
          ...result.matches.map((m) => ({
            ...m,
            sourceTournament: result.tournament.name,
            sourceSeason: result.season.name ?? result.season.year,
          })),
        );
      } catch (err) {
        results.push({ tournament, season, ok: false, error: err.message });
      }
    }
  } finally {
    await session.close();
  }

  return { results, matches: await annotateAlreadyImported(combinedMatches) };
}
