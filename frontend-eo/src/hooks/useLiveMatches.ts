import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { MatchListItem } from "@/types/match";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarPartidasAoVivo(): Promise<MatchListItem[]> {
  const { data } = await api.get<Pagina<MatchListItem>>("/catalog/matches/", {
    params: { status: "live" },
  });
  return data.results;
}

/**
 * Partidas em andamento agora, para a faixa "AO VIVO" no topo da Home (ver
 * `components/home/LiveGamesSection.tsx`). `refetchInterval` faz o React
 * Query buscar de novo automaticamente a cada 30s, sem precisar de nenhum
 * WebSocket — placar e status ficam "quase" em tempo real com o mínimo de
 * complexidade possível.
 */
export function useLiveMatches() {
  return useQuery({
    queryKey: ["matches", "live"],
    queryFn: listarPartidasAoVivo,
    refetchInterval: 30_000,
  });
}
