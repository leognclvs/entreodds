/** Espelha `apps.content.models.SavedPost`/`SavedPostSerializer`. */
export interface SavedPost {
  id: string;
  user: string;
  article_slug: string;
  article_title: string;
  article_image_url: string | null;
  saved_at: string;
}

export type ResultadoAposta = "pendente" | "ganhou" | "perdeu" | "anulada";

/** Espelha `apps.calculators.models.BetJournalEntry` — `DecimalField` chegam/enviam como string. */
export interface BetJournalEntry {
  id: string;
  user: string;
  event_description: string;
  market: string | null;
  odds: string;
  stake: string;
  result: ResultadoAposta;
  profit: string | null;
  match: string | null;
  notes: string | null;
  placed_at: string;
  created_at: string;
  updated_at: string;
}

export interface BetJournalFormInput {
  event_description: string;
  market: string;
  odds: number;
  stake: number;
  result: ResultadoAposta;
  profit: number | null;
  notes: string;
  placed_at: string;
}

export type StrategyMethod = "fixed" | "percentage" | "kelly" | "martingale";
export type StrategySource = "real_matches" | "win_probability";

/** Espelha `apps.calculators.models.StrategySimulation`. `result_summary` é calculado no CLIENTE (ver `lib/strategySimulation.ts`) — o backend só guarda o resultado, não recalcula nada (ver docstring do model). */
export interface StrategySimulation {
  id: string;
  user: string;
  name: string;
  method: StrategyMethod;
  initial_bankroll: string;
  stake_value: string;
  min_odds: string;
  num_bets: number;
  source: StrategySource;
  win_probability: string | null;
  competition: string | null;
  result_summary: SimulationResult;
  created_at: string;
}

export interface SimulationResult {
  final_bankroll: number;
  roi_pct: number;
  wins: number;
  losses: number;
  max_drawdown_pct: number;
  longest_losing_streak: number;
  bankroll_curve: number[];
  busted: boolean;
}

export interface StrategySimulationFormInput {
  name: string;
  method: StrategyMethod;
  initial_bankroll: number;
  stake_value: number;
  min_odds: number;
  num_bets: number;
  win_probability: number;
}
