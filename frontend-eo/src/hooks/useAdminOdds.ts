import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { BettingOpportunity, BettingOpportunityFormInput } from "@/types/odds";
import type { MatchListItem } from "@/types/catalog";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** As partidas mais recentes do catálogo, para o formulário oferecer um vínculo opcional (`match`) em vez de só texto livre — não busca TODAS (a listagem é paginada, 25 por página), é o bastante pra cobrir o caso comum de vincular uma oportunidade recém-cadastrada. */
export function useRecentMatchesForSelect() {
  return useQuery({
    queryKey: ["admin-recent-matches"],
    queryFn: async () => (await api.get<Pagina<MatchListItem>>("/catalog/matches/")).data.results,
  });
}

export function useCreateOpportunity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: BettingOpportunityFormInput) =>
      (await api.post<BettingOpportunity>("/odds/betting-opportunities/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["betting-opportunities"] }),
  });
}

export function useUpdateOpportunity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: BettingOpportunityFormInput }) =>
      (await api.patch<BettingOpportunity>(`/odds/betting-opportunities/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["betting-opportunities"] }),
  });
}

export function useDeleteOpportunity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/odds/betting-opportunities/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["betting-opportunities"] }),
  });
}
