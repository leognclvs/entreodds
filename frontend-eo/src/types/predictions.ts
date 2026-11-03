/** Espelha `apps.predictions.engine.MarketOutcome`/`MarketPrediction` — a saída do motor de previsão para UMA partida (ver `apps.predictions.views.MatchPredictionView`). */
export interface MarketOutcome {
  label: string;
  probability: number;
  fair_odd: string;
}

export type MarketCategory = "resultado" | "gols" | "individuais" | "handicap" | "tempos" | "especiais" | "combinados";

export interface Market {
  id: string;
  name: string;
  category: MarketCategory;
  outcomes: MarketOutcome[];
}

export interface MatchPrediction {
  mode?: "prematch" | "live" | "finished";
  model_note?: string;
  live_context?: { clock: string; elapsed_minutes: number; remaining_minutes_estimated: number; home_score: number; away_score: number; inputs_used: string[]; stale: boolean; updated_at: string };
  home_team: string;
  away_team: string;
  matches_used: { home: number; away: number };
  lambda_home: number;
  lambda_away: number;
  home_strength: Record<string, number>;
  away_strength: Record<string, number>;
  markets: Market[];
}

export type HomeAdvantageMode = "global" | "per_competition";

/** Espelha `apps.predictions.models.PredictionSettings` — a configuração viva do motor (painel administrativo, "Motor de Previsão"). `PositiveSmallIntegerField` chegam como number; `DecimalField` chegam como string (padrão do DRF). */
export interface PredictionSettings {
  id: string;
  weight_xg: number;
  weight_goals: number;
  weight_recent_form: number;
  weight_home_advantage: number;
  weight_head_to_head: number;
  weight_defense: number;
  weight_possession: number;
  weight_shots: number;
  matches_count: number;
  decay_factor: string;
  home_advantage_factor: string;
  home_advantage_mode: HomeAdvantageMode;
  competition_home_advantages: unknown[];
  created_at: string;
  updated_at: string;
}

export interface PredictionSettingsFormInput {
  weight_xg: number;
  weight_goals: number;
  weight_recent_form: number;
  weight_home_advantage: number;
  weight_head_to_head: number;
  weight_defense: number;
  weight_possession: number;
  weight_shots: number;
  matches_count: number;
  decay_factor: number;
  home_advantage_factor: number;
  home_advantage_mode: HomeAdvantageMode;
  /** Não é um campo do model — vai junto no PATCH só pra virar `ModelVersion.label` (ver `views.PredictionSettingsView.patch`). */
  label?: string;
}

/** Espelha `apps.predictions.models.ModelVersion` — snapshot imutável criado a cada PATCH de `PredictionSettings`. */
export interface ModelVersion {
  id: string;
  version: number;
  settings: Record<string, unknown>;
  label: string | null;
  created_at: string;
}

export type PublicPredictionStatus = "pendente" | "ganhou" | "perdeu" | "anulada";

/**
 * Espelha `apps.calculators.models.PublicPrediction` — um palpite público
 * real (não simulado), base do ranking/reputação e da página de perfil.
 * A partida vem da aba Previsões da página de uma partida do catálogo —
 * `sm_fixture_id` guarda o id da partida (`catalog.Match`) como texto, não
 * uma FK de verdade; os dados da partida (times/data) são copiados no
 * momento do palpite. Campos `Decimal` chegam como string.
 */
export interface PublicPrediction {
  id: string;
  user: string;
  username: string;
  sm_fixture_id: string;
  home_team_name: string;
  away_team_name: string;
  match_date: string;
  market_id_legado: string;
  outcome_label: string;
  odds: string;
  fair_odds: string | null;
  stake_units: string;
  status: PublicPredictionStatus;
  profit_units: string | null;
  competition: string | null;
  resolved_at: string | null;
  created_at: string;
}

/** Corpo aceito por `POST /calculators/public-predictions/` — ver `PublicPredictionSerializer.create`. */
export interface CreatePublicPredictionInput {
  sm_fixture_id: string;
  home_team_name: string;
  away_team_name: string;
  match_date: string;
  competition?: string;
  market_id_legado: string;
  outcome_label: string;
  odds: number;
  fair_odds?: number;
  stake_units: number;
}

export const MARKET_CATEGORY_LABEL: Record<MarketCategory, string> = {
  resultado: "Resultado",
  gols: "Gols",
  individuais: "Individuais",
  handicap: "Handicap",
  tempos: "Por Tempo",
  especiais: "Especiais",
  combinados: "Combinados",
};
