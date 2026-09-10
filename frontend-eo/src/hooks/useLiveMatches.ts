import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { MatchListItem } from "@/types/catalog";

interface Cacheado<T> {
  data: T;
  fetched_at: string | null;
  stale: boolean;
}

/**
 * Partidas em andamento agora (faixa "AO VIVO" no topo da Home), da
 * SportMonks via `apps.sportmonks` (`/livescores/inplay`, filtrado pelas
 * ligas rastreadas, cache de 45s no backend). O `refetchInterval` de 30s
 * mantém placar e status quase em tempo real sem WebSocket.
 *
 * A coleta em si (refresh do detalhe de cada jogo vivo) é feita pelo cron
 * `manage.py sync_live` no backend — ver docstring do comando.
 */
export function useLiveMatches() {
  return useQuery({
    queryKey: ["sportmonks", "livescores"],
    queryFn: async () =>
      (await api.get<Cacheado<MatchListItem[]>>("/sportmonks/livescores/")).data.data,
    refetchInterval: 30_000,
  });
}
