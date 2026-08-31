export type BolaoStatus = "aguardando" | "ativo" | "finalizado" | "pausado";
export type BolaoMatchStatus = "aguardando" | "encerrado";
export type BolaoPredictionStatus = "pendente" | "ganhou" | "perdeu" | "anulada";

/** Espelha `apps.boloes.models.Bolao`. */
export interface Bolao {
  id: string;
  name: string;
  description: string | null;
  image: string | null;
  competition: string | null;
  season: string | null;
  start_date: string;
  end_date: string;
  status: BolaoStatus;
  initial_fichas: number;
  prize_config: { position: number; tackle: number }[];
  created_by: string | null;
  entry_fee_brl: string | null;
  money_prize_distribution: { position: number; percent: number }[];
  created_at: string;
}

export interface BolaoMatchOdd {
  id: string;
  bolao_match: string;
  market_id_legado: string;
  market_name: string;
  outcome_label: string;
  odds: string;
  fair_probability: string | null;
}

/** Espelha `apps.boloes.models.BolaoMatch` — `BolaoMatchSerializer` inclui as `odds` aninhadas (só leitura). */
export interface BolaoMatch {
  id: string;
  bolao: string;
  source_match: string | null;
  home_team: string;
  away_team: string;
  match_date: string;
  status: BolaoMatchStatus;
  odds: BolaoMatchOdd[];
}

export interface BolaoParticipant {
  id: string;
  bolao: string;
  user: string;
  username: string;
  fichas_balance: number;
  total_points: number;
  total_correct: number;
  total_predictions: number;
  joined_at: string;
}

export interface BolaoPrediction {
  id: string;
  bolao: string;
  match: string;
  user: string;
  username: string;
  market_id_legado: string;
  outcome_label: string;
  fichas_wager: number;
  odds_at_time: string;
  status: BolaoPredictionStatus;
  points_earned: number | null;
  resolved_at: string | null;
  created_at: string;
}

export interface PlaceBolaoPredictionInput {
  match_id: string;
  market_id: string;
  outcome_label: string;
  fichas_wager: number;
}

/** Campos aceitos por `POST /api/boloes/boloes/` — `prize_config`/`money_prize_distribution` ficam de fora do formulário público (só staff edita depois, via PATCH). */
export interface BolaoFormInput {
  name: string;
  description: string;
  competition: string;
  season: string | null;
  start_date: string;
  end_date: string;
  initial_fichas: number;
}

/** Resposta de `POST /api/boloes/boloes/{id}/puxar-partidas/`. */
export interface PuxarPartidasResultado {
  criadas: number;
  ja_existentes: number;
  sem_previsao: string[];
}
