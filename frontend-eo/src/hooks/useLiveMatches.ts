import { useQuery } from "@tanstack/react-query";

import { api, API_BASE_URL } from "@/lib/api";
import type { MatchListItem } from "@/types/catalog";

interface Cacheado<T> {
  data: T;
  fetched_at: string | null;
  stale: boolean;
}

const STORAGE_KEY = `eo-live-matches:${API_BASE_URL}`;
function savedSnapshot(): Cacheado<MatchListItem[]> | undefined {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    if (value && Array.isArray(value.data) && value.data.every((match: MatchListItem) => typeof match.id === "string" && typeof match.home_team_name === "string" && typeof match.away_team_name === "string")) return value;
  } catch { /* Storage may be disabled. The network query still works. */ }
}

/**
 * Partidas em andamento agora (faixa "AO VIVO" no topo da Home), do
 * Sofascore via `apps.sofascore` (`/livescores/`, filtrado pelas ligas
 * rastreadas. Conserva o último snapshot até confirmação do encerramento.
 * O `refetchInterval` de 5s mantém
 * placar e status quase em tempo real sem WebSocket.
 */
export function useLiveMatches() {
  const query = useQuery({
    queryKey: ["sofascore", "livescores"],
    initialData: savedSnapshot,
    initialDataUpdatedAt: 0,
    queryFn: async () => {
      const response = (await api.get<Cacheado<MatchListItem[]>>("/sofascore/livescores/")).data;
      try { localStorage.setItem(STORAGE_KEY, JSON.stringify(response)); } catch { /* Optional offline snapshot. */ }
      return response;
    },
    staleTime: 2_000,
    refetchInterval: 5_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    retry: false,
  });
  const snapshot = query.data;
  return { ...query, data: snapshot?.data.filter(match => match.status === "live") ?? [] };
}
