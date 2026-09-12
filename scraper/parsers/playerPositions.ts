import { PlayerMatchStat } from './matchService';

export interface Position {
  value: string;
  label: string;
  group: 'GK' | 'DEF' | 'LAT' | 'MID' | 'CAM' | 'ATK';
  color: string;
}

export const POSITIONS: Position[] = [
  { value: 'GK',  label: 'Goleiro',         group: 'GK',  color: 'bg-yellow-100 text-yellow-800 border-yellow-300' },
  { value: 'CB',  label: 'Zagueiro',        group: 'DEF', color: 'bg-blue-100 text-blue-800 border-blue-300' },
  { value: 'LB',  label: 'Lateral Esq.',    group: 'LAT', color: 'bg-sky-100 text-sky-800 border-sky-300' },
  { value: 'RB',  label: 'Lateral Dir.',    group: 'LAT', color: 'bg-sky-100 text-sky-800 border-sky-300' },
  { value: 'CDM', label: 'Volante',         group: 'MID', color: 'bg-emerald-100 text-emerald-800 border-emerald-300' },
  { value: 'CM',  label: 'Meio-campo',      group: 'MID', color: 'bg-emerald-100 text-emerald-800 border-emerald-300' },
  { value: 'CAM', label: 'Meia-atac.',      group: 'CAM', color: 'bg-teal-100 text-teal-800 border-teal-300' },
  { value: 'LW',  label: 'Ponta Esq.',      group: 'ATK', color: 'bg-orange-100 text-orange-800 border-orange-300' },
  { value: 'RW',  label: 'Ponta Dir.',      group: 'ATK', color: 'bg-orange-100 text-orange-800 border-orange-300' },
  { value: 'CF',  label: 'Centroavante',    group: 'ATK', color: 'bg-red-100 text-red-800 border-red-300' },
  { value: 'ST',  label: 'Atacante',        group: 'ATK', color: 'bg-red-100 text-red-800 border-red-300' },
];

export interface StatFieldDef {
  key: keyof PlayerMatchStat;
  label: string;
  step?: number;
  unit?: string;
}

// Stats shown for each position group
// Common stats (always shown) are separate
export const POSITION_STATS: Record<string, StatFieldDef[]> = {
  GK: [
    { key: 'saves',              label: 'Defesas',            step: 1 },
    { key: 'big_saves',          label: 'Grandes Defesas',    step: 1 },
    { key: 'goals_conceded',     label: 'Gols Sofridos',      step: 1 },
    { key: 'goals_prevented',    label: 'Gols Evitados',      step: 0.01 },
    { key: 'accurate_passes',    label: 'Passes Certos',      step: 1 },
    { key: 'accurate_long_balls',label: 'Bolas Longas Certas',step: 1 },
    { key: 'punches',            label: 'Saídas / Socos',     step: 1 },
  ],
  DEF: [
    { key: 'tackles',            label: 'Desarmes',           step: 1 },
    { key: 'interceptions',      label: 'Interceptações',     step: 1 },
    { key: 'clearances',         label: 'Cortes',             step: 1 },
    { key: 'duels_won_pct',      label: 'Duelos Ganhos',      step: 0.1, unit: '%' },
    { key: 'aerial_duels_won_pct',label: 'Duelos Aéreos',     step: 0.1, unit: '%' },
    { key: 'accurate_passes',    label: 'Passes Certos',      step: 1 },
    { key: 'accurate_long_balls',label: 'Bolas Longas Certas',step: 1 },
    { key: 'ball_losses',        label: 'Perdas de Bola',     step: 1 },
    { key: 'fouls_committed',    label: 'Faltas Cometidas',   step: 1 },
  ],
  LAT: [
    { key: 'tackles',            label: 'Desarmes',           step: 1 },
    { key: 'interceptions',      label: 'Interceptações',     step: 1 },
    { key: 'clearances',         label: 'Cortes',             step: 1 },
    { key: 'duels_won_pct',      label: 'Duelos Ganhos',      step: 0.1, unit: '%' },
    { key: 'aerial_duels_won_pct',label: 'Duelos Aéreos',     step: 0.1, unit: '%' },
    { key: 'accurate_passes',    label: 'Passes Certos',      step: 1 },
    { key: 'accurate_long_balls',label: 'Bolas Longas Certas',step: 1 },
    { key: 'ball_losses',        label: 'Perdas de Bola',     step: 1 },
    { key: 'fouls_committed',    label: 'Faltas Cometidas',   step: 1 },
    { key: 'accurate_crosses',   label: 'Cruzamentos Certos', step: 1 },
    { key: 'key_passes',         label: 'Passes-chave',       step: 1 },
  ],
  MID: [
    { key: 'accurate_passes',    label: 'Passes Certos',      step: 1 },
    { key: 'key_passes',         label: 'Passes-chave',       step: 1 },
    { key: 'xa',                 label: 'xA',                 step: 0.01 },
    { key: 'passes_final_third', label: 'Passes Terço Final', step: 1 },
    { key: 'tackles',            label: 'Desarmes',           step: 1 },
    { key: 'interceptions',      label: 'Interceptações',     step: 1 },
    { key: 'duels_won_pct',      label: 'Duelos Ganhos',      step: 0.1, unit: '%' },
    { key: 'ball_losses',        label: 'Perdas de Bola',     step: 1 },
    { key: 'fouls_suffered',     label: 'Faltas Sofridas',    step: 1 },
  ],
  CAM: [
    { key: 'accurate_passes',    label: 'Passes Certos',      step: 1 },
    { key: 'key_passes',         label: 'Passes-chave',       step: 1 },
    { key: 'xa',                 label: 'xA',                 step: 0.01 },
    { key: 'passes_final_third', label: 'Passes Terço Final', step: 1 },
    { key: 'tackles',            label: 'Desarmes',           step: 1 },
    { key: 'duels_won_pct',      label: 'Duelos Ganhos',      step: 0.1, unit: '%' },
    { key: 'ball_losses',        label: 'Perdas de Bola',     step: 1 },
    { key: 'fouls_suffered',     label: 'Faltas Sofridas',    step: 1 },
    { key: 'dribbles_won',       label: 'Dribles Certos',     step: 1 },
  ],
  ATK: [
    { key: 'goals',              label: 'Gols',               step: 1 },
    { key: 'assists',            label: 'Assistências',       step: 1 },
    { key: 'xg',                 label: 'xG',                 step: 0.01 },
    { key: 'xa',                 label: 'xA',                 step: 0.01 },
    { key: 'shots',              label: 'Finalizações',       step: 1 },
    { key: 'shots_on_target',    label: 'Finalizações no Gol',step: 1 },
    { key: 'big_chances',        label: 'Grandes Chances',    step: 1 },
    { key: 'big_chances_scored', label: 'G.C. Marcadas',      step: 1 },
    { key: 'big_chances_missed', label: 'G.C. Perdidas',      step: 1 },
    { key: 'touches_in_box',     label: 'Toques na Área',     step: 1 },
    { key: 'dribbles_won',       label: 'Dribles Certos',     step: 1 },
    { key: 'offsides',           label: 'Impedimentos',       step: 1 },
  ],
};

export function getPositionGroup(posValue: string): string {
  return POSITIONS.find(p => p.value === posValue)?.group ?? 'MID';
}

export function getPositionColor(posValue: string): string {
  return POSITIONS.find(p => p.value === posValue)?.color ?? 'bg-stone-100 text-stone-700 border-stone-300';
}

export function getPositionLabel(posValue: string): string {
  return POSITIONS.find(p => p.value === posValue)?.label ?? posValue;
}

export const EMPTY_PLAYER_STAT: Omit<PlayerMatchStat, 'match_id'> = {
  player_name: '',
  position: 'CM',
  jersey_number: null,
  team: 'home',
  team_name: '',
  minutes_played: 90,
  rating: 0,
  is_starter: true,
  is_captain: false,
  yellow_cards: 0,
  red_cards: 0,
  goals: 0,
  assists: 0,
  shots: 0,
  shots_on_target: 0,
  xg: 0,
  xa: 0,
  key_passes: 0,
  passes: 0,
  dribbles: 0,
  dribbles_won: 0,
  duels_won: 0,
  saves: 0,
  goals_conceded: 0,
  goals_prevented: 0,
  big_saves: 0,
  accurate_passes: 0,
  accurate_long_balls: 0,
  punches: 0,
  tackles: 0,
  interceptions: 0,
  clearances: 0,
  duels_won_pct: 0,
  aerial_duels_won_pct: 0,
  ball_losses: 0,
  fouls_committed: 0,
  fouls_suffered: 0,
  accurate_crosses: 0,
  passes_final_third: 0,
  big_chances: 0,
  big_chances_scored: 0,
  big_chances_missed: 0,
  touches_in_box: 0,
  offsides: 0,
  extra_stats: null,
};
