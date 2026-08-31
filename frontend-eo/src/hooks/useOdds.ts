import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { BettingOpportunity } from "@/types/odds";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Todas as oportunidades de valor publicadas — não há um endpoint de "datas disponíveis" no backend (o app `odds` não tem essa agregação pronta), então a navegação por data é montada no cliente a partir da lista completa (ver `Odds.tsx`), igual ao que já é feito com outras listagens do catálogo (`listarTudo`). */
export function useBettingOpportunities() {
  return useQuery({
    queryKey: ["betting-opportunities"],
    queryFn: async () => (await api.get<Pagina<BettingOpportunity>>("/odds/betting-opportunities/")).data.results,
  });
}

export function useBettingOpportunity(id: string | undefined) {
  return useQuery({
    queryKey: ["betting-opportunity", id],
    queryFn: async () => (await api.get<BettingOpportunity>(`/odds/betting-opportunities/${id}/`)).data,
    enabled: Boolean(id),
  });
}
