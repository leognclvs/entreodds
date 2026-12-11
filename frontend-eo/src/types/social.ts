/** Espelha `apps.social.models.ActivityEvent`/`serializers.ActivityEventSerializer`. `type`/`data` são livres — hoje o único tipo realmente emitido pelo backend é `"level_up"` (`data: {level}}`), ver `apps.social.services`; outros tipos futuros caem no fallback genérico do Feed. */
export interface ActivityEvent {
  id: string;
  user: string;
  username: string;
  type: string;
  data: Record<string, unknown>;
  created_at: string;
}

export type RankingScope = "geral" | "semana" | "mes" | "temporada" | "campeonato" | "pais";

export const RANKING_SCOPE_LABEL: Record<RankingScope, string> = {
  geral: "Geral (carreira)",
  semana: "Última semana",
  mes: "Último mês",
  temporada: "Temporada atual",
  campeonato: "Por campeonato",
  pais: "Por país",
};

/** Espelha `GlobalRankingView` (`GET /api/social/ranking/`) — lê `UserStats` (escopo `geral`) ou agrega `PublicPrediction` sob demanda (demais escopos). `reputation`/`roi` chegam como string (Decimal serializado pelo DRF). */
export interface RankingEntry {
  user_id: string;
  username: string;
  reputation: string;
  reputation_category: string;
  level: number;
  total_predictions: number;
  wins: number;
  losses: number;
  roi: string;
  current_streak: number;
}

/** Entrada de `POST /api/social/ranking/reward/` — concede `tackle_amount` a cada um dos `top_n` primeiros do recorte `scope`. */
export interface GrantRankingRewardsInput {
  scope: RankingScope;
  competition?: string;
  country?: string;
  top_n: number;
  tackle_amount: number;
  description?: string;
}

export interface GrantRankingRewardsResult {
  premiados: { user_id: string; username: string }[];
}

export type ReputationCategory = "bronze" | "prata" | "ouro" | "platina" | "diamante" | "mestre" | "elite" | "lendario";

/** Espelha `apps.social.models.UserStats`/`UserStatsSerializer` — 100% calculado no backend, nunca editável. Campos Decimal chegam como string. */
export interface UserStats {
  user: string;
  username: string;
  xp: number;
  level: number;
  reputation: string;
  reputation_category: ReputationCategory;
  total_predictions: number;
  wins: number;
  losses: number;
  voids: number;
  profit_units: string;
  roi: string;
  avg_odds: string | null;
  current_streak: number;
  best_streak: number;
  worst_streak: number;
  last_30d_win_rate: string | null;
  last_30d_roi: string | null;
  updated_at: string;
}

/** Espelha `apps.social.models.Achievement`. */
export interface Achievement {
  id: string;
  code: string;
  name: string;
  description: string | null;
  icon: string | null;
  tier: string | null;
  created_at: string;
}

/** Espelha `apps.social.models.UserAchievement` (+ `achievement_detail` aninhado, só leitura). */
export interface UserAchievement {
  id: string;
  user: string;
  achievement: string;
  achievement_detail: Achievement;
  unlocked_at: string;
}

export type RelationType = "following" | "blocked" | "muted";

/** Espelha `apps.social.models.UserRelation` — `actor` segue/bloqueia/silencia `target`. */
export interface UserRelation {
  id: string;
  actor: string;
  target: string;
  relation_type: RelationType;
  created_at: string;
}

/** Espelha `UserSuggestionSerializer` (`GET /api/social/suggestions/`) — dict calculado por `services.sugerir_usuarios`, não um model. */
export interface UserSuggestion {
  user_id: string;
  username: string;
  name: string;
  avatar: string | null;
  level: number;
  reputation: string;
  score: number;
}

/** Espelha `apps.social.models.Comment`/`CommentSerializer` — comentário em artigo, com resposta aninhada (`parent`) e soft-delete (`deleted_at`, sempre `null` no que o backend devolve, já que o queryset filtra excluídos). */
export interface Comment {
  id: string;
  article: string;
  user: string;
  username: string;
  parent: string | null;
  body: string;
  created_at: string;
  updated_at: string | null;
  deleted_at: string | null;
}

/** Espelha `apps.social.serializers.FeedPostSerializer` — postagem ou enquete do Feed. */
export interface FeedPollOption {
  id: string;
  label: string;
  position: number;
  votes: number;
}

export interface FeedPost {
  id: string;
  author: string;
  author_name: string;
  kind: "post" | "poll";
  title: string;
  body: string;
  image_url: string;
  pinned: boolean;
  closes_at: string | null;
  closed: boolean;
  options: FeedPollOption[];
  total_votes: number;
  my_vote: string | null;
  created_at: string;
  updated_at: string;
}

export interface FeedPostInput {
  kind: "post" | "poll";
  title: string;
  body: string;
  image_url?: string;
  pinned?: boolean;
  closes_at?: string | null;
  poll_options?: string[];
}
