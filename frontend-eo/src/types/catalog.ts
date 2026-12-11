/** Espelha os serializers de `apps/catalog` no backend — models de verdade (Competition/Team/Player/Season/Match) e as estruturas CALCULADAS (TeamStanding/TopScorer/TeamInsight/PlayerStats), que não são uma tabela, vêm de `apps.catalog.standings`. */

export interface Competition {
  id: string;
  name: string;
  short_name: string;
  country: string;
  logo: string | null;
  format: "liga" | "copa" | "misto";
  level: number;
  format_config: FormatConfig | null;
}

export interface Team {
  id: string;
  name: string;
  short_name: string;
  country: string;
  logo: string | null;
  history: string;
  founded_year: number | null;
  stadium: string;
  colors: string;
}

export interface Player {
  id: string;
  name: string;
  team: string | null;
  position: string;
  nationality: string;
  age: number | null;
  number: number | null;
  photo: string | null;
}

export interface Season {
  id: string;
  name: string;
  year_start: number;
  year_end: number;
  is_current: boolean;
  competition: string | null;
  status: "upcoming" | "active" | "finished";
  format: "liga" | "copa" | "misto" | null;
  format_config: FormatConfig | null;
}

/** Espelha `apps.catalog.standings.sort_standings` — critérios aceitos, na ordem em que o primeiro que diferenciar dois times decide. Editável por competição na aba Regras do admin (`TiebreakCriteriaPicker`). */
export type TiebreakCriterion =
  | "points" | "wins" | "goal_diff" | "goals_for" | "goals_against"
  | "h2h_points" | "h2h_goal_diff" | "h2h_goals_for"
  | "fewer_yellow_cards" | "fewer_red_cards" | "draw";

/**
 * `Competition.format_config`/`Season.format_config` — JSON livre (ver
 * docstring do model no backend), estrutura replicada de `MistoConfig` do
 * projeto original. Preenchido só quando `format` é `misto` (fase de grupos
 * + mata-mata) ou `copa` com fase de grupos; para `liga` fica `{}`/`null`.
 * Quando a temporada tem seu próprio `format_config`, ele deve ser
 * MESCLADO por cima do da competição (a temporada tem prioridade campo a
 * campo, não substitui o objeto inteiro) — ver `getEffectiveFormatConfig`
 * em `lib/standings.ts`.
 */
export interface FormatConfig {
  round_robin_legs?: number;
  expected_teams?: number;
  qualifiers_per_group?: number;
  best_thirds?: number;
  best_thirds_tiebreakers?: TiebreakCriterion[];
  tiebreak_criteria?: TiebreakCriterion[];
  knockout_bracket?: BracketRoundDef[];
}

export type SlotSourceType = "group_position" | "best_third" | "match_winner" | "match_loser" | "draw" | "custom";

/** Réplica de `SlotSource` (`entityAdminService.ts`) — de onde vem o time de uma vaga do chaveamento. */
export interface SlotSource {
  type: SlotSourceType;
  group?: string;
  position?: number;
  round_id?: string;
  match_idx?: number;
  label?: string;
}

export interface BracketMatchDef {
  home: SlotSource;
  away: SlotSource;
}

export interface BracketRoundDef {
  id: string;
  name: string;
  leg_format?: "single_leg" | "two_legs";
  matches: BracketMatchDef[];
}

export interface MatchListItem {
  live_time?: string | null;
  /** Só nos jogos ao vivo: a última confirmação é antiga (coleta parada ou fonte sem responder) e o minuto está congelado. */
  live_stale?: boolean;
  live_confirmed_at?: string | null;
  kickoff_tbc?: boolean;
  id: string;
  competition: string | null;
  competition_name: string;
  season: string | null;
  home_team: string | null;
  away_team: string | null;
  home_team_name: string;
  away_team_name: string;
  /** Campos opcionais que o catálogo não preenche hoje (reservados para uma futura fonte de logos/forma). */
  home_team_logo?: string | null;
  away_team_logo?: string | null;
  home_score: number;
  away_score: number;
  /** Pênaltis (disputa decisiva), quando houve. */
  home_penalties?: number | null;
  away_penalties?: number | null;
  date: string;
  matchday: number;
  /** Rótulo da rodada/fase: "Rodada 5", "Oitavas de final", "Final"… */
  round_label?: string;
  /** Fase da copa ("Oitavas de final") e grupo ("Grupo A"), quando existem. */
  stage?: string | null;
  group?: string | null;
  /** "Ida" ou "Volta" nos confrontos de dois jogos; `tie_start` agrupa os dois jogos do mesmo confronto. */
  /** Regra de desempate da fase, quando especial (ex.: "pontos_campanha" nos playoffs de acesso da Série D). */
  tie_rule?: string | null;
  leg?: string | null;
  tie_start?: string | null;
  status: "scheduled" | "live" | "finished";
  /** Adiada ou cancelada (sem nova data): a tela mostra "Adiada" no lugar de "Agendada". */
  postponed?: boolean;
  /** Resultado decretado (W.O.): a tela mostra o rótulo e o placar decretado; a partida NÃO é jogo disputado. */
  walkover?: Walkover | null;
  group_name: string | null;
  oddspedia_url: string | null;
}

/** Uma linha da tabela de classificação — ver `apps.catalog.standings.TeamStanding`. Campos como `xg`/`possession`/`shots` são MÉDIA por jogo; `points`/`goals_for`/`played` são SOMA da temporada (ver docstring do backend). Os campos abaixo de `pass_accuracy` são derivados de `PlayerMatchStat` (ver `standings.CAMPOS_JOGADOR_SOMA`) — também média por jogo. */
export interface TeamStanding {
  live?: { match_id: string; result: "win" | "draw" | "loss"; home_team_name: string; away_team_name: string; home_score: number; away_score: number; clock: string | null };
  /** Nome do grupo (fase de grupos); ausente em pontos corridos. */
  group?: string | null;
  /** Fase da competição ("Primeira fase", "Segunda fase"); ausente em pontos corridos. */
  phase?: string | null;
  tied?: boolean;
  playoff_required?: boolean;
  rules_notice?: string;
  points_adjustment?: number;
  points_note?: string | null;
  team_id: string | null;
  team_name: string;
  /** Campos opcionais que o catálogo não preenche hoje (reservados para uma futura fonte de logos/forma). */
  team_logo?: string | null;
  /** Sequência de resultados recentes, ex.: "WWDLW". */
  form?: string;
  /** Posição 1-based na tabela. */
  position?: number;
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  goal_diff: number;
  points: number;
  xg: number;
  xga: number;
  shots: number;
  shots_on_target: number;
  possession: number;
  corners: number;
  fouls: number;
  yellow_cards: number;
  red_cards: number;
  passes: number;
  pass_accuracy: number;

  big_chances: number;
  big_chances_scored: number;
  big_chances_missed: number;
  touches_in_box: number;
  offsides: number;
  dribbles: number;
  dribbles_won: number;
  duels_won: number;
  accurate_crosses: number;
  passes_final_third: number;
  accurate_passes: number;
  accurate_long_balls: number;
  tackles: number;
  interceptions: number;
  clearances: number;
  ball_losses: number;
  fouls_suffered: number;
  saves: number;
  goals_conceded: number;
  goals_prevented: number;
  big_saves: number;
  punches: number;

  zone_color: string | null;
  zone_description: string | null;
  zone_footnote?: string | null;
}

/** Espelha `GroupStandingsSerializer` (`GET /catalog/competitions/{id}/group-standings/`). */
export interface GroupStandings {
  name: string;
  standings: TeamStanding[];
}

export interface GroupStandingsResponse {
  groups: GroupStandings[];
  best_thirds: TeamStanding[];
}

export interface TeamCareerStanding extends TeamStanding {
  competition_name: string;
}

export interface TopScorer {
  team_id?: number | string | null;
  team_logo?: string | null;
  player_name: string;
  player_id?: number | string | null;
  photo?: string | null;
  team_name: string;
  goals: number;
  assists: number | null;
  participacoes: number | null;
}

export interface TeamInsight {
  resumo: string;
  tendencia: "subindo" | "estavel" | "caindo";
  pontos_fortes: string[];
  fragilidades: string[];
  gerado_em: string;
}

/** Estatísticas de um jogador agregadas por competição+temporada — soma de tudo, exceto os campos de percentual (`pass_accuracy`/`duels_won_pct`/`aerial_duels_won_pct`) e `rating` (média). Ver `apps.catalog.views.PlayerStatsView`. */
export interface PlayerCompetitionStats {
  competition_name: string;
  season_name: string;
  matches_played: number;
  minutes_played: number;

  goals: number;
  assists: number;
  shots: number;
  shots_on_target: number;
  xg: number;
  xa: number;
  big_chances: number;
  big_chances_scored: number;
  big_chances_missed: number;
  touches_in_box: number;
  offsides: number;

  key_passes: number;
  passes: number;
  accurate_passes: number;
  pass_accuracy: number;
  accurate_crosses: number;
  accurate_long_balls: number;
  passes_final_third: number;
  dribbles: number;
  dribbles_won: number;
  duels_won: number;
  duels_won_pct: number;
  aerial_duels_won_pct: number;

  tackles: number;
  interceptions: number;
  clearances: number;
  ball_losses: number;
  fouls_committed: number;
  fouls_suffered: number;

  saves: number;
  goals_conceded: number;
  goals_prevented: number;
  big_saves: number;
  punches: number;

  yellow_cards: number;
  red_cards: number;
  rating: number;
}

export interface PlayerRecentMatch {
  match_id: string;
  date: string;
  competition: string;
  home_team: string;
  away_team: string;
  home_score: number;
  away_score: number;
  team: "home" | "away";
  goals: number;
  assists: number;
  rating: number;
  minutes_played: number;
  shots: number;
  shots_on_target: number;
  xg: number;
  xa: number;
  yellow_cards: number;
}

export interface PlayerStats {
  geral: PlayerCompetitionStats;
  por_competicao: PlayerCompetitionStats[];
  partidas_recentes: PlayerRecentMatch[];
}

/** Detalhe completo de uma partida — `MatchDetailSerializer` (`fields = "__all__"`), só o subconjunto que a página de partida usa. */
export interface MatchDetail {
  live_time?: string | null;
  kickoff_tbc?: boolean;
  id: string;
  competition: string | null;
  competition_name: string;
  season: string | null;
  group_name: string | null;
  home_team: string | null;
  away_team: string | null;
  home_team_name: string;
  away_team_name: string;
  /** Campo opcional que o serializer do catálogo não preenche hoje. */
  home_team_logo?: string | null;
  away_team_logo?: string | null;
  home_score: number;
  away_score: number;
  home_penalties: number | null;
  away_penalties: number | null;
  date: string;
  matchday: number;
  status: "scheduled" | "live" | "finished";
  postponed?: boolean;
  walkover?: Walkover | null;
  home_formation: string | null;
  away_formation: string | null;
  referee_name: string | null;
  venue_name: string | null;
  venue_city: string | null;
  home_coach: string | null;
  away_coach: string | null;
  odds_home: string | null;
  odds_draw: string | null;
  odds_away: string | null;
}

/** Comparação casa × fora de todas as estatísticas de UMA partida — mesma forma de `TeamStanding`, com `played` sempre 1. Ver `views.MatchStatsView`. */
export interface MatchStatsComparison {
  available_metrics?: string[];
  home: TeamStanding;
  away: TeamStanding;
}

export interface MatchEvent {
  id: string;
  match: string;
  type: "goal" | "own_goal" | "yellow_card" | "red_card" | "substitution" | "penalty";
  minute: number;
  team: "home" | "away";
  player_name: string;
  player: string | null;
  assist_player_name: string | null;
  description: string | null;
}

/** Uma linha de `PlayerMatchStat` — desempenho de UM jogador em UMA partida (escalação/estatísticas individuais). */
export interface PlayerMatchStatRow {
  metrics?: { key: string; label: string; value: number | string; unit: string }[];
  extra_stats?: Record<string, unknown>;
  heatmap?: { x: number; y: number }[];
  photo?: string;
  id: string;
  match: string;
  player: string | null;
  player_name: string;
  position: string;
  jersey_number: number | null;
  team: "home" | "away";
  team_name: string;
  is_starter: boolean;
  is_captain: boolean;
  minutes_played: number;
  rating: number;
  goals: number;
  assists: number;
  shots: number;
  shots_on_target: number;
  xg: number;
  xa: number;
  key_passes: number;
  passes: number;
  pass_accuracy: number;
  dribbles: number;
  dribbles_won: number;
  duels_won: number;
  big_chances: number;
  big_chances_scored: number;
  big_chances_missed: number;
  touches_in_box: number;
  offsides: number;
  saves: number;
  goals_conceded: number;
  goals_prevented: number;
  big_saves: number;
  tackles: number;
  interceptions: number;
  clearances: number;
  yellow_cards: number;
  red_cards: number;
}

export interface HeadToHead {
  retrospecto: {
    pontos: Record<string, number>;
    saldo: Record<string, number>;
    gols: Record<string, number>;
  };
  partidas: MatchListItem[];
}

/** Chave de mata-mata (copas e fases eliminatórias) — ver `apps.sofascore.transform.bracket`. */
export interface BracketParticipant { team_id: string | null; name: string; logo: string | null; winner: boolean; source_block_id: number | null }
export interface BracketBlock {
  id: number | null; order: number; finished: boolean; in_progress: boolean;
  /** Número de jogos do confronto (1 = jogo único, 2 = ida e volta). */
  legs: number;
  aggregate: { home: number | null; away: number | null; home_penalties?: number | null; away_penalties?: number | null } | null;
  participants: BracketParticipant[];
  /** IDs dos jogos (ida e volta, em ordem). */
  events: string[];
  starts_at: string | null;
}
export interface BracketRound { id: number; order: number; type: number | null; name: string; blocks: BracketBlock[] }
/** `kind`: "chave" (mata-mata principal, decisão do título) ou "playoffs" (acesso/rebaixamento — menu próprio). */
export interface BracketTree { name: string; title: string; kind?: string; rounds: BracketRound[] }
export interface Bracket { name: string; /** Como os confrontos são decididos (regulamento), quando confirmado. */ rule_note?: string; rounds: BracketRound[]; /** Todas as chaves (ex.: mata-mata e playoffs de acesso). */ trees?: BracketTree[] }

/** Resultado decretado por entidade (W.O.); ver `apps/catalog/decreed.py`. */
export interface Walkover { home_score: number; away_score: number; label: string; decided_by: string; decided_on: string; reason: string }
