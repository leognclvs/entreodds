import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { MatchListItem } from "@/types/catalog";

interface Cacheado<T> {
  data: T;
  fetched_at: string | null;
  stale: boolean;
}

/**
 * Partidas em andamento agora (faixa "AO VIVO" no topo da Home), do
 * Sofascore via `apps.sofascore` (`/livescores/`, filtrado pelas ligas
 * rastreadas, cache de 45s no backend). O `refetchInterval` de 30s mantém
 * placar e status quase em tempo real sem WebSocket.
 */
export function useLiveMatches() {
  return useQuery({
    queryKey: ["sofascore", "livescores"],
    queryFn: async () => {
      const response = (await api.get<Cacheado<MatchListItem[]>>("/sofascore/livescores/")).data;
      return response.stale ? [] : response.data.filter(match => match.status === "live");
    },
    staleTime: 10_000,
    refetchInterval: 15_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    retry: false,
  });
}
