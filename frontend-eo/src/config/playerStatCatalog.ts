/**
 * Catálogo de estatísticas de JOGADOR exibíveis em tabela — usado pelo
 * seletor de colunas da tabela "Por Competição/Temporada" da página do
 * jogador (`PlayerPage`). Espelha `apps.catalog.serializers.
 * PlayerCompetitionStatsSerializer` (que por sua vez cobre TODOS os campos
 * numéricos de `PlayerMatchStat` — geral/ataque, criação/posse, defesa,
 * goleiro e disciplina).
 *
 * Separado de `statCatalog.ts` (estatísticas de TIME) porque os dois têm
 * campos com nomes diferentes (ex.: jogador tem `key_passes`/`duels_won_pct`,
 * que não existem na agregação por time).
 */

export type PlayerStatCategory = "ataque" | "criacao" | "defesa" | "goleiro" | "disciplina";

export const PLAYER_STAT_CATEGORY_LABEL: Record<PlayerStatCategory, string> = {
  ataque: "Ataque",
  criacao: "Criação / Posse",
  defesa: "Defesa",
  goleiro: "Goleiro",
  disciplina: "Disciplina",
};

export interface PlayerStatDef {
  key: string;
  label: string;
  category: PlayerStatCategory;
  decimals?: number;
  suffix?: string;
}

export const PLAYER_STAT_CATALOG: PlayerStatDef[] = [
  // ── Ataque ──
  { key: "goals", label: "Gols", category: "ataque" },
  { key: "assists", label: "Assistências", category: "ataque" },
  { key: "xg", label: "xG", category: "ataque", decimals: 2 },
  { key: "xa", label: "xA", category: "ataque", decimals: 2 },
  { key: "shots", label: "Finalizações", category: "ataque" },
  { key: "shots_on_target", label: "No Alvo", category: "ataque" },
  { key: "big_chances", label: "Grandes Chances", category: "ataque" },
  { key: "big_chances_scored", label: "GC Convertidas", category: "ataque" },
  { key: "big_chances_missed", label: "GC Perdidas", category: "ataque" },
  { key: "touches_in_box", label: "Toques na Área", category: "ataque" },
  { key: "offsides", label: "Impedimentos", category: "ataque" },

  // ── Criação / Posse ──
  { key: "key_passes", label: "Passes-Chave", category: "criacao" },
  { key: "passes", label: "Passes", category: "criacao" },
  { key: "accurate_passes", label: "Passes Certos", category: "criacao" },
  { key: "pass_accuracy", label: "Precisão", category: "criacao", suffix: "%", decimals: 0 },
  { key: "accurate_crosses", label: "Cruzamentos Certos", category: "criacao" },
  { key: "accurate_long_balls", label: "Bolas Longas Certas", category: "criacao" },
  { key: "passes_final_third", label: "Passes Terço Final", category: "criacao" },
  { key: "dribbles", label: "Dribles Tentados", category: "criacao" },
  { key: "dribbles_won", label: "Dribles Certos", category: "criacao" },
  { key: "duels_won", label: "Duelos Vencidos", category: "criacao" },
  { key: "duels_won_pct", label: "% Duelos", category: "criacao", suffix: "%", decimals: 0 },
  { key: "aerial_duels_won_pct", label: "% Duelos Aéreos", category: "criacao", suffix: "%", decimals: 0 },

  // ── Defesa ──
  { key: "tackles", label: "Desarmes", category: "defesa" },
  { key: "interceptions", label: "Interceptações", category: "defesa" },
  { key: "clearances", label: "Cortes", category: "defesa" },
  { key: "ball_losses", label: "Perdas de Bola", category: "defesa" },
  { key: "fouls_committed", label: "Faltas Cometidas", category: "defesa" },
  { key: "fouls_suffered", label: "Faltas Sofridas", category: "defesa" },

  // ── Goleiro ──
  { key: "saves", label: "Defesas", category: "goleiro" },
  { key: "goals_conceded", label: "Gols Sofridos", category: "goleiro" },
  { key: "goals_prevented", label: "Gols Evitados", category: "goleiro", decimals: 2 },
  { key: "big_saves", label: "Defesas Difíceis", category: "goleiro" },
  { key: "punches", label: "Socos", category: "goleiro" },

  // ── Disciplina ──
  { key: "yellow_cards", label: "Amarelos", category: "disciplina" },
  { key: "red_cards", label: "Vermelhos", category: "disciplina" },
];

/** Seleção padrão da tabela "Por Competição/Temporada" — as estatísticas mais lidas primeiro, o resto fica um clique de distância no "Colunas". */
export const DEFAULT_PLAYER_STAT_KEYS = ["goals", "assists", "xg", "xa", "shots", "passes", "pass_accuracy", "tackles"];
