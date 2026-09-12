import { useMutation, useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  AggregateCompareEntry,
  AnalyticsFilters,
  AnovaResult,
  BacktestResult,
  BacktestStakeMode,
  ChiSquareResult,
  CompareResult,
  ConfidenceIntervalResult,
  CorrelationResult,
  EntityProfile,
  FilterOptions,
  GoalsHeatmapData,
  MetricFieldOption,
  MonteCarloResult,
  OverviewData,
  PatternResult,
  PlayerProfile,
  QueryBuilderResult,
  ScatterPoint,
  TTestResult,
  VisualizationType,
} from "@/types/analytics";

export function useMetricFields() {
  return useQuery({
    queryKey: ["analytics", "metric-fields"],
    queryFn: async () => (await api.get<MetricFieldOption[]>("/analytics/metric-fields/")).data,
    staleTime: Infinity,
  });
}

export function useAnalyticsFilterOptions() {
  return useQuery({
    queryKey: ["analytics", "filter-options"],
    queryFn: async () => (await api.get<FilterOptions>("/analytics/filter-options/")).data,
    staleTime: 5 * 60 * 1000,
  });
}

export function useAnalyticsOverview(filters: AnalyticsFilters) {
  return useQuery({
    queryKey: ["analytics", "overview", filters],
    queryFn: async () => (await api.get<OverviewData>("/analytics/overview/", { params: filters })).data,
  });
}

export function useAnalyticsPatterns(filters: AnalyticsFilters) {
  return useQuery({
    queryKey: ["analytics", "patterns", filters],
    queryFn: async () => (await api.get<PatternResult[]>("/analytics/patterns/", { params: filters })).data,
  });
}

interface QueryBuilderInput {
  filters: AnalyticsFilters;
  metric_key: string;
  group_dimension: string;
  visualization: VisualizationType;
  bins?: number;
  pivot_row_dimension?: string;
  pivot_col_dimension?: string;
}

export function useAnalyticsQuery() {
  return useMutation({
    mutationFn: async (input: QueryBuilderInput) => (await api.post<QueryBuilderResult>("/analytics/query/", input)).data,
  });
}

export function useAnalyticsScatter() {
  return useMutation({
    mutationFn: async (input: { filters: AnalyticsFilters; metric_x: string; metric_y: string }) =>
      (await api.post<ScatterPoint[]>("/analytics/scatter/", input)).data,
  });
}

export function useGoalsHeatmap(filters: AnalyticsFilters, enabled: boolean) {
  return useQuery({
    queryKey: ["analytics", "goals-heatmap", filters],
    queryFn: async () => (await api.get<GoalsHeatmapData>("/analytics/goals-heatmap/", { params: filters })).data,
    enabled,
  });
}

export function useCompareTeam(a: string, b: string, filters: AnalyticsFilters) {
  return useQuery({
    queryKey: ["analytics", "compare-team", a, b, filters],
    queryFn: async () => (await api.get<CompareResult<EntityProfile>>("/analytics/compare/team/", { params: { a, b, ...filters } })).data,
    enabled: Boolean(a && b),
  });
}

export function useCompareCoach(a: string, b: string, filters: AnalyticsFilters) {
  return useQuery({
    queryKey: ["analytics", "compare-coach", a, b, filters],
    queryFn: async () => (await api.get<CompareResult<EntityProfile>>("/analytics/compare/coach/", { params: { a, b, ...filters } })).data,
    enabled: Boolean(a && b),
  });
}

export function useComparePlayer(a: string, b: string) {
  return useQuery({
    queryKey: ["analytics", "compare-player", a, b],
    queryFn: async () => (await api.get<CompareResult<PlayerProfile>>("/analytics/compare/player/", { params: { a, b } })).data,
    enabled: Boolean(a && b),
  });
}

export function useCompareAggregate() {
  return useMutation({
    mutationFn: async (input: { filters: AnalyticsFilters; dimension: "season" | "competition" | "referee"; entity_a: string; entity_b: string; metric_key: string }) =>
      (await api.post<AggregateCompareEntry[]>("/analytics/compare/aggregate/", input)).data,
  });
}

export function useCorrelation() {
  return useMutation({
    mutationFn: async (input: { filters: AnalyticsFilters; metric_x: string; metric_y: string }) =>
      (await api.post<CorrelationResult>("/analytics/stats/correlation/", input)).data,
  });
}

export function useConfidenceInterval() {
  return useMutation({
    mutationFn: async (input: { filters: AnalyticsFilters; metric_key: string; confidence: number; method: "normal" | "bootstrap" }) =>
      (await api.post<ConfidenceIntervalResult>("/analytics/stats/confidence-interval/", input)).data,
  });
}

export function useTTest() {
  return useMutation({
    mutationFn: async (input: { metric_key: string; filters_a: AnalyticsFilters; filters_b: AnalyticsFilters }) =>
      (await api.post<TTestResult>("/analytics/stats/t-test/", input)).data,
  });
}

export function useChiSquare() {
  return useMutation({
    mutationFn: async (input: { observed: number[]; expected?: number[] }) =>
      (await api.post<ChiSquareResult>("/analytics/stats/chi-square/", input)).data,
  });
}

export function useAnova() {
  return useMutation({
    mutationFn: async (input: { metric_key: string; groups: { label: string; filters: AnalyticsFilters }[] }) =>
      (await api.post<AnovaResult>("/analytics/stats/anova/", input)).data,
  });
}

export function useMonteCarlo() {
  return useMutation({
    mutationFn: async (input: { avg_home_goals: number; avg_away_goals: number; iterations?: number }) =>
      (await api.post<MonteCarloResult>("/analytics/stats/monte-carlo/", input)).data,
  });
}

export function useBacktest() {
  return useMutation({
    mutationFn: async (input: { initial_bankroll: number; stake_mode: BacktestStakeMode; fixed_stake_units: number }) =>
      (await api.post<BacktestResult>("/calculators/backtest/", input)).data,
  });
}
