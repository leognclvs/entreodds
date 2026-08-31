export type BettingOpportunityStatus = "pending" | "active" | "won" | "lost" | "void";

/** Espelha `apps.odds.models.BettingOpportunity` — campos `DecimalField` chegam como string (padrão do DRF), por isso são convertidos com `Number(...)` na hora de exibir, não no tipo. */
export interface BettingOpportunity {
  id: string;
  match: string | null;
  home_team: string;
  away_team: string;
  competition: string;
  match_date: string | null;
  bet_label: string;
  bookmaker: string | null;
  outcome_label: string | null;
  odds: string;
  implied_probability: string;
  estimated_probability: string;
  ev: string;
  bankroll_pct: string;
  status: BettingOpportunityStatus;
  analysis_text: string;
  created_at: string;
}

/**
 * Campos editáveis pelo formulário do painel administrativo. Deliberadamente
 * NÃO inclui `market_id_legado` — é um identificador de formato legado
 * (texto livre, anterior ao catálogo estruturado de `Market`/
 * `MarketSelection`, ver docstring do model), sem motivo pra oportunidades
 * novas preencherem.
 */
export interface BettingOpportunityFormInput {
  match: string | null;
  home_team: string;
  away_team: string;
  competition: string;
  match_date: string;
  bet_label: string;
  bookmaker: string;
  outcome_label: string;
  odds: number;
  implied_probability: number;
  estimated_probability: number;
  ev: number;
  bankroll_pct: number;
  status: BettingOpportunityStatus;
  analysis_text: string;
}
