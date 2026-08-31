/**
 * Catálogo de estatísticas de TIME exibíveis em tabela — usado pelo seletor
 * de colunas ("Colunas") tanto na aba Estatísticas da tela de competição
 * (`TeamStatsTable`, uma linha por time, média por jogo) quanto na aba
 * Estatísticas da página de partida (`MatchStatsPanel`, comparação casa x
 * fora de UMA partida). As duas fontes têm o mesmo formato porque o backend
 * usa a mesma função (`aggregate_standings`) para as duas — ver
 * `apps.catalog.views.CompetitionStandingsView`/`MatchStatsView`.
 *
 * `key` precisa bater exatamente com o nome do campo em `TeamStanding`
 * (backend `apps.catalog.standings.TeamStanding` / frontend
 * `types/catalog.ts`). Categorias replicam o agrupamento usado no projeto
 * antigo (`STAT_CONFIGS`), restrito às estatísticas que o novo backend
 * realmente calcula (nada é inventado aqui).
 */

export type StatCategory = "ataque" | "criacao" | "posse" | "defesa" | "goleiro" | "disciplina";

export const STAT_CATEGORY_LABEL: Record<StatCategory, string> = {
  ataque: "Ataque",
  criacao: "Criação",
  posse: "Posse",
  defesa: "Defesa",
  goleiro: "Goleiro",
  disciplina: "Disciplina",
};

export interface StatDef {
  key: string;
  label: string;
  category: StatCategory;
  /** Casas decimais na formatação — padrão 1. */
  decimals?: number;
  suffix?: string;
}

export const STAT_CATALOG: StatDef[] = [
  // ── Ataque ──
  { key: "xg", label: "Expected Goals (xG)", category: "ataque", decimals: 2 },
  { key: "shots", label: "Finalizações", category: "ataque" },
  { key: "shots_on_target", label: "Finalizações no Alvo", category: "ataque" },
  { key: "big_chances", label: "Grandes Chances", category: "ataque" },
  { key: "big_chances_scored", label: "Grandes Chances Convertidas", category: "ataque" },
  { key: "big_chances_missed", label: "Grandes Chances Perdidas", category: "ataque" },
  { key: "touches_in_box", label: "Toques na Área", category: "ataque" },

  // ── Criação ──
  { key: "accurate_crosses", label: "Cruzamentos Certos", category: "criacao" },
  { key: "corners", label: "Escanteios", category: "criacao" },
  { key: "dribbles", label: "Dribles Tentados", category: "criacao" },
  { key: "dribbles_won", label: "Dribles Certos", category: "criacao" },
  { key: "passes_final_third", label: "Passes no Terço Final", category: "criacao" },
  { key: "offsides", label: "Impedimentos", category: "criacao" },

  // ── Posse ──
  { key: "possession", label: "Posse de Bola", category: "posse", suffix: "%", decimals: 0 },
  { key: "passes", label: "Passes", category: "posse" },
  { key: "accurate_passes", label: "Passes Certos", category: "posse" },
  { key: "pass_accuracy", label: "Precisão de Passe", category: "posse", suffix: "%", decimals: 0 },
  { key: "accurate_long_balls", label: "Bolas Longas Certas", category: "posse" },

  // ── Defesa ──
  { key: "xga", label: "xG Contra (xGA)", category: "defesa", decimals: 2 },
  { key: "tackles", label: "Desarmes", category: "defesa" },
  { key: "interceptions", label: "Interceptações", category: "defesa" },
  { key: "clearances", label: "Cortes", category: "defesa" },
  { key: "ball_losses", label: "Perdas de Bola", category: "defesa" },
  { key: "duels_won", label: "Duelos Vencidos", category: "defesa" },
  { key: "fouls", label: "Faltas Cometidas", category: "defesa" },
  { key: "fouls_suffered", label: "Faltas Sofridas", category: "defesa" },

  // ── Goleiro ──
  { key: "saves", label: "Defesas", category: "goleiro" },
  { key: "goals_conceded", label: "Gols Sofridos", category: "goleiro" },
  { key: "goals_prevented", label: "Gols Evitados", category: "goleiro", decimals: 2 },
  { key: "big_saves", label: "Defesas Difíceis", category: "goleiro" },
  { key: "punches", label: "Socos", category: "goleiro" },

  // ── Disciplina ──
  { key: "yellow_cards", label: "Cartões Amarelos", category: "disciplina" },
  { key: "red_cards", label: "Cartões Vermelhos", category: "disciplina" },
];

/** Seleção padrão quando o usuário nunca escolheu colunas antes (localStorage vazio). */
export const DEFAULT_STAT_KEYS = ["xg", "xga", "possession", "shots", "shots_on_target", "corners", "fouls", "yellow_cards"];
