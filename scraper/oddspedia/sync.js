// Camada de escrita da coleta de odds do Oddspedia — grava via API REST do backend Django
// (apps.odds: Market/MarketSelection/MatchMarketOdds; apps.catalog: Match.oddspedia_url,
// Team.oddspedia_team_id/oddspedia_team_name), mesmo padrão de sync/matchSync.js (djangoClient +
// cache em memória) — substitui o SQL cru direto no Postgres antigo que este arquivo usava antes
// (sync/db.js, mantido só pra scripts de manutenção avulsos, ver scraper/README.md).
//
// Diferença de schema que SIMPLIFICA o port: o catálogo novo (Market/MarketSelection) não tem
// `market_key`/`selection_key` (slug técnico do schema antigo) — o nome/label em si já é o
// identificador, então ensureMarketKey/ensureSelectionKey do original não têm equivalente aqui
// (nada foi "perdido": nenhum outro lugar do backend novo depende desse slug).
import { cached, invalidate } from '../sync/cache.js';
import { get, post, patch, listAll } from '../sync/djangoClient.js';
import { teamNamesMatch, parseOddspediaOddsMovements } from '../sync/importers.js';

// ── Competição (resolve por nome — mesmo motivo/mesmo padrão de sync/matchSync.js#resolveCompetition:
// quem chama estas funções só tem o NOME da competição em mãos, nunca o id) ────────────────────
async function resolveCompetitionId(competitionName) {
  const competitions = await cached('competitions', () => listAll('/catalog/competitions/'));
  const found = competitions.find((c) => c.name.toLowerCase() === competitionName.toLowerCase());
  if (!found) throw new Error(`Competição "${competitionName}" não encontrada no catálogo.`);
  return found.id;
}

// ── Mercados ─────────────────────────────────────────────────────────────────────────────────

export async function findMarketByName(name) {
  const markets = await cached('odds:markets', () => listAll('/odds/markets/'));
  return markets.find((m) => m.name.toLowerCase() === name.toLowerCase()) ?? null;
}

export async function createMarket(name) {
  const market = await post('/odds/markets/', { name });
  invalidate('odds:markets');
  return market;
}

// Self-heal: se já existe um mercado com esse nome (mesmo criado manualmente pelo admin),
// reaproveita — nunca cria duplicado (o backend também rejeitaria via `Market.clean()`, mas
// checar antes evita a viagem de rede de um POST fadado a falhar).
export async function resolveOrCreateMarket(name) {
  return (await findMarketByName(name)) ?? (await createMarket(name));
}

// ── Seleções ─────────────────────────────────────────────────────────────────────────────────

export async function findSelectionByLabel(marketId, label) {
  const selections = await cached(`odds:selections:${marketId}`, () => listAll('/odds/market-selections/', { market: marketId }));
  return selections.find((s) => s.label.toLowerCase() === label.toLowerCase()) ?? null;
}

export async function createSelection(marketId, label) {
  const selection = await post('/odds/market-selections/', { market: marketId, label });
  invalidate(`odds:selections:${marketId}`);
  return selection;
}

export async function resolveOrCreateSelection(marketId, label) {
  return (await findSelectionByLabel(marketId, label)) ?? (await createSelection(marketId, label));
}

// ── Partidas ─────────────────────────────────────────────────────────────────────────────────

// Casa uma partida do Oddspedia (por nome dos dois times) contra as partidas já cadastradas
// desse campeonato — sempre teamNamesMatch (estrito, nunca fuzzy). Tenta a ordem casa/fora como
// veio e invertida. Entre múltiplas partidas do mesmo par de times (turno/returno), prefere a
// que ainda não tem oddspedia_url vinculada.
export async function findMatchByTeamNames(competitionName, teamA, teamB) {
  const competitionId = await resolveCompetitionId(competitionName);
  const matches = await listAll('/catalog/matches/', { competition: competitionId });
  const candidates = matches
    .filter((m) =>
      (teamNamesMatch(m.home_team_name, teamA) && teamNamesMatch(m.away_team_name, teamB)) ||
      (teamNamesMatch(m.home_team_name, teamB) && teamNamesMatch(m.away_team_name, teamA)),
    )
    .sort((a, b) => a.date.localeCompare(b.date));
  if (candidates.length === 0) return null;
  return candidates.find((m) => !m.oddspedia_url) ?? candidates[0];
}

// Lista todas as partidas já cadastradas desse campeonato — não é chamada por nenhuma rota hoje
// (mantida por paridade com o original; útil pra um fluxo futuro de "escolha manual").
export async function listMatchesForCompetition(competitionName) {
  const competitionId = await resolveCompetitionId(competitionName);
  const matches = await listAll('/catalog/matches/', { competition: competitionId });
  return matches
    .sort((a, b) => a.date.localeCompare(b.date))
    .map((m) => ({ id: m.id, home_team_name: m.home_team_name, away_team_name: m.away_team_name, date: m.date, oddspedia_url: m.oddspedia_url }));
}

// Mesma ideia, filtrada por rodada (matchday) ou por intervalo de datas quando matchday não está
// informado (rodadas antigas de temporadas já em andamento costumam não ter esse campo) — filtro
// aplicado em memória (o endpoint de partidas não tem filtro de intervalo de data pronto).
export async function listMatchesForRound(competitionName, { matchday, dateFrom, dateTo } = {}) {
  const competitionId = await resolveCompetitionId(competitionName);
  const matches = await listAll('/catalog/matches/', { competition: competitionId });

  let filtradas;
  if (matchday != null) {
    filtradas = matches.filter((m) => m.matchday === matchday);
  } else if (dateFrom && dateTo) {
    filtradas = matches.filter((m) => m.date >= dateFrom && m.date <= dateTo);
  } else {
    throw new Error('Informe matchday ou dateFrom+dateTo.');
  }

  return filtradas
    .sort((a, b) => a.date.localeCompare(b.date))
    .map((m) => ({ id: m.id, home_team_name: m.home_team_name, away_team_name: m.away_team_name, date: m.date, oddspedia_url: m.oddspedia_url, matchday: m.matchday }));
}

// ── Times ────────────────────────────────────────────────────────────────────────────────────

// Times que jogaram esse campeonato, junto com o vínculo Oddspedia já salvo (se existir) —
// resolve por NOME (teamNamesMatch, nunca fuzzy).
export async function listEntreOddsTeamsForCompetition(competitionName) {
  const competitionId = await resolveCompetitionId(competitionName);
  const matches = await listAll('/catalog/matches/', { competition: competitionId });
  const distinctNames = [...new Set(matches.flatMap((m) => [m.home_team_name, m.away_team_name]).filter(Boolean))];
  if (distinctNames.length === 0) return [];

  const allTeams = await cached('teams', () => listAll('/catalog/teams/'));
  const resolved = new Map();
  for (const rawName of distinctNames) {
    const team = allTeams.find((t) => teamNamesMatch(t.name, rawName) || (t.short_name && teamNamesMatch(t.short_name, rawName)));
    if (team) resolved.set(team.id, team);
  }
  return [...resolved.values()]
    .map((t) => ({ id: t.id, name: t.name, short_name: t.short_name, oddspedia_team_id: t.oddspedia_team_id, oddspedia_team_name: t.oddspedia_team_name }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

// Salva o vínculo manual confirmado (nunca automático/aproximado) entre um time local e o time
// correspondente no Oddspedia.
export async function linkTeamToOddspedia(teamId, oddspediaTeamId, oddspediaTeamName) {
  await patch(`/catalog/teams/${teamId}/`, { oddspedia_team_id: oddspediaTeamId, oddspedia_team_name: oddspediaTeamName });
  invalidate('teams');
}

// Casa uma partida do Oddspedia usando os vínculos de time JÁ CONFIRMADOS
// (Team.oddspedia_team_name) — resolve os dois nomes do Oddspedia pro time real e delega pro
// casamento por texto de sempre.
export async function findMatchByTeamAliases(competitionName, oddspediaTeamA, oddspediaTeamB) {
  const allTeams = await cached('teams', () => listAll('/catalog/teams/'));
  const teamA = allTeams.find((t) => t.oddspedia_team_name === oddspediaTeamA);
  const teamB = allTeams.find((t) => t.oddspedia_team_name === oddspediaTeamB);
  if (!teamA || !teamB) return null;
  return findMatchByTeamNames(competitionName, teamA.name, teamB.name);
}

export async function setOddspediaUrl(matchId, url) {
  await patch(`/catalog/matches/${matchId}/`, { oddspedia_url: url });
}

// ── Odds ─────────────────────────────────────────────────────────────────────────────────────

// `MatchMarketOdds` tem `UniqueConstraint(match, selection)` mas a API REST não faz upsert (só
// create/update separados) — busca se já existe pra decidir POST (nova) ou PATCH (atualiza).
async function upsertMatchMarketOdds(matchId, selectionId, valores) {
  const existentes = await get('/odds/match-market-odds/', { match: matchId, selection: selectionId });
  const payload = {
    opening_odds: valores.opening_odds,
    highest_odds: valores.highest_odds,
    lowest_odds: valores.lowest_odds,
    closing_odds: valores.closing_odds,
    source: 'oddspedia',
  };
  if (existentes.results.length > 0) {
    await patch(`/odds/match-market-odds/${existentes.results[0].id}/`, payload);
  } else {
    await post('/odds/match-market-odds/', { match: matchId, selection: selectionId, ...payload });
  }
}

// Grava o histórico de movimento de um offer (uma casa de apostas, um mercado/linha, todas as
// seleções desse mercado juntas) — resolve/cria mercado e seleções conforme necessário.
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
      await upsertMatchMarketOdds(matchId, selection.id, parsed[i]);
      written += 1;
    }
  }
  return written;
}
