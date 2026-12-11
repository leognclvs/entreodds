import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export type BroadcastView = "vazio" | "placar" | "estatisticas" | "lances" | "finalizacoes" | "momento" | "escalacoes";
export type BroadcastPeriod = "ALL" | "1ST" | "2ND";

export interface BroadcastOutput {
  event_id: number | null;
  view: BroadcastView;
  period: BroadcastPeriod;
  stats: string[];
  title: string;
}

export interface BroadcastTeam { id: number | null; name: string; short: string; logo: string | null; color: string | null }
export interface BroadcastStat { key: string; label: string; group: string | null; home: string | number | null; away: string | number | null; home_value: number | null; away_value: number | null }
export interface BroadcastIncident { id: number | null; type: string; detail: string | null; minute: number; added: number | null; side: "home" | "away"; player: string; other: string | null; home_score: number | null; away_score: number | null; cancelled: boolean }
export interface BroadcastShot { id: number | null; minute: number | null; side: "home" | "away"; player: string; type: string | null; xg: number | null; x: number; y: number }
export interface BroadcastPlayer { name: string; number: string | number | null; position: string | null; starter: boolean; rating: number | null; minutes: number | null }

export interface BroadcastMatch {
  event_id: number;
  competition: string;
  round: number | null;
  starts_at: number | null;
  status: "scheduled" | "live" | "finished";
  status_text: string | null;
  clock: string | null;
  home: BroadcastTeam;
  away: BroadcastTeam;
  score: { home: number | null; away: number | null; home_penalties: number | null; away_penalties: number | null };
  venue: string | null;
  referee: string | null;
  periods: { period: string; stats: BroadcastStat[] }[];
  incidents: BroadcastIncident[];
  shots: BroadcastShot[];
  momentum: { minute: number; value: number }[];
  lineups: Record<"home" | "away", { formation: string | null; players: BroadcastPlayer[] }>;
  freshness: Record<string, string>;
}

export interface BroadcastData { output: BroadcastOutput; match: BroadcastMatch | null; server_time: string }

export interface BroadcastPanel {
  control: { running?: boolean; scope?: "all" | "on_air"; cadence?: number; started_at?: string; expires_at?: string; max_requests?: number };
  status: { state?: string; requests?: number; live?: number; finishing?: number; last_ok?: string | null; last_error?: string };
  online: boolean;
  blocked_until: string | null;
  output: BroadcastOutput;
  server_time: string;
}

export interface BroadcastListItem {
  event_id: number;
  date: string;
  competition: string;
  brazilian: boolean;
  status: "scheduled" | "live" | "finished";
  clock: string | null;
  home: string;
  away: string;
  home_score: number | null;
  away_score: number | null;
  home_logo: string | null;
  away_logo: string | null;
}

/** Janela de saída (pública): consulta a cada 2 s, inclusive com a janela em segundo plano (captura do OBS). */
export function useBroadcastOutput() {
  return useQuery({
    queryKey: ["broadcast", "output"],
    queryFn: async () => (await api.get<BroadcastData>("/sofascore/broadcast/output/")).data,
    refetchInterval: 2_000,
    refetchIntervalInBackground: true,
    retry: false,
  });
}

export function useBroadcastPanel() {
  return useQuery({
    queryKey: ["broadcast", "panel"],
    queryFn: async () => (await api.get<BroadcastPanel>("/sofascore/broadcast/panel/")).data,
    refetchInterval: 3_000,
    refetchIntervalInBackground: true,
    retry: false,
  });
}

export function useBroadcastMatches() {
  return useQuery({
    queryKey: ["broadcast", "matches"],
    queryFn: async () => (await api.get<BroadcastPanel & { matches: BroadcastListItem[] }>("/sofascore/broadcast/panel/?matches=1")).data.matches,
    refetchInterval: 15_000,
  });
}

export type BroadcastAction =
  | { action: "start"; scope: "all" | "on_air"; cadence: number; hours: number }
  | { action: "stop" }
  | { action: "output"; changes: Partial<BroadcastOutput> };

export function useBroadcastAction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (body: BroadcastAction) => (await api.post<BroadcastPanel>("/sofascore/broadcast/panel/", body)).data,
    onSuccess: (data) => {
      client.setQueryData(["broadcast", "panel"], data);
      void client.invalidateQueries({ queryKey: ["broadcast", "output"] });
    },
  });
}
