// Parses and maps Sofascore statistics JSON (copied from the Network tab of DevTools)
// into the internal EntreOdds StatBlock / Match top-level formats.
//
// How to obtain the JSON:
//   F12 → Network → open a Sofascore match → filter "statistics"
//   → click GET /api/v1/event/{id}/statistics → Response tab → copy all

import type { StatBlock } from './matchService';

// ─── Sofascore JSON types ─────────────────────────────────────────────────────

interface SofascoreStatItem {
  name: string;
  home?: string;
  away?: string;
  homeValue?: number | null;
  awayValue?: number | null;
  key?: string;
}

interface SofascoreGroup {
  groupName: string;
  statisticsItems: SofascoreStatItem[];
}

interface SofascorePeriodData {
  period: 'ALL' | '1ST' | '2ND' | string;
  groups: SofascoreGroup[];
}

interface SofascoreResponse {
  statistics: SofascorePeriodData[];
}

// ─── Public output types ──────────────────────────────────────────────────────

export type SofascoreJsonErrorCode =
  | 'EMPTY'
  | 'INVALID_JSON'
  | 'MISSING_STATISTICS'
  | 'WRONG_STRUCTURE';

export interface SofascoreJsonValidation {
  valid: boolean;
  errorCode?: SofascoreJsonErrorCode;
  errorMessage?: string;
  parsed?: SofascoreResponse;
  lineCount: number;
  periodCount: number;
  totalStatCount: number;
}

// Top-level match fields that are NOT part of StatBlock (summary columns on Match)
export interface MatchTopLevelStats {
  home_possession: number;
  away_possession: number;
  home_shots: number;
  away_shots: number;
  home_shots_on_target: number;
  away_shots_on_target: number;
  home_xg: number;
  away_xg: number;
  home_corners: number;
  away_corners: number;
  home_fouls: number;
  away_fouls: number;
  home_yellow_cards: number;
  away_yellow_cards: number;
  home_red_cards: number;
  away_red_cards: number;
  home_passes: number;
  away_passes: number;
}

export interface SofascoreImportResult {
  total: Partial<StatBlock>;
  firstHalf: Partial<StatBlock>;
  secondHalf: Partial<StatBlock>;
  // Top-level match fields derived from the ALL period
  matchFields: Partial<MatchTopLevelStats>;
  // Sofascore stat names that were successfully mapped
  imported: string[];
  // Sofascore stat names that have no mapping in EntreOdds
  unmapped: string[];
  periodsFound: ('total' | 'first_half' | 'second_half')[];
}

// ─── StatBlock mapping ────────────────────────────────────────────────────────
// Sofascore stat name (case-sensitive first, case-insensitive fallback) →
// pair of StatBlock keys.

type StatPair = { home: keyof StatBlock; away: keyof StatBlock };

const STAT_MAPPING: Record<string, StatPair> = {
  // Posse & criação
  'Ball possession':           { home: 'possession_home',          away: 'possession_away' },
  'Expected goals':            { home: 'xg_home',                  away: 'xg_away' },
  'Big chances':               { home: 'big_chances_home',         away: 'big_chances_away' },
  'Big chance created':        { home: 'big_chances_home',         away: 'big_chances_away' },
  'Big chances scored':        { home: 'big_chances_scored_home',  away: 'big_chances_scored_away' },
  'Big chance missed':         { home: 'big_chances_missed_home',  away: 'big_chances_missed_away' },
  'Big chances missed':        { home: 'big_chances_missed_home',  away: 'big_chances_missed_away' },

  // Finalizações
  'Total shots':               { home: 'shots_home',               away: 'shots_away' },
  'Shots on target':           { home: 'shots_on_target_home',     away: 'shots_on_target_away' },
  'Shots on Target':           { home: 'shots_on_target_home',     away: 'shots_on_target_away' },
  'Shots off target':          { home: 'shots_off_target_home',    away: 'shots_off_target_away' },
  'Blocked shots':             { home: 'shots_saved_home',         away: 'shots_saved_away' },
  'Hit woodwork':              { home: 'shots_on_post_home',       away: 'shots_on_post_away' },
  'Shots inside box':          { home: 'shots_inside_box_home',    away: 'shots_inside_box_away' },
  'Shots outside box':         { home: 'shots_outside_box_home',   away: 'shots_outside_box_away' },

  // Set pieces & disciplina
  'Corner kicks':              { home: 'corners_home',             away: 'corners_away' },
  'Offsides':                  { home: 'offsides_home',            away: 'offsides_away' },
  'Yellow cards':              { home: 'yellow_cards_home',        away: 'yellow_cards_away' },
  'Red cards':                 { home: 'red_cards_home',           away: 'red_cards_away' },
  'Fouls':                     { home: 'fouls_home',               away: 'fouls_away' },
  'Free kicks':                { home: 'free_kicks_home',          away: 'free_kicks_away' },
  'Throw-ins':                 { home: 'throw_ins_home',           away: 'throw_ins_away' },
  'Goal kicks':                { home: 'goal_kicks_home',          away: 'goal_kicks_away' },

  // Passes
  'Passes':                    { home: 'passes_home',              away: 'passes_away' },
  'Accurate passes':           { home: 'accurate_passes_home',     away: 'accurate_passes_away' },
  'Long balls':                { home: 'long_balls_home',          away: 'long_balls_away' },
  'Accurate long balls':       { home: 'long_balls_home',          away: 'long_balls_away' },
  'Crosses':                   { home: 'crosses_home',             away: 'crosses_away' },
  'Through balls':             { home: 'through_balls_home',       away: 'through_balls_away' },
  'Final third entries':       { home: 'entries_final_third_home', away: 'entries_final_third_away' },
  'Passes into final third':   { home: 'passes_final_third_home',  away: 'passes_final_third_away' },

  // Ataque / posicionamento
  'Touches in opposition box': { home: 'touches_in_box_home',      away: 'touches_in_box_away' },
  'Fouls in final third':      { home: 'fouls_final_third_home',   away: 'fouls_final_third_away' },

  // Duelos
  'Duels':                     { home: 'duels_home',               away: 'duels_away' },
  'Ground duels':              { home: 'ground_duels_home',        away: 'ground_duels_away' },
  'Aerial duels':              { home: 'aerial_duels_home',        away: 'aerial_duels_away' },
  'Dribbles':                  { home: 'dribbles_home',            away: 'dribbles_away' },
  'Dribble attempts':          { home: 'dribbles_home',            away: 'dribbles_away' },
  'Successful dribbles':       { home: 'dribbles_home',            away: 'dribbles_away' },
  'Ball lost':                 { home: 'ball_losses_home',         away: 'ball_losses_away' },

  // Defesa
  'Tackles':                   { home: 'tackles_home',             away: 'tackles_away' },
  'Total tackles':             { home: 'total_tackles_home',       away: 'total_tackles_away' },
  'Tackles won':               { home: 'tackles_won_home',         away: 'tackles_won_away' },
  'Interceptions':             { home: 'interceptions_home',       away: 'interceptions_away' },
  'Ball recoveries':           { home: 'ball_recoveries_home',     away: 'ball_recoveries_away' },
  'Clearances':                { home: 'clearances_home',          away: 'clearances_away' },

  // Goleiro
  'Goalkeeper saves':          { home: 'gk_saves_home',            away: 'gk_saves_away' },
  'Saves':                     { home: 'gk_saves_home',            away: 'gk_saves_away' },
  'Big saves':                 { home: 'big_saves_home',           away: 'big_saves_away' },
  'Goals prevented':           { home: 'goals_prevented_home',     away: 'goals_prevented_away' },
};

// Case-insensitive fallback lookup
const STAT_MAPPING_LOWER: Record<string, StatPair> = Object.fromEntries(
  Object.entries(STAT_MAPPING).map(([k, v]) => [k.toLowerCase(), v]),
);

function findStatPair(name: string): StatPair | null {
  return STAT_MAPPING[name] ?? STAT_MAPPING_LOWER[name.toLowerCase()] ?? null;
}

// ─── Top-level Match fields from the ALL period ───────────────────────────────

type TopPair = { home: keyof MatchTopLevelStats; away: keyof MatchTopLevelStats };

const TOP_LEVEL_MAPPING: Record<string, TopPair> = {
  'Ball possession': { home: 'home_possession',     away: 'away_possession' },
  'Total shots':     { home: 'home_shots',           away: 'away_shots' },
  'Shots on target': { home: 'home_shots_on_target', away: 'away_shots_on_target' },
  'Shots on Target': { home: 'home_shots_on_target', away: 'away_shots_on_target' },
  'Expected goals':  { home: 'home_xg',             away: 'away_xg' },
  'Corner kicks':    { home: 'home_corners',         away: 'away_corners' },
  'Fouls':           { home: 'home_fouls',           away: 'away_fouls' },
  'Yellow cards':    { home: 'home_yellow_cards',    away: 'away_yellow_cards' },
  'Red cards':       { home: 'home_red_cards',       away: 'away_red_cards' },
  'Passes':          { home: 'home_passes',          away: 'away_passes' },
};

// ─── Value extraction ─────────────────────────────────────────────────────────

function extractValues(item: SofascoreStatItem): { home: number | null; away: number | null } {
  // homeValue / awayValue are already numeric (% stripped by Sofascore API)
  if (item.homeValue !== undefined || item.awayValue !== undefined) {
    return {
      home: typeof item.homeValue === 'number' ? item.homeValue : null,
      away: typeof item.awayValue === 'number' ? item.awayValue : null,
    };
  }
  // Fall back to string fields
  const parse = (s?: string | null): number | null => {
    if (s == null) return null;
    const n = parseFloat(String(s).replace('%', '').replace(/,/g, '').trim());
    return isNaN(n) ? null : n;
  };
  return { home: parse(item.home), away: parse(item.away) };
}

// ─── Structure guard ──────────────────────────────────────────────────────────

function isSofascoreShape(obj: unknown): obj is SofascoreResponse {
  if (typeof obj !== 'object' || obj === null) return false;
  const o = obj as Record<string, unknown>;
  if (!Array.isArray(o.statistics)) return false;
  if (o.statistics.length === 0) return true;
  const first = o.statistics[0] as Record<string, unknown>;
  return typeof first.period === 'string' && Array.isArray(first.groups);
}

// ─── Public: validate ─────────────────────────────────────────────────────────

export function validateSofascoreJson(text: string): SofascoreJsonValidation {
  const trimmed = text.trim();
  const lineCount = trimmed === '' ? 0 : trimmed.split('\n').length;

  if (!trimmed) {
    return { valid: false, errorCode: 'EMPTY', errorMessage: 'O campo está vazio.', lineCount: 0, periodCount: 0, totalStatCount: 0 };
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(trimmed);
  } catch (e) {
    const msg = e instanceof SyntaxError ? e.message : 'Erro de sintaxe desconhecido.';
    return { valid: false, errorCode: 'INVALID_JSON', errorMessage: `JSON inválido: ${msg}`, lineCount, periodCount: 0, totalStatCount: 0 };
  }

  if (typeof parsed !== 'object' || parsed === null || !('statistics' in parsed)) {
    return {
      valid: false,
      errorCode: 'MISSING_STATISTICS',
      errorMessage: 'Propriedade "statistics" não encontrada. Verifique se colou a resposta correta.',
      lineCount,
      periodCount: 0,
      totalStatCount: 0,
    };
  }

  if (!isSofascoreShape(parsed)) {
    return {
      valid: false,
      errorCode: 'WRONG_STRUCTURE',
      errorMessage: 'Estrutura incompatível com o Sofascore. Cada período deve ter "period" e "groups".',
      lineCount,
      periodCount: 0,
      totalStatCount: 0,
    };
  }

  const periodCount = parsed.statistics.length;
  const totalStatCount = parsed.statistics.reduce(
    (n, p) => n + p.groups.reduce((m, g) => m + (g.statisticsItems?.length ?? 0), 0),
    0,
  );

  return { valid: true, parsed, lineCount, periodCount, totalStatCount };
}

// ─── Public: import ───────────────────────────────────────────────────────────

export function importSofascoreJson(text: string): SofascoreImportResult {
  const validation = validateSofascoreJson(text);
  if (!validation.valid || !validation.parsed) {
    throw new Error(validation.errorMessage ?? 'JSON inválido.');
  }

  const allImported = new Set<string>();
  const allUnmapped = new Set<string>();
  const periodsFound: SofascoreImportResult['periodsFound'] = [];

  let total: Partial<StatBlock> = {};
  let firstHalf: Partial<StatBlock> = {};
  let secondHalf: Partial<StatBlock> = {};
  let matchFields: Partial<MatchTopLevelStats> = {};

  for (const periodData of validation.parsed.statistics) {
    const block: Partial<StatBlock> = {};
    const topFields: Partial<MatchTopLevelStats> = {};

    for (const group of periodData.groups) {
      for (const item of group.statisticsItems ?? []) {
        const { home, away } = extractValues(item);

        const statPair = findStatPair(item.name);
        if (statPair) {
          if (home !== null) (block as Record<string, number | null>)[statPair.home as string] = home;
          if (away !== null) (block as Record<string, number | null>)[statPair.away as string] = away;
          if (!allImported.has(item.name)) allImported.add(item.name);
        } else {
          if (!allUnmapped.has(item.name)) allUnmapped.add(item.name);
        }

        // Top-level fields only from the ALL period
        if (periodData.period === 'ALL') {
          const topPair = TOP_LEVEL_MAPPING[item.name];
          if (topPair && home !== null && away !== null) {
            (topFields as Record<string, number>)[topPair.home as string] = home;
            (topFields as Record<string, number>)[topPair.away as string] = away;
          }
        }
      }
    }

    if (periodData.period === 'ALL') {
      // Sofascore nem sempre manda "Total shots" pronto (ex.: Série D só manda o detalhamento
      // "Shots on target" / "Shots off target"). Quando falta, deriva pela soma do detalhamento
      // em vez de deixar 0 — o dado existe, só não vem consolidado.
      const deriveTotalShots = (side: 'home' | 'away') => {
        const onTarget = (block as Record<string, number | undefined>)[`shots_on_target_${side}`];
        const offTarget = (block as Record<string, number | undefined>)[`shots_off_target_${side}`];
        const blocked = (block as Record<string, number | undefined>)[`shots_saved_${side}`] ?? 0;
        if (typeof onTarget === 'number' && typeof offTarget === 'number') {
          return onTarget + offTarget + blocked;
        }
        return null;
      };
      if ((block as Record<string, number | undefined>).shots_home === undefined) {
        const derived = deriveTotalShots('home');
        if (derived !== null) (block as Record<string, number>).shots_home = derived;
      }
      if ((block as Record<string, number | undefined>).shots_away === undefined) {
        const derived = deriveTotalShots('away');
        if (derived !== null) (block as Record<string, number>).shots_away = derived;
      }
      if (topFields.home_shots === undefined && (block as Record<string, number | undefined>).shots_home !== undefined) {
        topFields.home_shots = (block as Record<string, number>).shots_home;
      }
      if (topFields.away_shots === undefined && (block as Record<string, number | undefined>).shots_away !== undefined) {
        topFields.away_shots = (block as Record<string, number>).shots_away;
      }

      total = block;
      matchFields = topFields;
      periodsFound.push('total');
    } else if (periodData.period === '1ST') {
      firstHalf = block;
      periodsFound.push('first_half');
    } else if (periodData.period === '2ND') {
      secondHalf = block;
      periodsFound.push('second_half');
    }
  }

  return {
    total,
    firstHalf,
    secondHalf,
    matchFields,
    imported: Array.from(allImported),
    unmapped: Array.from(allUnmapped),
    periodsFound,
  };
}
