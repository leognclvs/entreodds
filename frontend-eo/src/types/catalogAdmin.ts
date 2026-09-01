/**
 * Formas COMPLETAS dos models de `apps.catalog` (`fields = "__all__"` nos
 * serializers) — usadas só pelo painel administrativo (`pages/admin/
 * catalog/*`). Diferente de `types/catalog.ts`, que só tem o subconjunto de
 * campos que as páginas PÚBLICAS do site precisam exibir.
 */

import type { FormatConfig, TiebreakCriterion } from "@/types/catalog";

export type CompetitionFormat = "liga" | "copa" | "misto";

export interface CompetitionAdmin {
  id: string;
  name: string;
  short_name: string;
  country: string;
  season_label: string;
  logo: string | null;
  format: CompetitionFormat;
  format_config: FormatConfig | null;
  level: number;
  oddspedia_url: string | null;
  oddspedia_league_id: number | null;
  oddspedia_season_id: number | null;
  created_at: string;
}

export interface CompetitionFormInput {
  name: string;
  short_name: string;
  country: string;
  season_label: string;
  format: CompetitionFormat;
  format_config: FormatConfig;
  level: number;
  oddspedia_url: string;
  /** `File`: sobe um arquivo (multipart). `image_url`: baixa de uma URL externa (o backend busca — ver `logo-from-url` em `apps.catalog.views.ImageFromUrlMixin`, evita problema de CORS que dar `fetch()` no navegador teria). Só um dos dois é usado por vez, o `File` tem prioridade. */
  image?: File | null;
  image_url?: string;
}

// ─── Critérios de desempate (`format_config.tiebreak_criteria`/
// `best_thirds_tiebreakers` — ver `apps.catalog.standings.sort_standings`)
// ────────────────────────────────────────────────────────────────────────

export type { TiebreakCriterion };

/** Ordem em que aparecem no seletor — mesma ordem de `CRITERIOS_PADRAO` no backend, o padrão mais comum (FIFA/CBF: confronto direto antes de saldo). */
export const TIEBREAK_CRITERIA: { id: TiebreakCriterion; label: string }[] = [
  { id: "points", label: "Pontos" },
  { id: "wins", label: "Número de vitórias" },
  { id: "h2h_points", label: "Pontos no confronto direto" },
  { id: "h2h_goal_diff", label: "Saldo de gols no confronto direto" },
  { id: "h2h_goals_for", label: "Gols marcados no confronto direto" },
  { id: "goal_diff", label: "Saldo de gols (geral)" },
  { id: "goals_for", label: "Gols marcados (geral)" },
  { id: "goals_against", label: "Menos gols sofridos (geral)" },
  { id: "fewer_yellow_cards", label: "Menos cartões amarelos" },
  { id: "fewer_red_cards", label: "Menos cartões vermelhos" },
  { id: "draw", label: "Sorteio" },
];

// ─── Regras de classificação, campeões e ajustes de tabela — "regras do
// campeonato" (rebaixamento, acesso, vagas continentais, repescagens,
// pontuação manual) que antes só existiam pelo Django Admin.
// ────────────────────────────────────────────────────────────────────────

export type CompetitionRuleType =
  | "classification" | "qualification" | "relegation" | "relegation_playoff"
  | "promotion" | "promotion_playoff" | "cup_winner";

/** Espelha `apps.catalog.models.CompetitionRuleType` — rótulos e exemplos reais usados como referência (ver docstring do model no backend). */
export const COMPETITION_RULE_TYPES: { id: CompetitionRuleType; label: string; exemplo: string }[] = [
  { id: "classification", label: "Classificação (vaga continental/nacional)", exemplo: "Ex.: Brasileirão 1º-4º → Libertadores; Premier League 1º-4º → Champions League" },
  { id: "qualification", label: "Classifica para a fase seguinte (mesma competição)", exemplo: "Ex.: 1º-2º de cada grupo da Champions/Libertadores → mata-mata" },
  { id: "relegation", label: "Rebaixamento direto", exemplo: "Ex.: Brasileirão 17º-20º; La Liga/Serie A 18º-20º" },
  { id: "relegation_playoff", label: "Repescagem de rebaixamento", exemplo: "Ex.: Bundesliga 16º; Ligue 1 16º (disputa ida/volta contra time da divisão de baixo)" },
  { id: "promotion", label: "Acesso direto (promoção)", exemplo: "Ex.: Championship (Inglaterra) 1º-2º; Série B 1º-4º → Série A" },
  { id: "promotion_playoff", label: "Repescagem de acesso", exemplo: "Ex.: Championship (Inglaterra) 3º-6º disputam a 3ª vaga de acesso" },
  { id: "cup_winner", label: "Campeão de outra competição", exemplo: "Ex.: campeão da Copa do Brasil garante vaga na Libertadores" },
];

/** Fases comuns de uma competição-alvo (`target_stage`) — sugestões no `<datalist>`, campo continua livre pra qualquer texto (ex.: "Qualificação 3" varia de nome ano a ano/fonte a fonte). */
export const TARGET_STAGE_SUGESTOES = [
  "Fase de Grupos", "Playoff", "Qualificação 1", "Qualificação 2", "Qualificação 3", "Qualificação 4", "Repescagem",
];

export interface CompetitionRuleAdmin {
  id: string;
  competition: string;
  season: string | null;
  position_from: number | null;
  position_to: number | null;
  rule_type: CompetitionRuleType;
  target_competition: string | null;
  /** Fase específica de `target_competition` (ex.: "Qualificação 3") — só informativo, igual a `target_competition`. Ver docstring do model no backend. */
  target_stage: string;
  source_competition: string | null;
  description: string;
  color: string;
  sort_order: number;
  created_at: string;
}

export interface CompetitionRuleFormInput {
  competition: string;
  season: string | null;
  position_from: number | null;
  position_to: number | null;
  rule_type: CompetitionRuleType;
  target_competition: string | null;
  target_stage: string;
  source_competition: string | null;
  description: string;
  color: string;
  sort_order: number;
}

export interface CompetitionChampionAdmin {
  id: string;
  competition: string;
  season: string;
  team_name: string;
  created_at: string;
}

export interface CompetitionChampionFormInput {
  competition: string;
  season: string;
  team_name: string;
}

export interface StandingsAdjustmentAdmin {
  id: string;
  competition: string;
  season: string;
  team: string;
  points_delta: number;
  reason: string | null;
  created_at: string;
}

export interface StandingsAdjustmentFormInput {
  competition: string;
  season: string;
  team: string;
  points_delta: number;
  reason: string;
}

export interface TeamAdmin {
  id: string;
  name: string;
  short_name: string;
  country: string;
  logo: string | null;
  history: string;
  founded_year: number | null;
  stadium: string;
  colors: string;
  sofascore_id: number | null;
  created_at: string;
}

export interface TeamFormInput {
  name: string;
  short_name: string;
  country: string;
  history: string;
  founded_year: number | null;
  stadium: string;
  colors: string;
  image?: File | null;
  image_url?: string;
}

export interface PlayerAdmin {
  id: string;
  name: string;
  team: string | null;
  team_name: string | null;
  position: string;
  nationality: string;
  age: number | null;
  number: number | null;
  photo: string | null;
  sofascore_id: number | null;
  created_at: string;
}

export interface PlayerFormInput {
  name: string;
  team: string | null;
  position: string;
  nationality: string;
  age: number | null;
  number: number | null;
  image?: File | null;
  image_url?: string;
}

export type SeasonStatus = "upcoming" | "active" | "finished";

export interface SeasonAdmin {
  id: string;
  name: string;
  year_start: number;
  year_end: number;
  is_current: boolean;
  competition: string | null;
  status: SeasonStatus;
  start_date: string | null;
  end_date: string | null;
  created_at: string;
}

export interface SeasonFormInput {
  name: string;
  year_start: number;
  year_end: number;
  is_current: boolean;
  competition: string | null;
  status: SeasonStatus;
  start_date: string;
  end_date: string;
}

// ═══════════════════════════════════════════════════════════════════════════
// Partida — "Coleta de Dados" (o scraper de verdade roda fora, num script
// Node/Playwright separado, que escreve nestes MESMOS endpoints REST como
// staff; esta tela é a via manual/de correção para quando não há scraper
// rodando ainda, ou para consertar um dado que ele trouxe errado).
// ═══════════════════════════════════════════════════════════════════════════

export type MatchStatus = "scheduled" | "live" | "finished";

/**
 * Forma completa de `catalog.Match` usada pelo editor administrativo.
 * Deliberadamente SEM os campos de rastreamento ao vivo
 * (`live_tracking_enabled`/`live_period`/...) e os blobs `stats_total`/
 * `stats_first_half`/`stats_second_half` (JSON livre, formato definido
 * pela fonte externa) — não fazem sentido editar à mão; ficam para uma
 * extensão futura se algum dia esta tela precisar operar ao vivo.
 */
export interface MatchAdminFull {
  id: string;
  competition: string | null;
  competition_name: string;
  season: string | null;
  group_name: string | null;
  home_team: string | null;
  away_team: string | null;
  home_team_name: string;
  away_team_name: string;
  home_score: number;
  away_score: number;
  home_penalties: number | null;
  away_penalties: number | null;
  date: string;
  matchday: number;
  status: MatchStatus;
  home_formation: string | null;
  away_formation: string | null;
  home_possession: string;
  away_possession: string;
  home_shots: number;
  away_shots: number;
  home_shots_on_target: number;
  away_shots_on_target: number;
  home_xg: string;
  away_xg: string;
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
  home_pass_accuracy: string;
  away_pass_accuracy: string;
  referee_name: string | null;
  venue_name: string | null;
  venue_city: string | null;
  home_coach: string | null;
  away_coach: string | null;
  odds_home: string | null;
  odds_draw: string | null;
  odds_away: string | null;
  sofascore_id: number | null;
}

/** Um par casa/fora de estatística editável na aba "Estatísticas" do editor de partida — dirige a UI genericamente, igual ao padrão já usado em `config/statCatalog.ts` (leitura), só que aqui para CAMPOS DE FORMULÁRIO (`home_${key}`/`away_${key}` em `MatchFormInput`). */
export interface MatchStatFieldDef {
  key: string;
  label: string;
  decimals?: number;
  suffix?: string;
}

export const MATCH_STAT_FIELDS: MatchStatFieldDef[] = [
  { key: "possession", label: "Posse de Bola", suffix: "%", decimals: 1 },
  { key: "shots", label: "Finalizações" },
  { key: "shots_on_target", label: "Finalizações no Alvo" },
  { key: "xg", label: "Expected Goals (xG)", decimals: 2 },
  { key: "corners", label: "Escanteios" },
  { key: "fouls", label: "Faltas" },
  { key: "yellow_cards", label: "Cartões Amarelos" },
  { key: "red_cards", label: "Cartões Vermelhos" },
  { key: "passes", label: "Passes" },
  { key: "pass_accuracy", label: "Precisão de Passe", suffix: "%", decimals: 1 },
];

export interface MatchFormInput {
  competition: string | null;
  season: string | null;
  group_name: string;
  home_team: string | null;
  away_team: string | null;
  home_team_name: string;
  away_team_name: string;
  home_score: number;
  away_score: number;
  home_penalties: number | null;
  away_penalties: number | null;
  date: string;
  matchday: number;
  status: MatchStatus;
  home_formation: string;
  away_formation: string;
  referee_name: string;
  venue_name: string;
  venue_city: string;
  home_coach: string;
  away_coach: string;
  odds_home: number | null;
  odds_draw: number | null;
  odds_away: number | null;
  sofascore_id: number | null;
  /** Uma entrada por `MATCH_STAT_FIELDS[].key`, cada uma com `{ home, away }` — achatado em `home_${key}`/`away_${key}` só na hora de montar o payload (ver `hooks/useAdminMatches.ts`). */
  stats: Record<string, { home: number; away: number }>;
}

// ─── Eventos de partida ─────────────────────────────────────────────────────

export type MatchEventType = "goal" | "own_goal" | "yellow_card" | "red_card" | "substitution" | "penalty";
export type MatchSide = "home" | "away";

export const MATCH_EVENT_TYPE_LABEL: Record<MatchEventType, string> = {
  goal: "Gol",
  own_goal: "Gol contra",
  yellow_card: "Cartão amarelo",
  red_card: "Cartão vermelho",
  substitution: "Substituição",
  penalty: "Pênalti",
};

export interface MatchEventAdmin {
  id: string;
  match: string;
  type: MatchEventType;
  minute: number;
  team: MatchSide;
  player_name: string;
  player: string | null;
  assist_player_name: string | null;
  description: string | null;
}

export interface MatchEventFormInput {
  type: MatchEventType;
  minute: number;
  team: MatchSide;
  player_name: string;
  player: string | null;
  assist_player_name: string;
  description: string;
}

// ─── Estatísticas de jogador na partida (escalação) ────────────────────────

/**
 * Espelha `catalog.PlayerMatchStat` — os campos "de estatística" (35 no
 * total) são os MESMOS de `config/playerStatCatalog.ts` (`PLAYER_STAT_
 * CATALOG`), reaproveitado aqui para dirigir o formulário genericamente em
 * vez de listar os 35 campos dois lugares diferentes.
 */
export interface PlayerMatchStatAdmin {
  id: string;
  match: string;
  player: string | null;
  player_name: string;
  position: string;
  jersey_number: number | null;
  team: MatchSide;
  team_name: string;
  is_starter: boolean;
  is_captain: boolean;
  minutes_played: number;
  rating: string;
  [statField: string]: unknown;
}

export interface PlayerMatchStatFormInput {
  player: string | null;
  player_name: string;
  position: string;
  jersey_number: number | null;
  team: MatchSide;
  team_name: string;
  is_starter: boolean;
  is_captain: boolean;
  minutes_played: number;
  rating: number;
  /** Uma chave por `PLAYER_STAT_CATALOG[].key` — achatado no payload em `hooks/useAdminMatches.ts`. */
  stats: Record<string, number>;
}
