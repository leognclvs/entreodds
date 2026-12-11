import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/lib/api";
import { records, studioError, type Choice } from "@/hooks/useStudio";

export interface Config {
  kind: string;
  entities: string[];
  entity_scopes?: Record<string, ProfileScope>;
  venue: string;
  period: string;
  last_matches: number | null;
  min_minutes: number;
  metric: string;
  rolling_window: number;
  competition?: string;
  competition_type?: string;
  season?: string;
  opponent?: string;
  position?: string;
  date_from?: string;
  date_to?: string;
}
export interface ProfileScope { competition: string | null; season: string | null; competition_type: string | null; label: string }
export interface Metric { key: string; label: string; unit?: string; average: number; total: number | null; samples: number }
export interface SeriesPoint { date: string; value: number | null; moving_average: number | null }
export type StatusComparacao = "ok" | "sem_variacao" | "amostra_insuficiente" | "cobertura_baixa" | "grupo_pequeno";
/** Uma métrica de um perfil comparada com os pares da competição (média por jogo, σ amostral, z, percentil por posto médio, IC95% da média). */
export interface MetricaComparada {
  status: StatusComparacao;
  samples: number; games: number; coverage: number; small_sample: boolean; direction: "higher" | "lower" | "neutral";
  /** "zero": contagem ausente em jogo com estatísticas vale 0 (cobertura = jogos com estatísticas); "sem_dado": ausente fica de fora. */
  absent_rule?: "zero" | "sem_dado";
  /** Posição entre os pares (1 = melhor; nas métricas neutras, do maior para o menor) e se há empate. */
  position?: number; tie?: boolean;
  value?: number; peers?: number; peer_mean?: number; peer_sd?: number; z?: number | null; percentile?: number; ci95?: [number, number] | null;
}
export interface Comparison { available: boolean; reason: string | null; peer_label: string; min_peers: number; min_games: number; data_until: string | null; metrics: Record<string, MetricaComparada> }
/** Sequência de jogos seguidos (só placar). `current` termina no último jogo; `best` é a maior do recorte (empate: a mais recente). */
export interface BlocoSequencia { length: number; start: string | null; end: string | null }
export interface Sequencias {
  games: number; data_until: string | null;
  items: { key: string; label: string; current: BlocoSequencia; best: BlocoSequencia }[];
}
export interface Profile { id: string; name: string; context?: string; matches: number; metrics: Metric[]; series: SeriesPoint[]; comparison?: Comparison; sequences?: Sequencias }
/** Cartão de destaque da competição; `neutral` = métrica sem juízo de valor (sem o rótulo "melhor"). */
export interface CartaoDestaque {
  key: string; title: string; available: boolean; reason?: string;
  kind?: "team" | "player"; neutral?: boolean; unit?: string; format?: "decimal" | "int" | "percent"; value?: number; note?: string | null;
  owners: { id: string; name: string; team: string; games: number; samples: number }[];
}
export interface DestaquesResultado { games: number; teams: number; data_until: string | null; cards: CartaoDestaque[]; notes: string[] }
export interface AnalysisResult { profiles: Profile[]; methodology: string; data_until?: string | null; comparison_notes?: string[] }

/** "24/11": dia e mês do último jogo encerrado do recorte, no horário de Brasília. */
export function formatarDataAte(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", timeZone: "America/Sao_Paulo" });
}
/** Relação entre duas métricas (Pearson, Spearman, IC95% de Fisher, reta de ajuste). Abaixo de `min_pairs` pares só há o gráfico. */
export interface RelacaoEstatisticas {
  n: number; status: "ok" | "poucos_pares" | "constante"; reason: string | null;
  pearson: number | null; spearman: number | null; pearson_ci: [number, number] | null; spearman_ci: [number, number] | null;
  low_precision: boolean; divergence: boolean; line: { a: number; b: number; x0: number; x1: number } | null;
}
export interface RelacaoPerfil extends RelacaoEstatisticas {
  id: string; name: string; context: string; games: number; x_games: number; y_games: number; pairs: number; discarded: number;
  points: { label: string; x: number; y: number }[];
}
export interface RelacaoResultado {
  mode: "game" | "teams"; kind: string; x: { key: string; label: string }; y: { key: string; label: string };
  profiles: RelacaoPerfil[];
  league: (RelacaoEstatisticas & { teams: number; pairs: number; discarded: number; points: { id: string; label: string; x: number; y: number; selected: boolean }[] }) | null;
  mechanical: boolean; min_pairs: number; low_precision_below: number; divergence_above: number; data_until: string | null; notes: string[];
}
export interface Study { id: string; title: string; config: Config }
export interface Watch { id: string; kind: string; team: string | null; player: string | null; metric_key: string; threshold: number | null }
export interface Notice { id: string; title: string; body: string; target: string; read_at: string | null }
export interface Forecast {
  available: boolean;
  simulations?: number;
  reason?: string;
  columns?: { id: string; label: string }[];
  teams?: { team_id: string; probabilities: Record<string, number>; certainties?: Record<string, { value: number }> }[];
  table?: { team_id: string; team_name?: string; position: number; points: number; played: number }[];
  notes?: string[];
}

export const INITIAL: Config = { kind: "teams", entities: [], venue: "all", period: "ALL", last_matches: 20, min_minutes: 0, metric: "goals_for", rolling_window: 5 };

/** Um tom por perfil comparado — o mesmo no gráfico, nos cartões e nas chips. */
export const PALETTE = ["#059669", "#2563eb", "#d97706", "#9333ea"];
export const corPerfil = (index: number) => PALETTE[index] ?? `hsl(${Math.round(index * 137.508) % 360} 65% 38%)`;

export const METRICAS_CAMPEONATO: Choice[] = [
  { id: "goals_total", name: "Gols por jogo" },
  { id: "home_goals", name: "Gols dos mandantes" },
  { id: "away_goals", name: "Gols dos visitantes" },
  { id: "expectedGoals", name: "Gols esperados (xG) por jogo" },
  { id: "totalShots", name: "Finalizações por jogo" },
  { id: "cornerKicks", name: "Escanteios por jogo" },
];
/** Métricas do ranking de times (chaves das estatísticas do jogo; "menos é melhor" nos gols sofridos, faltas e cartões). */
export const METRICAS_RANKING_TIME: Choice[] = [
  { id: "goals_for", name: "Gols marcados" },
  { id: "goals_against", name: "Gols sofridos" },
  { id: "expectedGoals", name: "Gols esperados (xG)" },
  { id: "totalShots", name: "Finalizações" },
  { id: "shotsOnGoal", name: "Finalizações no alvo" },
  { id: "bigChanceCreated", name: "Grandes chances criadas" },
  { id: "ballPossession", name: "Posse de bola (%)" },
  { id: "passes", name: "Passes" },
  { id: "accuratePasses", name: "Passes certos" },
  { id: "cornerKicks", name: "Escanteios" },
  { id: "interceptionWon", name: "Interceptações" },
  { id: "totalClearance", name: "Cortes" },
  { id: "goalkeeperSaves", name: "Defesas do goleiro" },
  { id: "fouls", name: "Faltas cometidas" },
  { id: "yellowCards", name: "Cartões amarelos" },
  { id: "redCards", name: "Cartões vermelhos" },
  { id: "offsides", name: "Impedimentos" },
];
export const METRICAS_RANKING_JOGADOR: Choice[] = [
  { id: "rating", name: "Nota" },
  { id: "goals", name: "Gols" },
  { id: "goalAssist", name: "Assistências" },
  { id: "expectedGoals", name: "Gols esperados (xG)" },
  { id: "expectedAssists", name: "Assistências esperadas (xA)" },
  { id: "totalShots", name: "Finalizações" },
  { id: "keyPass", name: "Passes decisivos" },
  { id: "bigChanceCreated", name: "Grandes chances criadas" },
  { id: "touches", name: "Toques na bola" },
  { id: "totalPass", name: "Passes" },
  { id: "accuratePass", name: "Passes certos" },
  { id: "totalTackle", name: "Desarmes" },
  { id: "wonTackle", name: "Desarmes ganhos" },
  { id: "interceptionWon", name: "Interceptações" },
  { id: "totalClearance", name: "Cortes" },
  { id: "duelWon", name: "Duelos ganhos" },
  { id: "aerialWon", name: "Duelos aéreos ganhos" },
  { id: "ballRecovery", name: "Recuperações de bola" },
  { id: "wasFouled", name: "Faltas sofridas" },
  { id: "fouls", name: "Faltas cometidas" },
  { id: "saves", name: "Defesas" },
];
export interface RankingItem {
  rank: number; id: string; name: string; team: string; value: number; average: number; total: number; per90: number | null;
  samples: number; games: number; coverage: number; minutes: number | null; small_sample: boolean;
}
export interface RankingResult {
  kind: "teams" | "players"; metric: string; mode: "average" | "total" | "per90"; order: "desc" | "asc"; top: number; direction: "higher" | "lower" | "neutral";
  absent_rule: "zero" | "sem_dado";
  items: RankingItem[]; ranked: number; considered: number; excluded: number; excluded_missing: number; excluded_sample: number;
  minimums: { games: number; minutes: number | null }; data_until: string | null; notes: string[];
}
export const metricaInicial = (kind: string) => kind === "competitions" ? "goals_total" : kind === "players" ? "rating" : "goals_for";

export const METRICAS_TIME: Choice[] = [
  { id: "goals_for", name: "Gols marcados" },
  { id: "goals_against", name: "Gols sofridos" },
  { id: "expectedGoals", name: "Gols esperados (xG)" },
  { id: "totalShots", name: "Finalizações" },
  { id: "ballPossession", name: "Posse de bola (%)" },
  { id: "cornerKicks", name: "Escanteios" },
];
export const METRICAS_JOGADOR: Choice[] = [
  { id: "rating", name: "Nota" },
  { id: "goals", name: "Gols" },
  { id: "expectedGoals", name: "Gols esperados (xG)" },
  { id: "totalShots", name: "Finalizações" },
];

export function nomeMetrica(_kind: string, key: string): string {
  const choices = _kind === "competitions" ? METRICAS_CAMPEONATO : _kind === "players" ? METRICAS_JOGADOR : METRICAS_TIME;
  return choices.find((m) => m.id === key)?.name ?? [...METRICAS_RANKING_TIME, ...METRICAS_RANKING_JOGADOR].find((m) => m.id === key)?.name ?? key;
}

export function formatarNumero(valor: number | null | undefined, casas = 2): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "—";
  return valor.toLocaleString("pt-BR", { maximumFractionDigits: casas });
}

/** Probabilidade em %, com 2 casas decimais (o dado fica sem arredondar; só a exibição arredonda). Provas matemáticas mostram 0,00 e 100,00. */
export function forecastPercent(value: number, result: Forecast, teamId: string, column: string): string {
  const proof = result.teams?.find((t) => String(t.team_id) === String(teamId))?.certainties?.[column];
  const pct = (proof ? proof.value : value) * 100;
  const texto = pct.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (!proof && pct > 0 && texto === "0,00") return "<0,01";
  if (!proof && pct < 100 && texto === "100,00") return ">99,99";
  return texto;
}

/** Executa uma ação assíncrona controlando "ocupado", erro e mensagem de sucesso. */
export function useRunner() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
    } catch (e) {
      setError(studioError(e));
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, message, setMessage, run };
}

export function useSaved(owner: unknown, enabled: boolean) {
  return useQuery({ queryKey: ["studio-owned", owner, "saved"], enabled, queryFn: async () => records<Study>((await api.get("/studio/studies/")).data) });
}
export function useWatches(owner: unknown, enabled: boolean) {
  return useQuery({ queryKey: ["studio-owned", owner, "watches"], enabled, queryFn: async () => records<Watch>((await api.get("/studio/watches/")).data) });
}
export function useNotices(owner: unknown, enabled: boolean) {
  return useQuery({
    queryKey: ["studio-owned", owner, "notices"],
    enabled,
    refetchInterval: 30000,
    queryFn: async () => records<Notice>((await api.get("/studio/notices/")).data),
  });
}
