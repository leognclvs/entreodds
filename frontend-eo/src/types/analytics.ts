/** Formas da Central de Análises — espelham os dataclasses de `backend-eo/apps/analytics/`. */

export interface MetricFieldOption {
  key: string;
  label: string;
  category: string;
}

export interface FilterOptions {
  competitions: string[];
  season_names: string[];
  group_names: string[];
  teams: string[];
  referees: string[];
  venues: string[];
  cities: string[];
  coaches: string[];
}

/** Os mesmos nomes de campo aceitos por `dataset.build_filtered_queryset` — todos opcionais. */
export interface AnalyticsFilters {
  competition?: string;
  season_name?: string;
  matchday_min?: number;
  matchday_max?: number;
  group_name?: string;
  team?: string;
  venue_side?: "mandante" | "visitante";
  opponent?: string;
  date_start?: string;
  date_end?: string;
  referee_name?: string;
  venue_name?: string;
  venue_city?: string;
  coach?: string;
  min_odds_home?: number;
  max_odds_home?: number;
  min_odds_draw?: number;
  max_odds_draw?: number;
  min_odds_away?: number;
  max_odds_away?: number;
  last_n_games?: number;
}

export interface LabeledCount {
  label: string;
  value: number;
}

export interface OverviewKpis {
  total_matches: number;
  competitions: number;
  seasons: number;
  teams: number;
  players: number;
  events: number;
  player_stats: number;
  last_sync: string | null;
  avg_sync_gap_hours: number;
}

export interface OverviewData {
  kpis: OverviewKpis;
  matches_by_competition: LabeledCount[];
  matches_by_season: LabeledCount[];
  averages: LabeledCount[];
  btts_percent: number;
  clean_sheets_percent: number;
  over_percentages: LabeledCount[];
  score_distribution: LabeledCount[];
  goals_by_minute_bucket: LabeledCount[];
}

export interface PatternRow {
  label: string;
  value: string;
  sub: string | null;
}

export interface PatternResult {
  key: string;
  title: string;
  description: string;
  rows: PatternRow[];
}

export interface DescriptiveStats {
  count: number;
  sum: number;
  mean: number;
  median: number;
  mode: number | null;
  min: number;
  max: number;
  variance: number;
  std_dev: number;
  coefficient_of_variation: number | null;
  p25: number;
  p75: number;
  p90: number;
}

export interface GroupedMetricRow {
  group: string;
  stats: DescriptiveStats;
}

export interface HistogramBucket {
  label: string;
  value: number;
  range_start: number;
  range_end: number;
}

export interface BoxPlotGroup {
  group: string;
  min: number;
  q1: number;
  median: number;
  q3: number;
  max: number;
  count: number;
}

export interface PivotTableData {
  rows: string[];
  columns: string[];
  cells: (number | null)[][];
  counts: number[][];
}

export type VisualizationType = "bar" | "histogram" | "boxplot" | "pivot";

export interface QueryBuilderResult {
  result_count: number;
  grouped: GroupedMetricRow[];
  histogram?: HistogramBucket[];
  box_plot?: BoxPlotGroup[];
  pivot?: PivotTableData;
}

export interface ScatterPoint {
  x: number;
  y: number;
  label: string;
}

export interface GoalsHeatmapData {
  rounds: number[];
  buckets: string[];
  cells: Record<string, Record<string, number>>;
  max_value: number;
}

export interface EntityProfile {
  label: string;
  matches_played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  avg_goals_for: number;
  avg_goals_against: number;
  avg_possession: number | null;
  avg_shots: number | null;
  avg_shots_on_target: number | null;
  avg_corners: number | null;
  avg_cards: number | null;
  avg_xg: number | null;
  btts_percent: number;
  clean_sheet_percent: number;
}

export interface PlayerProfile {
  label: string;
  team_name: string | null;
  matches_played: number;
  goals: number;
  assists: number;
  avg_rating: number | null;
  avg_shots: number;
  avg_shots_on_target: number;
  avg_xg: number;
  avg_xa: number;
  avg_key_passes: number;
  avg_passes: number;
  avg_tackles: number;
  avg_interceptions: number;
  avg_minutes: number;
}

export interface RadarPoint {
  metric: string;
  a: number;
  b: number;
}

export interface CompareResult<T> {
  a: T;
  b: T;
  radar: RadarPoint[];
}

export interface AggregateCompareEntry {
  label: string;
  stats: DescriptiveStats;
}

export interface CorrelationResult {
  n: number;
  pearson: number;
  spearman: number;
  regression: { slope: number; intercept: number; r2: number };
}

export interface ConfidenceIntervalResult {
  n: number;
  mean: number;
  margin_of_error: number;
  lower: number;
  upper: number;
}

export interface TTestResult {
  n_a: number;
  n_b: number;
  t: number;
  df: number;
  mean_diff: number;
  p_value_approx: number;
}

export interface ChiSquareResult {
  chi_square: number;
  df: number;
}

export interface AnovaResult {
  groups: { label: string; n: number }[];
  f_statistic: number;
  df_between: number;
  df_within: number;
}

export interface MonteCarloResult {
  home_win_pct: number;
  draw_pct: number;
  away_win_pct: number;
  avg_total_goals: number;
  over25_pct: number;
  btts_pct: number;
}

export type BacktestStakeMode = "fixa" | "kelly" | "kelly_meio" | "kelly_quarto";

export interface BacktestPoint {
  index: number;
  label: string;
  stake: number;
  profit: number;
  bankroll: number;
}

export interface BacktestResult {
  points: BacktestPoint[];
  final_bankroll: number;
  total_profit: number;
  total_staked: number;
  roi: number;
  yield_pct: number;
  max_drawdown: number;
  longest_win_streak: number;
  longest_loss_streak: number;
  bets_included: number;
  bets_excluded: number;
}
