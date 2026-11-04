import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/lib/api";
import { records, studioError, type Choice } from "@/hooks/useStudio";

export interface Config {
  kind: string;
  entities: string[];
  venue: string;
  period: string;
  last_matches: number;
  min_minutes: number;
  metric: string;
  rolling_window: number;
  competition?: string;
  season?: string;
  opponent?: string;
  position?: string;
  date_from?: string;
  date_to?: string;
}
export interface Metric { key: string; label: string; average: number; total: number | null; samples: number }
export interface SeriesPoint { date: string; value: number | null; moving_average: number | null }
export interface Profile { id: string; name: string; matches: number; metrics: Metric[]; series: SeriesPoint[] }
export interface AnalysisResult { profiles: Profile[]; methodology: string }
export interface Study { id: string; title: string; config: Config }
export interface Watch { id: string; kind: string; team: string | null; player: string | null; metric_key: string; threshold: number | null }
export interface Notice { id: string; title: string; body: string; target: string; read_at: string | null }
export interface Forecast {
  available: boolean;
  reason?: string;
  columns?: { id: string; label: string }[];
  teams?: { team_id: string; probabilities: Record<string, number>; certainties?: Record<string, { value: number }> }[];
  table?: { team_id: string; team_name?: string; position: number; points: number; played: number }[];
  notes?: string[];
}

export const INITIAL: Config = { kind: "teams", entities: [], venue: "all", period: "ALL", last_matches: 20, min_minutes: 0, metric: "goals_for", rolling_window: 5 };

/** Um tom por perfil comparado — o mesmo no gráfico, nos cartões e nas chips. */
export const PALETTE = ["#059669", "#2563eb", "#d97706", "#9333ea"];
export const MAX_PERFIS = 4;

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
  return [...METRICAS_TIME, ...METRICAS_JOGADOR].find((m) => m.id === key)?.name ?? key;
}

export function formatarNumero(valor: number | null | undefined, casas = 2): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "—";
  return valor.toLocaleString("pt-BR", { maximumFractionDigits: casas });
}

export function forecastPercent(value: number, result: Forecast, teamId: string, column: string): string {
  const proof = result.teams?.find((t) => String(t.team_id) === String(teamId))?.certainties?.[column];
  if (proof) return `${proof.value * 100}`;
  return value < 0.001 ? "<0,1" : value > 0.999 ? ">99,9" : (value * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 });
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
