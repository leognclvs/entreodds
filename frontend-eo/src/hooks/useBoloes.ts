import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { api } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type {
  Bolao,
  BolaoFormInput,
  BolaoMatch,
  BolaoParticipant,
  BolaoPrediction,
  PlaceBolaoPredictionInput,
  PuxarPartidasResultado,
} from "@/types/boloes";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarTudo<T>(url: string, params?: Record<string, unknown>): Promise<T[]> {
  const { data } = await api.get<Pagina<T>>(url, { params });
  return data.results;
}

export function useBoloes(status?: string) {
  return useQuery({
    queryKey: ["boloes", status],
    enabled: legacyGamesEnabled,
    queryFn: () => listarTudo<Bolao>("/boloes/boloes/", status ? { status } : undefined),
  });
}

export function useBolao(id: string | undefined) {
  return useQuery({
    queryKey: ["bolao", id],
    queryFn: async () => (await api.get<Bolao>(`/boloes/boloes/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useBolaoMatches(bolaoId: string | undefined) {
  return useQuery({
    queryKey: ["bolao-matches", bolaoId],
    queryFn: () => listarTudo<BolaoMatch>("/boloes/matches/", { bolao: bolaoId }),
    enabled: Boolean(bolaoId),
  });
}

export function useBolaoParticipants(bolaoId: string | undefined) {
  return useQuery({
    queryKey: ["bolao-participants", bolaoId],
    queryFn: () => listarTudo<BolaoParticipant>("/boloes/participants/", { bolao: bolaoId }),
    enabled: Boolean(bolaoId),
  });
}

/** Se o usuário logado já é participante deste bolão (pra mostrar/esconder o botão "Entrar"). */
export function useMyBolaoParticipation(bolaoId: string | undefined) {
  const { profile } = useAuth();
  return useQuery({
    queryKey: ["bolao-participants", bolaoId, "me", profile?.user],
    queryFn: async () => {
      const resultados = await listarTudo<BolaoParticipant>("/boloes/participants/", { bolao: bolaoId, user: profile?.user });
      return resultados[0] ?? null;
    },
    enabled: Boolean(bolaoId && profile?.user),
  });
}

/** Meus palpites neste bolão — usado pra saber quais mercados eu já apostei (desabilitar o formulário) sem precisar carregar os palpites de todo mundo. */
export function useMyBolaoPredictions(bolaoId: string | undefined) {
  const { profile } = useAuth();
  return useQuery({
    queryKey: ["bolao-predictions", bolaoId, profile?.user],
    queryFn: () => listarTudo<BolaoPrediction>("/boloes/predictions/", { bolao: bolaoId, user: profile?.user }),
    enabled: Boolean(bolaoId && profile?.user),
  });
}

export function useJoinBolao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (bolaoId: string) => (await api.post<BolaoParticipant>(`/boloes/boloes/${bolaoId}/entrar/`)).data,
    onSuccess: (_d, bolaoId) => queryClient.invalidateQueries({ queryKey: ["bolao-participants", bolaoId] }),
  });
}

export function useCreateBolao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: BolaoFormInput) => (await api.post<Bolao>("/boloes/boloes/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["boloes"] }),
  });
}

/** Puxa partidas reais do catálogo pra dentro do bolão, com odds geradas pelo motor de previsão (só staff — ver `apps.boloes.services.pull_matches_into_bolao`). */
export function usePullMatchesIntoBolao(bolaoId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (matchIds: string[]) =>
      (await api.post<PuxarPartidasResultado>(`/boloes/boloes/${bolaoId}/puxar-partidas/`, { match_ids: matchIds })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bolao-matches", bolaoId] }),
  });
}

export function usePlaceBolaoPrediction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: PlaceBolaoPredictionInput) => (await api.post<BolaoPrediction>("/boloes/predictions/", input)).data,
    onSuccess: (prediction) => {
      queryClient.invalidateQueries({ queryKey: ["bolao-predictions", prediction.bolao] });
      queryClient.invalidateQueries({ queryKey: ["bolao-participants", prediction.bolao] });
    },
  });
}

// ─── Admin ───────────────────────────────────────────────────────────────────
// `BolaoViewSet`/`BolaoMatchViewSet` já são `IsStaffOrReadOnly` no backend —
// staff pode editar/apagar QUALQUER bolão, não só os que criou.

export function useUpdateBolao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: Partial<Bolao> }) => (await api.patch<Bolao>(`/boloes/boloes/${id}/`, input)).data,
    onSuccess: (bolao) => {
      queryClient.invalidateQueries({ queryKey: ["boloes"] });
      queryClient.invalidateQueries({ queryKey: ["bolao", bolao.id] });
    },
  });
}

export function useDeleteBolao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/boloes/boloes/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["boloes"] }),
  });
}

/** Encerra o bolão e devolve o ranking final — dispara distribuição de prêmios em Tackle (`apps.billing`, via sinal). */
export function useFinalizeBolao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (bolaoId: string) => (await api.post<BolaoParticipant[]>(`/boloes/boloes/${bolaoId}/finalizar/`)).data,
    onSuccess: (_ranking, bolaoId) => {
      queryClient.invalidateQueries({ queryKey: ["boloes"] });
      queryClient.invalidateQueries({ queryKey: ["bolao", bolaoId] });
      queryClient.invalidateQueries({ queryKey: ["bolao-participants", bolaoId] });
    },
  });
}

/** Resolve TODOS os palpites pendentes de UM mercado de uma partida do bolão de uma vez, a partir do resultado real — ver `apps.boloes.services.resolve_bolao_market`. */
export function useResolveBolaoMarket(bolaoId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ matchId, marketId, winningOutcomeLabel }: { matchId: string; marketId: string; winningOutcomeLabel: string | null }) =>
      (
        await api.post<{ resolvidos: number }>(`/boloes/matches/${matchId}/resolver-mercado/`, {
          market_id: marketId,
          winning_outcome_label: winningOutcomeLabel,
        })
      ).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["bolao-matches", bolaoId] });
      queryClient.invalidateQueries({ queryKey: ["bolao-participants", bolaoId] });
      queryClient.invalidateQueries({ queryKey: ["bolao-predictions", bolaoId] });
    },
  });
}
