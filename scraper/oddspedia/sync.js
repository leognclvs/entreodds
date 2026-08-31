// Camada de escrita da coleta de odds do Oddspedia no Postgres local — grava nas MESMAS tabelas
// que o schema local usa (odds.markets/odds.market_selections/odds.match_market_odds, ver
// postgres/schema/04_odds_tables.sql). resolveOrCreateMarket/resolveOrCreateSelection
// reimplementam ensureMarketKey/ensureSelectionKey do EntreOdds original (que só existiam do
// lado browser) usando SQL direto via sync/db.js.
import { query, queryOne, buildInsert } from '../sync/db.js';
import { teamNamesMatch, parseOddspediaOddsMovements } from '../sync/importers.js';

function slugify(text) {
  return String(text ?? '')
    .toLowerCase()
    .normalize('NFD').replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

export async function findMarketByName(name) {
  return queryOne('SELECT * FROM markets WHERE name ILIKE $1 LIMIT 1', [name]);
}

export async function createMarket(name) {
  const { text, values } = buildInsert('markets', { name });
  return queryOne(text, values);
}

async function ensureMarketKey(market) {
  if (market.market_key) return market.market_key;
  const base = slugify(market.name) || 'mercado';
  let candidate = base;
  let suffix = 2;
  for (;;) {
    const existing = await queryOne('SELECT id FROM markets WHERE market_key = $1', [candidate]);
    if (!existing) break;
    candidate = `${base}_${suffix}`;
    suffix += 1;
  }
  await query('UPDATE markets SET market_key = $1 WHERE id = $2', [candidate, market.id]);
  return candidate;
}

// Self-heal: se já existe um mercado com esse nome (mesmo criado manualmente), reaproveita —
// nunca cria duplicado. Sempre garante market_key preenchido antes de devolver.
export async function resolveOrCreateMarket(name) {
  const existing = await findMarketByName(name);
  const market = existing ?? (await createMarket(name));
  const marketKey = await ensureMarketKey(market);
  return { ...market, market_key: marketKey };
}

export async function findSelectionByLabel(marketId, label) {
  return queryOne(
    'SELECT * FROM market_selections WHERE market_id = $1 AND label ILIKE $2 LIMIT 1',
    [marketId, label],
  );
}

export async function createSelection(marketId, label) {
  const { text, values } = buildInsert('market_selections', { market_id: marketId, label });
  return queryOne(text, values);
}

async function ensureSelectionKey(marketId, selection) {
  if (selection.selection_key) return selection.selection_key;
  const base = slugify(selection.label) || 'selecao';
  let candidate = base;
  let suffix = 2;
  for (;;) {
    const existing = await queryOne(
      'SELECT id FROM market_selections WHERE market_id = $1 AND selection_key = $2',
      [marketId, candidate],
    );
    if (!existing) break;
    candidate = `${base}_${suffix}`;
    suffix += 1;
  }
  await query('UPDATE market_selections SET selection_key = $1 WHERE id = $2', [candidate, selection.id]);
  return candidate;
}

// Mesmo motivo de resolveOrCreateMarket: sempre garante selection_key preenchido antes de devolver.
export async function resolveOrCreateSelection(marketId, label) {
  const existing = await findSelectionByLabel(marketId, label);
  const selection = existing ?? (await createSelection(marketId, label));
  const selectionKey = await ensureSelectionKey(marketId, selection);
  return { ...selection, selection_key: selectionKey };
}

// Casa uma partida do Oddspedia (por nome dos dois times) contra as partidas já cadastradas
// desse campeonato — sempre teamNamesMatch (estrito, nunca fuzzy). Tenta a ordem casa/fora como
// veio e invertida. Entre múltiplas partidas do mesmo par de times (turno/returno), prefere a
// que ainda não tem oddspedia_url vinculada.
//
// Filtra por competition_name (texto), não por competition_id: o pipeline do Sofascore grava
// matches.competition_id como NULL na maior parte das partidas — só competition_name é
// confiável.
export async function findMatchByTeamNames(competitionName, teamA, teamB) {
  const { rows } = await query(
    'SELECT * FROM matches WHERE competition_name ILIKE $1 ORDER BY date ASC',
    [competitionName],
  );
  const candidates = rows.filter((m) =>
    (teamNamesMatch(m.home_team_name, teamA) && teamNamesMatch(m.away_team_name, teamB)) ||
    (teamNamesMatch(m.home_team_name, teamB) && teamNamesMatch(m.away_team_name, teamA)),
  );
  if (candidates.length === 0) return null;
  return candidates.find((m) => !m.oddspedia_url) ?? candidates[0];
}

// Lista todas as partidas já cadastradas desse campeonato, pra escolha manual quando o
// casamento automático por nome não encontra nada.
export async function listMatchesForCompetition(competitionName) {
  const { rows } = await query(
    `SELECT id, home_team_name, away_team_name, date, oddspedia_url
     FROM matches WHERE competition_name ILIKE $1 ORDER BY date ASC`,
    [competitionName],
  );
  return rows;
}

// Mesma ideia, filtrada por rodada (matchday) ou por intervalo de datas quando matchday não está
// preenchido (rodadas antigas de temporadas já em andamento costumam não ter esse campo).
export async function listMatchesForRound(competitionName, { matchday, dateFrom, dateTo } = {}) {
  if (matchday != null) {
    const { rows } = await query(
      `SELECT id, home_team_name, away_team_name, date, oddspedia_url, matchday
       FROM matches WHERE competition_name ILIKE $1 AND matchday = $2 ORDER BY date ASC`,
      [competitionName, matchday],
    );
    return rows;
  }
  if (dateFrom && dateTo) {
    const { rows } = await query(
      `SELECT id, home_team_name, away_team_name, date, oddspedia_url, matchday
       FROM matches WHERE competition_name ILIKE $1 AND date >= $2 AND date <= $3 ORDER BY date ASC`,
      [competitionName, dateFrom, dateTo],
    );
    return rows;
  }
  throw new Error('Informe matchday ou dateFrom+dateTo.');
}

// Lista os times que jogaram esse campeonato, junto com o vínculo Oddspedia já salvo (se
// existir) — resolve por NOME (teamNamesMatch, nunca fuzzy), já que home_team_id/away_team_id
// ficam NULL na maior parte das partidas.
export async function listEntreOddsTeamsForCompetition(competitionName) {
  const { rows: matches } = await query(
    'SELECT home_team_name, away_team_name FROM matches WHERE competition_name ILIKE $1',
    [competitionName],
  );
  const distinctNames = [...new Set(
    matches.flatMap((m) => [m.home_team_name, m.away_team_name]).filter(Boolean),
  )];
  if (distinctNames.length === 0) return [];

  const { rows: allTeams } = await query(
    'SELECT id, name, short_name, oddspedia_team_id, oddspedia_team_name FROM teams',
  );

  const resolved = new Map();
  for (const rawName of distinctNames) {
    const team = allTeams.find(
      (t) => teamNamesMatch(t.name, rawName) || (t.short_name && teamNamesMatch(t.short_name, rawName)),
    );
    if (team) resolved.set(team.id, team);
  }
  return [...resolved.values()].sort((a, b) => a.name.localeCompare(b.name));
}

// Salva o vínculo manual confirmado (nunca automático/aproximado) entre um time local e o
// time correspondente no Oddspedia.
export async function linkTeamToOddspedia(teamId, oddspediaTeamId, oddspediaTeamName) {
  await query('UPDATE teams SET oddspedia_team_id = $1, oddspedia_team_name = $2 WHERE id = $3', [
    oddspediaTeamId,
    oddspediaTeamName,
    teamId,
  ]);
}

// Casa uma partida do Oddspedia usando os vínculos de time JÁ CONFIRMADOS (teams.oddspedia_team_name)
// — resolve os dois nomes do Oddspedia pro time real e delega pro casamento por texto de sempre.
export async function findMatchByTeamAliases(competitionName, oddspediaTeamA, oddspediaTeamB) {
  const { rows: teams } = await query(
    'SELECT id, name, oddspedia_team_name FROM teams WHERE oddspedia_team_name = ANY($1::text[])',
    [[oddspediaTeamA, oddspediaTeamB]],
  );
  const teamA = teams.find((t) => t.oddspedia_team_name === oddspediaTeamA);
  const teamB = teams.find((t) => t.oddspedia_team_name === oddspediaTeamB);
  if (!teamA || !teamB) return null;

  return findMatchByTeamNames(competitionName, teamA.name, teamB.name);
}

export async function setOddspediaUrl(matchId, url) {
  await query('UPDATE matches SET oddspedia_url = $1 WHERE id = $2', [url, matchId]);
}

// Grava o histórico de movimento de um offer (uma casa de apostas, um mercado/linha, todas as
// seleções desse mercado juntas) — resolve/cria mercado e seleções conforme necessário, depois
// upsert em lote em match_market_odds.
export async function upsertOffersForMatch(matchId, offersWithMovements, { resolveMarketName, resolveSelectionLabel }) {
  let written = 0;
  for (const { offer, movements } of offersWithMovements) {
    if (!movements) continue;
    let parsed;
    try {
      parsed = parseOddspediaOddsMovements(movements);
    } catch {
      continue; // resposta sem o formato esperado — pula esse offer, não derruba a partida inteira
    }
    if (parsed.length === 0) continue;

    const marketName = resolveMarketName(offer.market_name, offer.line, offer.period_name);
    const market = await resolveOrCreateMarket(marketName);

    for (let i = 0; i < parsed.length; i++) {
      const label = resolveSelectionLabel(offer.market_name, offer.line, i + 1, offer.oddsnames);
      const selection = await resolveOrCreateSelection(market.id, label);
      await query(
        `INSERT INTO match_market_odds (match_id, selection_id, opening_odds, highest_odds, lowest_odds, closing_odds, source, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, 'oddspedia', now())
         ON CONFLICT (match_id, selection_id) DO UPDATE SET
           opening_odds = EXCLUDED.opening_odds,
           highest_odds = EXCLUDED.highest_odds,
           lowest_odds = EXCLUDED.lowest_odds,
           closing_odds = EXCLUDED.closing_odds,
           source = EXCLUDED.source,
           updated_at = EXCLUDED.updated_at`,
        [matchId, selection.id, parsed[i].opening_odds, parsed[i].highest_odds, parsed[i].lowest_odds, parsed[i].closing_odds],
      );
      written += 1;
    }
  }
  return written;
}
