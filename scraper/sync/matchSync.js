// Orquestra a sincronização de UMA partida já coletada (resultado de collector/collector.js)
// para o Postgres local — cria/associa times e jogadores no cadastro, mapeia estatísticas/
// eventos/escalação usando os MESMOS parsers puros do EntreOdds (ver sync/importers.js) e grava
// tudo via sync/matchWrites.js.
//
// Adaptado do matchSync.js original do EntreOdds: a lógica de resolução de times/jogadores e
// mapeamento de dados é idêntica (reaproveita o comportamento já validado do site em produção),
// mas os passos finais de geração de previsão (motor TS), resolução de palpites públicos e de
// bolão foram REMOVIDOS — este projeto não tem essas tabelas/features. A previsão agora é
// responsabilidade da camada Django/Python (prediction_engine, a portar), que lê os dados brutos
// gravados aqui, não é mais disparada automaticamente pelo scraper.
import {
  importSofascoreJson,
  parseSofascoreEvents,
  importPlayerJson,
  applyImportResult,
  buildTeamRegistryEntry,
  buildPlayerEntryFromRaw,
  namesMatch,
  teamNamesMatch,
  resolveTeamName,
} from './importers.js';
import {
  getTeams,
  createTeam,
  updateTeam,
  getPlayers,
  createPlayer,
  updatePlayer,
  getSeasons,
  getCompetitions,
} from './teamsPlayers.js';
import { findMatchBySofascoreId, getMatchStateById, upsertMatch, replaceMatchEvents, replacePlayerMatchStats } from './matchWrites.js';
import { cached } from './cache.js';
import { resolvePlayerId } from './playerLinking.js';

const STATUS_MAP = {
  notstarted: 'scheduled',
  inprogress: 'live',
  finished: 'finished',
  postponed: 'scheduled',
  // matches.status só existe como 'scheduled'|'live'|'finished' — não há valor pro banco pra
  // "cancelado/abandonado". Mapear pra 'finished' gravaria um placar 0-0 FALSO como resultado
  // real. Mapear pra 'scheduled' é o mal menor: fica fora das agregações de "finished" e
  // continua elegível pra nova tentativa de coleta.
  canceled: 'scheduled',
  interrupted: 'live',
  suspended: 'live',
  abandoned: 'scheduled',
  delayed: 'scheduled',
};

function mapStatus(rawType) {
  const key = String(rawType ?? '').toLowerCase();
  return STATUS_MAP[key] ?? 'scheduled';
}

function scoreOf(raw) {
  if (raw == null) return 0;
  if (typeof raw === 'object') {
    if (typeof raw.penalties === 'number') return raw.normaltime ?? raw.display ?? raw.current ?? 0;
    return raw.current ?? raw.display ?? 0;
  }
  return raw;
}

function penaltiesOf(raw) {
  if (raw == null || typeof raw !== 'object') return null;
  const value = raw.penalties;
  return typeof value === 'number' ? value : null;
}

/**
 * A Sofascore às vezes não manda `goalsConceded` nas estatísticas do goleiro (visto ao vivo:
 * o bloco `statistics` do jogador simplesmente não tem essa chave, mesmo tendo `saves`/
 * `goalsPrevented` normalmente preenchidos) — sem ela, `PlayerMatchStat.goals_conceded` fica no
 * default do model (0), indistinguível de um goleiro que realmente não sofreu gol nenhum (ex.:
 * confirmado ao vivo — Internacional 0x1 Athletico: o goleiro do Internacional, que jogou os 90
 * minutos inteiros, aparecia com `goals_conceded: 0` mesmo tendo sofrido o gol do jogo).
 *
 * Corrige isso pro caso simples e confiável: um goleiro que jogou a partida INTEIRA (nunca foi
 * substituído — minutos jogados batendo com a duração real da partida, o maior valor de
 * `minutes_played` entre todos os jogadores) sofreu exatamente os gols que o time ADVERSÁRIO
 * marcou no placar final — deriva daí, sempre (mesmo quando a Sofascore já mandou o valor certo,
 * já que o placar final é uma fonte mais confiável do que um campo que às vezes falta).
 * Goleiros substituídos no meio do jogo ficam com o que a Sofascore mandou (ou 0, se também
 * faltar) — atribuir os gols certos a cada um exigiria cruzar o minuto de cada gol com o minuto
 * da substituição, fora do escopo deste ajuste pontual.
 */
function preencherGolsSofridosDeGoleiro(playerStats, homeScore, awayScore) {
  if (playerStats.length === 0) return;
  const duracaoTotal = Math.max(...playerStats.map((s) => s.minutes_played ?? 0));
  if (duracaoTotal === 0) return;
  for (const s of playerStats) {
    if (s.position !== 'G') continue;
    if ((s.minutes_played ?? 0) < duracaoTotal) continue;
    s.goals_conceded = s.team === 'home' ? awayScore : homeScore;
  }
}

function livePeriodOf(event) {
  return event.status?.type === 'inprogress' ? (event.status.description ?? null) : null;
}

function livePeriodStartOf(event) {
  if (event.status?.type !== 'inprogress') return null;
  const ts = event.time?.currentPeriodStartTimestamp;
  return typeof ts === 'number' ? new Date(ts * 1000).toISOString() : null;
}

function pct(part, total) {
  if (!part || !total) return 0;
  return Math.round((part / total) * 1000) / 10;
}

// Converte odd fracionária britânica da Sofascore ("7/4", "1/1"...) pra decimal.
function fractionalToDecimal(fractionalValue) {
  if (typeof fractionalValue !== 'string') return null;
  const [numStr, denStr] = fractionalValue.split('/');
  const num = Number(numStr);
  const den = Number(denStr);
  if (!Number.isFinite(num) || !Number.isFinite(den) || den === 0) return null;
  return Math.round((1 + num / den) * 100) / 100;
}

function oddsOf(collectorResult) {
  const empty = { odds_home: null, odds_draw: null, odds_away: null };
  const captured = collectorResult.captured ?? {};
  const oddsKey = Object.keys(captured).find((k) => k.startsWith('odds_'));
  if (!oddsKey) return empty;

  const oddsJson = captured[oddsKey];
  const markets = oddsJson?.markets ?? [];
  const market = markets.find((m) => m.marketGroup === '1X2' || m.marketName === 'Full time') ?? markets[0];
  const choices = market?.choices ?? [];
  const choiceByName = new Map(choices.map((c) => [c.name, c]));

  return {
    odds_home: fractionalToDecimal(choiceByName.get('1')?.fractionalValue),
    odds_draw: fractionalToDecimal(choiceByName.get('X')?.fractionalValue),
    odds_away: fractionalToDecimal(choiceByName.get('2')?.fractionalValue),
  };
}

// teamNamesMatch (igualdade exata após normalizar) — não namesMatch (fuzzy): o fuzzy match faz
// "West Ham United" colidir com "Manchester United" e "Leeds" colidir com "Leeds United",
// atribuindo silenciosamente o time (e os jogadores da partida) ao clube ERRADO.
function findTeamInRegistry(allTeams, sofaTeam) {
  if (sofaTeam.id != null) {
    const byId = allTeams.find((t) => t.sofascore_id === sofaTeam.id);
    if (byId) return byId;
  }
  const byName = allTeams.find((t) => teamNamesMatch(t.name, sofaTeam.name));
  if (byName) return byName;
  if (sofaTeam.shortName) {
    const byShort = allTeams.find((t) => t.short_name && teamNamesMatch(t.short_name, sofaTeam.shortName));
    if (byShort) return byShort;
  }
  return undefined;
}

async function resolveOrCreateTeam(allTeams, sofaTeamRaw, outcomes) {
  const existing = findTeamInRegistry(allTeams, sofaTeamRaw);
  if (existing) {
    if (existing.sofascore_id == null && sofaTeamRaw.id != null) {
      try {
        const updated = await updateTeam(existing.id, { sofascore_id: sofaTeamRaw.id });
        Object.assign(existing, updated);
      } catch {
        // Não crítico — segue com o time encontrado mesmo sem conseguir preencher sofascore_id.
      }
    }
    outcomes.push({ name: sofaTeamRaw.name, action: 'found', teamId: existing.id });
    return existing;
  }
  const created = await createTeam(buildTeamRegistryEntry(sofaTeamRaw));
  outcomes.push({ name: sofaTeamRaw.name, action: 'created', teamId: created.id });
  allTeams.push(created);
  return created;
}

async function resolveOrCreatePlayers(rawPlayers, teamIdByName, homeTeamName, awayTeamName, outcomes) {
  const allPlayers = await cached('players', getPlayers);
  for (const entry of rawPlayers) {
    const name = entry.player?.name;
    if (!name) continue;

    const resolvedTeamName = resolveTeamName(entry.team, homeTeamName, awayTeamName);
    const teamId = teamIdByName.get(resolvedTeamName) ?? null;
    const sofascoreId = entry.player?.id ?? null;

    const bySofascoreId = sofascoreId != null
      ? allPlayers.find((p) => p.sofascore_id === sofascoreId)
      : undefined;

    const byNameRaw = !bySofascoreId ? allPlayers.find((p) => namesMatch(p.name, name)) : undefined;
    const byName = byNameRaw && (byNameRaw.sofascore_id == null || byNameRaw.sofascore_id === sofascoreId)
      ? byNameRaw
      : undefined;

    const match = bySofascoreId ?? byName;

    if (match) {
      const patch = {};
      if (sofascoreId != null && match.sofascore_id == null) patch.sofascore_id = sofascoreId;
      if (teamId && match.team_id !== teamId) patch.team_id = teamId;
      if (Object.keys(patch).length > 0) {
        try {
          const updated = await updatePlayer(match.id, patch);
          Object.assign(match, updated);
          outcomes.push({ name, action: 'updated' });
        } catch (err) {
          outcomes.push({ name, action: 'error', errorMsg: err.message });
        }
      } else {
        outcomes.push({ name, action: 'found' });
      }
      continue;
    }

    try {
      const created = await createPlayer(buildPlayerEntryFromRaw(entry, teamId));
      allPlayers.push(created);
      outcomes.push({ name, action: 'created' });
    } catch (err) {
      outcomes.push({ name, action: 'error', errorMsg: err.message });
    }
  }
}

async function resolveSeasonName(seasonId) {
  if (!seasonId) return null;
  const seasons = await cached('seasons', getSeasons);
  return seasons.find((s) => s.id === seasonId)?.name ?? null;
}

// Match.competition é uma FK de verdade no Django (precisa dela preenchida pra a partida entrar
// na tabela de classificação calculada, ver apps.catalog.views.CompetitionStandingsView) — mas,
// diferente de time/jogador, NUNCA cria uma Competition nova aqui: o model exige campos que o
// scraper não sabe preencher sozinho (format, level, país). Se não achar por nome exato, a
// partida ainda grava normalmente (competition_name, o texto, sempre é gravado à parte) — só não
// entra na tabela calculada até alguém cadastrar/linkar a competição no admin.
async function resolveCompetition(competitionName, warnings) {
  const competitions = await cached('competitions', getCompetitions);
  const match = competitions.find((c) => c.name.toLowerCase() === competitionName.toLowerCase());
  if (!match) {
    warnings.push(
      `Competição "${competitionName}" não encontrada no catálogo — a partida foi gravada sem o vínculo ` +
        `estruturado (competition_name preenchido, mas fora da tabela de classificação calculada).`,
    );
    return null;
  }
  return match.id;
}

// collectorResult é o retorno de collector/collector.js#processMatch (contém .captured, o mapa
// bruto categoria -> JSON, e .players, a lista mesclada de jogadores das escalações).
// options é decidido por quem chama (CLI/servidor de coleta):
//   { competitionName, seasonId, matchday, groupName, matchId? }
export async function syncMatchToDb(collectorResult, options) {
  const { competitionName, seasonId = null, matchday = null, groupName = null, matchId = null } = options;
  const warnings = [...(collectorResult.warnings ?? [])];
  const teamOutcomes = [];
  const playerOutcomes = [];

  const matchJson = collectorResult.captured?.match;
  if (!matchJson) {
    throw new Error('A categoria "match" não foi capturada — sem ela não é possível identificar times/data/placar.');
  }
  const event = matchJson.event ?? matchJson;
  const homeTeamRaw = event.homeTeam;
  const awayTeamRaw = event.awayTeam;
  if (!homeTeamRaw?.name || !awayTeamRaw?.name) {
    throw new Error('match.json não contém homeTeam/awayTeam — dado inesperado da Sofascore.');
  }

  const allTeams = await cached('teams', getTeams);
  const homeTeam = await resolveOrCreateTeam(allTeams, homeTeamRaw, teamOutcomes);
  const awayTeam = await resolveOrCreateTeam(allTeams, awayTeamRaw, teamOutcomes);
  const teamIdByName = new Map([
    [homeTeamRaw.name, homeTeam.id],
    [awayTeamRaw.name, awayTeam.id],
  ]);

  const mappedStatus = mapStatus(event.status?.type);
  const competitionId = await resolveCompetition(competitionName, warnings);

  const payload = {
    sofascore_id: event.id ?? Number(collectorResult.matchId) ?? null,
    competition: competitionId,
    competition_name: competitionName,
    season: seasonId,
    group_name: groupName,
    home_team: homeTeam.id,
    away_team: awayTeam.id,
    home_team_name: homeTeamRaw.name,
    away_team_name: awayTeamRaw.name,
    home_score: scoreOf(event.homeScore),
    away_score: scoreOf(event.awayScore),
    home_penalties: penaltiesOf(event.homeScore),
    away_penalties: penaltiesOf(event.awayScore),
    date: event.startTimestamp ? new Date(event.startTimestamp * 1000).toISOString() : new Date().toISOString(),
    matchday: matchday ?? event.roundInfo?.round ?? 1,
    status: mappedStatus,
    live_period: livePeriodOf(event),
    live_period_start: livePeriodStartOf(event),
    referee_name: event.referee?.name ?? null,
    venue_name: event.venue?.name ?? null,
    venue_city: event.venue?.city?.name ?? null,
    home_coach: event.homeTeam?.manager?.name ?? null,
    away_coach: event.awayTeam?.manager?.name ?? null,
    ...oddsOf(collectorResult),
  };

  // Liga o "Modo Ao Vivo" sozinho assim que uma coleta normal encontra a partida em andamento;
  // desliga de volta quando a mesma coleta já a encontra encerrada.
  if (mappedStatus === 'live') payload.live_tracking_enabled = true;
  if (mappedStatus === 'finished') payload.live_tracking_enabled = false;

  const statisticsJson = collectorResult.captured?.statistics;
  let statsImported = 0;
  if (statisticsJson) {
    try {
      const mapped = importSofascoreJson(JSON.stringify(statisticsJson));
      Object.assign(payload, mapped.matchFields);
      payload.stats_total = mapped.total;
      payload.stats_first_half = mapped.firstHalf;
      payload.stats_second_half = mapped.secondHalf;
      payload.home_pass_accuracy = pct(mapped.total.accurate_passes_home, mapped.total.passes_home);
      payload.away_pass_accuracy = pct(mapped.total.accurate_passes_away, mapped.total.passes_away);
      statsImported = mapped.imported.length;
    } catch (err) {
      warnings.push(`Falha ao mapear estatísticas: ${err.message}`);
    }
  } else {
    warnings.push('Categoria "statistics" não capturada — estatísticas do time ficarão zeradas.');
  }

  // eventsCaptured/statsCaptured distinguem "esta categoria não veio nesta coleta" de "veio e
  // está genuinamente vazia" — replaceMatchEvents/replacePlayerMatchStats APAGAM tudo que já
  // existe antes de inserir; chamá-los com [] quando a categoria não foi capturada nesta rodada
  // destruiria dados já gravados numa coleta anterior bem-sucedida.
  let events = [];
  let eventsCaptured = false;
  if (collectorResult.captured?.incidents) {
    try {
      events = parseSofascoreEvents(collectorResult.captured.incidents).events;
      eventsCaptured = true;
    } catch (err) {
      warnings.push(`Falha ao mapear eventos: ${err.message}`);
    }
  } else {
    warnings.push('Categoria "incidents" não capturada — eventos da partida não foram atualizados.');
  }

  const existing = matchId ? await getMatchStateById(matchId) : await findMatchBySofascoreId(payload.sofascore_id);

  // Grava finished_at só na transição pra encerrada — recoletas seguintes da mesma partida já
  // finalizada não reescrevem, senão o "acabou há X min" reiniciaria a cada re-sincronização.
  if (mappedStatus === 'finished' && !existing?.finished_at) {
    const RECENT_COLLECTION_WINDOW_MS = 4 * 3_600_000;
    const TYPICAL_MATCH_DURATION_MS = 2 * 3_600_000;
    const kickoffMs = payload.date ? new Date(payload.date).getTime() : null;
    const isDelayedCollection = kickoffMs != null && Date.now() - kickoffMs > RECENT_COLLECTION_WINDOW_MS;
    payload.finished_at = isDelayedCollection
      ? new Date(kickoffMs + TYPICAL_MATCH_DURATION_MS).toISOString()
      : new Date().toISOString();
  }

  const matchRow = await upsertMatch(existing?.id ?? null, payload);

  let playerStats = [];
  const rawPlayers = collectorResult.players ?? [];
  const statsCaptured = rawPlayers.length > 0;
  if (statsCaptured) {
    await resolveOrCreatePlayers(rawPlayers, teamIdByName, homeTeamRaw.name, awayTeamRaw.name, playerOutcomes);
    const importResult = importPlayerJson(
      JSON.stringify(rawPlayers),
      [],
      matchRow.id,
      homeTeamRaw.name,
      awayTeamRaw.name,
    );
    playerStats = applyImportResult(importResult, []).map(({ id, ...rest }) => rest);
    preencherGolsSofridosDeGoleiro(playerStats, payload.home_score, payload.away_score);
  } else {
    warnings.push('Categoria "lineups" não capturada — estatísticas de jogador não foram atualizadas.');
  }

  // player_id de eventos/estatísticas fica de fora do payload dos parsers puros (só sabem nome) —
  // resolve aqui, depois que resolveOrCreatePlayers (acima) já garantiu que o cache de jogadores
  // está atualizado com qualquer jogador novo criado nesta própria coleta.
  if (eventsCaptured || statsCaptured) {
    const allPlayersForLinking = await cached('players', getPlayers);
    events = events.map((e) => ({
      ...e,
      player_id: resolvePlayerId(allPlayersForLinking, e.player_name, e.team === 'home' ? homeTeam.id : awayTeam.id),
    }));
    playerStats = playerStats.map((s) => ({
      ...s,
      player_id: resolvePlayerId(allPlayersForLinking, s.player_name, s.team === 'home' ? homeTeam.id : awayTeam.id),
    }));
  }

  if (eventsCaptured) await replaceMatchEvents(matchRow.id, events);
  if (statsCaptured) await replacePlayerMatchStats(matchRow.id, playerStats);

  return {
    match: matchRow,
    teamOutcomes,
    playerOutcomes,
    statsImported,
    eventsImported: events.length,
    playerStatsImported: playerStats.length,
    warnings,
  };
}
