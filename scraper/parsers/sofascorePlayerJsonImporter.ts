// Parses and maps Sofascore per-player statistics JSON into the internal
// PlayerMatchStat format. Input can be:
//   • A JSON array:  [{...}, {...}]
//   • Concatenated NDJSON objects:  {...}\n{...}
//
// This module is intentionally pure/synchronous — no Supabase calls.
// All async orchestration (team creation, player creation) lives in
// sofascoreImportOrchestrator.ts.

import type { PlayerMatchStat } from './matchService';
import { EMPTY_PLAYER_STAT } from './playerPositions';

// ─── Sofascore raw types ──────────────────────────────────────────────────────

export interface SofascoreTeamRaw {
  id?: number;                   // Sofascore team ID
  name: string;
  shortName?: string;
  nameCode?: string;             // abbreviation, e.g. "PSG"
  national?: boolean;            // true = national team
  type?: number;                 // 0 = club
  slug?: string;
  gender?: string;
  country?: { alpha2?: string; name?: string };
  city?: string;
  foundationDateTimestamp?: number; // Unix seconds
  primaryUniformColor?: string;
  secondaryUniformColor?: string;
  logo?: string;                 // URL when present in the response
}

export interface SofascorePlayerRaw {
  player: {
    name: string;
    shortName?: string;
    firstName?: string;
    lastName?: string;
    position?: string;
    jerseyNumber?: string | number;
    id?: number;
    dateOfBirthTimestamp?: number; // Unix seconds → age
    height?: number;               // cm
    country?: { alpha2?: string; name?: string };
  };
  // The CDP scraper writes each player file with `team` already collapsed to
  // the side it played on ('home' | 'away') instead of full team metadata —
  // handle both shapes since users paste directly from those files.
  team: SofascoreTeamRaw | 'home' | 'away';
  statistics: Record<string, unknown>;
  position?: string; // Sofascore position code: G / D / M / F
  substitute?: boolean; // true = começou no banco
  captain?: boolean;
  extra?: unknown;
}

// ─── Public output types ──────────────────────────────────────────────────────

export interface PlayerJsonValidation {
  valid: boolean;
  errorCode?: 'EMPTY' | 'INVALID_JSON' | 'NO_PLAYERS' | 'WRONG_STRUCTURE';
  errorMessage?: string;
  playerCount: number;
  lineCount: number;
}

export interface PlayerImportRecord {
  importedStats: Partial<PlayerMatchStat>;
  extraStats: Record<string, number>;
  sofascoreName: string;
  sofascoreShortName: string;
  sofascorePosition: string;
  teamName: string;
  matchedExistingIndex: number | null;
  rawPlayerData: SofascorePlayerRaw;
}

export interface PlayerJsonImportResult {
  records: PlayerImportRecord[];
  playersMatched: number;
  playersNotFound: number;
  totalStatsImported: number;
  newStats: { key: string; positions: string[] }[];
}

// ─── Registry entry types ─────────────────────────────────────────────────────
// Mirror Omit<Team|Player, 'id'|'created_at'|...> without importing configService
// to avoid circular imports.

export interface NewTeamData {
  name: string;
  short_name: string;
  country: string;
  logo_url: string | null;
  history: string;
  founded_year: number | null;
  stadium: string;
  colors: string;
  sofascore_id: number | null;
}

export interface NewPlayerData {
  name: string;
  team_id: string | null;
  position: string;
  nationality: string;
  age: number | null;
  number: number | null;
  photo_url: string | null;
  sofascore_id: number | null;
}

// ─── Position mapping ─────────────────────────────────────────────────────────

const SOFASCORE_TO_GROUP: Record<string, string> = {
  G: 'GK', D: 'DEF', M: 'MID', F: 'ATK',
};

const GROUP_DEFAULT_POSITION: Record<string, string> = {
  GK: 'GK', DEF: 'CB', MID: 'CM', ATK: 'ST',
};

function sofascorePositionToInternal(code: string): { group: string; defaultPos: string } {
  const group = SOFASCORE_TO_GROUP[code?.toUpperCase()] ?? 'MID';
  return { group, defaultPos: GROUP_DEFAULT_POSITION[group] ?? 'CM' };
}

// ─── Stat key mapping ─────────────────────────────────────────────────────────

type StatKey = keyof PlayerMatchStat;

const STAT_FIELD_MAP: Record<string, StatKey> = {
  minutesPlayed:              'minutes_played',
  goalAssist:                 'assists',
  totalShots:                 'shots',
  onTargetScoringAttempt:     'shots_on_target',
  expectedGoals:              'xg',
  expectedAssists:            'xa',
  keyPass:                    'key_passes',
  totalPass:                  'passes',
  accuratePass:               'accurate_passes',
  accurateLongBalls:          'accurate_long_balls',
  saves:                      'saves',
  punches:                    'punches',
  goalsPrevented:             'goals_prevented',
  bigSaves:                   'big_saves',
  savedShotsFromInsideTheBox: 'saves',
  goodHighClaim:              'saves',
  totalTackle:                'tackles',
  wonTackle:                  'tackles',
  interceptionWon:            'interceptions',
  totalClearance:             'clearances',
  possessionLostCtrl:         'ball_losses',
  fouls:                      'fouls_committed',
  wasFouled:                  'fouls_suffered',
  wonContest:                 'dribbles_won',
  totalContest:               'dribbles',
  totalOffside:               'offsides',
  bigChanceCreated:           'big_chances',
  bigChanceMissed:            'big_chances_missed',
  bigChancesScored:           'big_chances_scored',
  accurateCross:              'accurate_crosses',
  goalsConceded:              'goals_conceded',
  touchesInBox:               'touches_in_box',
  duelWon:                    'duels_won',
  goals:                      'goals',
  scoredGoals:                'goals',
  goalScored:                 'goals',
};

const HIGH_PRIORITY_TARGETS: Set<StatKey> = new Set(['saves', 'tackles']);
const EXCLUDED_STAT_KEYS = new Set(['statisticsType', 'ratingVersions']);

// ─── NDJSON parser ────────────────────────────────────────────────────────────

function parseMultipleJsonObjects(text: string): unknown[] {
  const trimmed = text.trim();

  if (trimmed.startsWith('[')) {
    try {
      const arr = JSON.parse(trimmed);
      if (Array.isArray(arr)) return arr;
    } catch { /* fall through */ }
  }

  const results: unknown[] = [];
  let depth = 0, start = -1;
  let inString = false, escaped = false;

  for (let i = 0; i < trimmed.length; i++) {
    const c = trimmed[i];
    if (escaped)               { escaped = false; continue; }
    if (c === '\\' && inString){ escaped = true;  continue; }
    if (c === '"')             { inString = !inString; continue; }
    if (inString)              continue;
    if (c === '{') { if (depth === 0) start = i; depth++; }
    else if (c === '}') {
      depth--;
      if (depth === 0 && start !== -1) {
        try { results.push(JSON.parse(trimmed.slice(start, i + 1))); } catch { /* skip */ }
        start = -1;
      }
    }
  }
  return results;
}

function isSofascorePlayerRaw(obj: unknown): obj is SofascorePlayerRaw {
  if (typeof obj !== 'object' || obj === null) return false;
  const o = obj as Record<string, unknown>;
  return (
    typeof o.player === 'object' && o.player !== null &&
    typeof (o.player as Record<string, unknown>).name === 'string' &&
    typeof o.statistics === 'object' && o.statistics !== null
  );
}

// ─── Name normalization ───────────────────────────────────────────────────────

export function normalizeName(s: string): string {
  if (typeof s !== 'string') return '';
  return s
    .normalize('NFD')
    .replace(/\p{Mn}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9 ]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

// Usada para JOGADORES (times usam a versão estrita, teamNamesMatch, logo abaixo). Não tem mais
// a antiga regra de "uma palavra em comum com mais de 3 letras" — ela fazia sobrenomes comuns
// colidirem entre jogadores DIFERENTES (ex.: "Callum Wilson" casava com "Wilson Isidor", um
// atacante completamente diferente, só por compartilharem a palavra "wilson"), fundindo
// silenciosamente a identidade de dois jogadores — confirmado em produção. A checagem de
// substring que sobrou ainda cobre o caso legítimo de busca por sobrenome isolado (uma string
// inteiramente contida na outra), sem o falso positivo de "uma palavra qualquer em comum".
export function namesMatch(a: string, b: string): boolean {
  const na = normalizeName(a);
  const nb = normalizeName(b);
  if (!na || !nb) return false;
  if (na === nb) return true;
  if (na.includes(nb) || nb.includes(na)) return true;
  return false;
}

// Comparação estrita (só igualdade exata após normalizar acentos/caixa/pontuação) — usada só
// para TIMES (ver findTeamInRegistry em sofascoreImportOrchestrator.ts e
// scraper/sync/matchSync.js), nunca para jogadores. `namesMatch` (acima) é tolerante demais
// pra nomes de time: a regra de "uma palavra em comum com mais de 3 letras" faz "West Ham
// United" e "Manchester United" colidirem (ambos têm "united"), e a checagem de substring faz
// "Leeds" e "Leeds United" colidirem — confirmado em produção causando um time (e o elenco
// inteiro dos jogadores daquela partida) sendo silenciosamente atribuído ao time ERRADO. Nomes
// de clube têm bem menos variação legítima de escrita que nomes de jogador, então exigir
// igualdade exata (que ainda tolera acento/caixa/pontuação via normalizeName) é seguro e não
// tem os falsos positivos do fuzzy match.
export function teamNamesMatch(a: string, b: string): boolean {
  const na = normalizeName(a);
  const nb = normalizeName(b);
  return na !== '' && na === nb;
}

// Resolves a raw entry's `team` (either a side string from the CDP scraper or
// full Sofascore team metadata) to the concrete home/away side, using the
// match's own team names as the source of truth.
export function resolveTeamSide(
  team: SofascoreTeamRaw | 'home' | 'away',
  homeTeamName: string,
  awayTeamName: string,
): 'home' | 'away' {
  if (team === 'home' || team === 'away') return team;
  if (namesMatch(team.name, awayTeamName)) return 'away';
  if (!namesMatch(team.name, homeTeamName)) {
    const normTeam = normalizeName(team.name);
    if (normalizeName(awayTeamName).split(' ').some(p => normTeam.includes(p) && p.length > 3))
      return 'away';
  }
  return 'home';
}

// Same resolution, but returns the display name to use for the team.
export function resolveTeamName(
  team: SofascoreTeamRaw | 'home' | 'away',
  homeTeamName: string,
  awayTeamName: string,
): string {
  if (team === 'home') return homeTeamName;
  if (team === 'away') return awayTeamName;
  return team.name;
}

// ─── Player matching ──────────────────────────────────────────────────────────

function findExistingPlayerIndex(
  fullName: string,
  shortName: string | undefined,
  existing: PlayerMatchStat[],
): number {
  for (let i = 0; i < existing.length; i++) {
    if (namesMatch(existing[i].player_name, fullName)) return i;
    if (shortName && namesMatch(existing[i].player_name, shortName)) return i;
  }
  return -1;
}

// ─── Age computation ──────────────────────────────────────────────────────────

function computeAge(birthTimestamp: number): number {
  const birth = new Date(birthTimestamp * 1000);
  const now = new Date();
  let age = now.getFullYear() - birth.getFullYear();
  if (
    now.getMonth() < birth.getMonth() ||
    (now.getMonth() === birth.getMonth() && now.getDate() < birth.getDate())
  ) age--;
  return age;
}

// ─── Registry entry builders ──────────────────────────────────────────────────

export function buildTeamRegistryEntry(t: SofascoreTeamRaw): NewTeamData {
  const foundedYear = t.foundationDateTimestamp
    ? new Date(t.foundationDateTimestamp * 1000).getFullYear()
    : null;

  const colors = [t.primaryUniformColor, t.secondaryUniformColor]
    .filter(Boolean)
    .join(' / ');

  return {
    name: t.name,
    short_name: t.shortName ?? t.nameCode ?? '',
    country: t.country?.name ?? '',
    logo_url: t.logo ?? null,
    history: '',
    founded_year: foundedYear,
    stadium: '',
    colors,
    sofascore_id: t.id ?? null,
  };
}

// A Sofascore não embute uma URL de foto no JSON de escalação (diferente de time, que já vem
// com `logo` direto — ver SofascoreTeamRaw.logo/buildTeamRegistryEntry) — fotos de jogador são
// servidas por um endpoint de imagem dedicado, indexado pelo id numérico do jogador na
// Sofascore. Como já guardamos esse id (`sofascore_id`, migration 20260711000000), dá pra montar
// essa URL sem precisar de dado extra.
//
// IMPORTANTE: essa URL é bloqueada para requisições que não vêm de um navegador real navegando o
// próprio site da Sofascore (confirmado em produção — mesmo bloqueio de sempre pra chamadas
// diretas à API) — NÃO usar isso como `photo_url` direto (hotlink quebrado, a foto nunca carrega
// no navegador do visitante). Serve só como URL de ORIGEM pro scraper baixar a imagem via sessão
// de navegador de verdade e re-hospedar no Supabase Storage — ver scraper/sync/playerPhotos.js.
export function sofascorePlayerPhotoUrl(sofascoreId: number | null | undefined): string | null {
  return sofascoreId != null ? `https://api.sofascore.com/api/v1/player/${sofascoreId}/image` : null;
}

export function buildPlayerEntryFromRaw(
  entry: SofascorePlayerRaw,
  teamId: string | null,
): NewPlayerData {
  const sofaPos = entry.position ?? entry.player.position ?? 'M';
  const { defaultPos } = sofascorePositionToInternal(sofaPos);

  const jerseyNum = entry.player.jerseyNumber;
  const jerseyNumber = jerseyNum != null ? parseInt(String(jerseyNum), 10) : null;

  const age = entry.player.dateOfBirthTimestamp
    ? computeAge(entry.player.dateOfBirthTimestamp)
    : null;

  return {
    name: entry.player.name,
    team_id: teamId,
    position: defaultPos,
    nationality: entry.player.country?.name
      ?? (typeof entry.team === 'string' ? undefined : entry.team.country?.name)
      ?? '',
    age,
    number: isNaN(jerseyNumber ?? NaN) ? null : jerseyNumber,
    // Não usar sofascorePlayerPhotoUrl() aqui — ver o comentário na função. photo_url fica null
    // na criação; o backfill de fotos (scraper/sync/playerPhotos.js) preenche depois, baixando
    // de verdade e re-hospedando no Supabase Storage.
    photo_url: null,
    sofascore_id: entry.player.id ?? null,
  };
}

// ─── Stat extraction ──────────────────────────────────────────────────────────

/**
 * Arredonda pra N casas decimais — a Sofascore às vezes manda valores com
 * precisão de ponto flutuante bem maior do que qualquer stat de verdade
 * precisa (ex.: `goals_prevented: 0.20730000000000004`, artefato clássico
 * de aritmética float). Sem isso, o Django REJEITA o registro inteiro
 * (400: "não haja mais de N casas decimais"/"não haja mais de N dígitos no
 * total" — `DecimalField` valida a string recebida, não um valor
 * arredondado) — e como jogadores são gravados em lote (`Promise.all`, ver
 * `sync/matchWrites.js#replacePlayerMatchStats`), UM registro assim
 * derrubava a coleta INTEIRA da escalação da partida, não só aquele
 * jogador (causa raiz de partidas aparecerem com zero jogadores no banco
 * apesar de capturadas corretamente).
 */
function roundTo(val: number, decimals: number): number {
  const fator = 10 ** decimals;
  return Math.round(val * fator) / fator;
}

interface ExtractedStats { stats: Partial<PlayerMatchStat>; extra: Record<string, number>; }

function extractStats(raw: SofascorePlayerRaw): ExtractedStats {
  const stats: Partial<PlayerMatchStat> = {};
  const extra: Record<string, number> = {};
  const rawStats = raw.statistics;

  const ratingVersions = rawStats.ratingVersions as Record<string, number> | undefined;
  const rating =
    ratingVersions?.original ??
    (typeof rawStats.rating === 'number' ? rawStats.rating : undefined);
  // `PlayerMatchStat.rating` é `DecimalField(max_digits=3, decimal_places=1)` — só ele usa 1
  // casa (os demais campos decimais do model usam 2, ver `roundTo` na chamada abaixo).
  if (rating !== undefined) stats.rating = roundTo(rating, 1);

  const alreadySet = new Set<StatKey>();
  for (const [sofaKey, statKey] of Object.entries(STAT_FIELD_MAP)) {
    if (EXCLUDED_STAT_KEYS.has(sofaKey)) continue;
    const val = rawStats[sofaKey];
    if (typeof val !== 'number') continue;
    if (HIGH_PRIORITY_TARGETS.has(statKey) && alreadySet.has(statKey)) continue;
    // Campos de contagem (gols, finalizações...) já vêm inteiros da fonte — arredondar pra 2
    // casas não muda o valor. Só os decimais (xg, xa, pass_accuracy, goals_prevented...)
    // realmente precisam disso, pra bater com `decimal_places=2` do model (ver docstring de
    // `roundTo`).
    (stats as Record<string, number>)[statKey as string] = roundTo(val, 2);
    alreadySet.add(statKey);
  }

  const duelWon  = typeof rawStats.duelWon  === 'number' ? rawStats.duelWon  : 0;
  const duelLost = typeof rawStats.duelLost === 'number' ? rawStats.duelLost : 0;
  if (duelWon + duelLost > 0)
    stats.duels_won_pct = Math.round((duelWon / (duelWon + duelLost)) * 100);

  const aerialWon  = typeof rawStats.aerialWon  === 'number' ? rawStats.aerialWon  : 0;
  const aerialLost = typeof rawStats.aerialLost === 'number' ? rawStats.aerialLost : 0;
  if (aerialWon + aerialLost > 0)
    stats.aerial_duels_won_pct = Math.round((aerialWon / (aerialWon + aerialLost)) * 100);

  const allMappedKeys = new Set([...Object.keys(STAT_FIELD_MAP), 'rating']);
  for (const [key, val] of Object.entries(rawStats)) {
    if (EXCLUDED_STAT_KEYS.has(key)) continue;
    if (allMappedKeys.has(key)) continue;
    if (['duelLost', 'aerialWon', 'aerialLost'].includes(key)) continue;
    if (typeof val !== 'number') continue;
    extra[key] = val;
  }

  return { stats, extra };
}

function mergeNewStats(acc: Map<string, Set<string>>, keys: string[], pos: string) {
  for (const k of keys) {
    if (!acc.has(k)) acc.set(k, new Set());
    acc.get(k)!.add(pos);
  }
}

// ─── Public: parse raw entries ────────────────────────────────────────────────
// Returns the filtered list of valid Sofascore player objects from raw text.
// Used by the orchestrator to inspect teams before running the full import.

export function parseRawEntries(text: string): SofascorePlayerRaw[] {
  return parseMultipleJsonObjects(text).filter(isSofascorePlayerRaw);
}

// ─── Public: validate ─────────────────────────────────────────────────────────

export function validatePlayerJson(text: string): PlayerJsonValidation {
  const trimmed = text.trim();
  const lineCount = trimmed === '' ? 0 : trimmed.split('\n').length;

  if (!trimmed)
    return { valid: false, errorCode: 'EMPTY', errorMessage: 'O campo está vazio.', playerCount: 0, lineCount: 0 };

  const parsed = parseMultipleJsonObjects(trimmed);
  if (parsed.length === 0)
    return {
      valid: false, errorCode: 'INVALID_JSON',
      errorMessage: 'Nenhum objeto JSON encontrado. Verifique se o conteúdo foi colado corretamente.',
      playerCount: 0, lineCount,
    };

  const valid = parsed.filter(isSofascorePlayerRaw);
  if (valid.length === 0)
    return {
      valid: false, errorCode: 'WRONG_STRUCTURE',
      errorMessage: `${parsed.length} objeto(s) encontrado(s), mas nenhum tem a estrutura de jogador esperada (player + statistics).`,
      playerCount: 0, lineCount,
    };

  return { valid: true, playerCount: valid.length, lineCount };
}

// ─── Public: import ───────────────────────────────────────────────────────────

export function importPlayerJson(
  text: string,
  existing: PlayerMatchStat[],
  matchId: string,
  homeTeamName: string,
  awayTeamName: string,
): PlayerJsonImportResult {
  const raw = parseRawEntries(text);
  const records: PlayerImportRecord[] = [];
  const newStatsAcc = new Map<string, Set<string>>();
  let totalStatsImported = 0;

  for (const entry of raw) {
    const fullName  = entry.player.name;
    const shortName = entry.player.shortName;
    const sofaPos   = entry.position ?? entry.player.position ?? 'M';
    const { group: posGroup, defaultPos } = sofascorePositionToInternal(sofaPos);
    const teamSide  = resolveTeamSide(entry.team, homeTeamName, awayTeamName);
    const teamName  = resolveTeamName(entry.team, homeTeamName, awayTeamName);

    const matchedIdx     = findExistingPlayerIndex(fullName, shortName, existing);
    const existingPlayer = matchedIdx >= 0 ? existing[matchedIdx] : null;
    const position       = existingPlayer?.position ?? defaultPos;
    const { stats, extra } = extractStats(entry);

    const jerseyNum = entry.player.jerseyNumber;
    const jerseyNumber = jerseyNum != null ? parseInt(String(jerseyNum), 10) : null;

    // Sofascore manda `substitute`/`captain` por jogador no próprio endpoint de lineups — nunca
    // eram lidos aqui, então TODA linha ficava sem is_starter/is_captain no insert, caindo no
    // default da coluna (is_starter DEFAULT TRUE — ver migration 20260627000001) pra QUALQUER
    // jogador, banco incluso. Resultado visto em produção: escalação inteira (titulares +
    // reservas) aparecendo em campo, sem separação de banco nenhuma.
    const importedStats: Partial<PlayerMatchStat> = {
      ...stats,
      match_id: matchId,
      player_name: fullName,
      position,
      jersey_number: isNaN(jerseyNumber ?? NaN) ? null : jerseyNumber,
      team: teamSide,
      team_name: teamName,
      extra_stats: Object.keys(extra).length > 0 ? extra : null,
      is_starter: entry.substitute !== true,
      is_captain: entry.captain === true,
    };

    mergeNewStats(newStatsAcc, Object.keys(extra), posGroup);
    totalStatsImported += Object.keys(stats).length + Object.keys(extra).length;

    records.push({
      importedStats, extraStats: extra,
      sofascoreName: fullName,
      sofascoreShortName: shortName ?? '',
      sofascorePosition: sofaPos,
      teamName,
      matchedExistingIndex: matchedIdx >= 0 ? matchedIdx : null,
      rawPlayerData: entry,
    });
  }

  const newStats = Array.from(newStatsAcc.entries()).map(([key, positions]) => ({
    key, positions: Array.from(positions),
  }));

  return {
    records,
    playersMatched:     records.filter(r => r.matchedExistingIndex !== null).length,
    playersNotFound:    records.filter(r => r.matchedExistingIndex === null).length,
    totalStatsImported,
    newStats,
  };
}

// ─── Public: apply ────────────────────────────────────────────────────────────

export function applyImportResult(
  result: PlayerJsonImportResult,
  existing: PlayerMatchStat[],
): PlayerMatchStat[] {
  const updated = [...existing];

  for (const rec of result.records) {
    if (rec.matchedExistingIndex !== null) {
      const prev = updated[rec.matchedExistingIndex];
      updated[rec.matchedExistingIndex] = {
        ...prev, ...rec.importedStats,
        player_name: prev.player_name,
        team:        prev.team,
        team_name:   prev.team_name,
        position:    prev.position || rec.importedStats.position || 'CM',
        extra_stats: { ...(prev.extra_stats ?? {}), ...(rec.importedStats.extra_stats ?? {}) },
      };
    } else {
      updated.push({
        ...EMPTY_PLAYER_STAT,
        match_id:  rec.importedStats.match_id  ?? '',
        team:      rec.importedStats.team      ?? 'home',
        team_name: rec.importedStats.team_name ?? '',
        ...rec.importedStats,
      });
    }
  }

  return updated;
}
