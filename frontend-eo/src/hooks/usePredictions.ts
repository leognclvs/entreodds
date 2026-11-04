import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { api } from "@/lib/api";
import type { CreatePublicPredictionInput, MatchPrediction, PublicPrediction } from "@/types/predictions";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Roda o motor de previsão (`apps.predictions.engine`) para uma partida real do catálogo — coleta o histórico dos dois times e devolve os mercados/probabilidades. 404 é uma resposta válida (histórico insuficiente), então não tenta de novo. */
export function useMatchPrediction(matchId: string | undefined) {
  return useQuery({
    queryKey: ["match-prediction", matchId],
    queryFn: async () => (await api.get<MatchPrediction>(`/predictions/matches/${matchId}/predict/`)).data,
    enabled: Boolean(matchId),
    retry: false,
  });
}

/** Histórico de palpites públicos de UM usuário — alimenta os gráficos de evolução de lucro/acerto por mercado da página de perfil. */
export function usePublicPredictionsByUser(userId: string | undefined) {
  return useQuery({
    queryKey: ["public-predictions", userId],
    queryFn: async () =>
      (await api.get<Pagina<PublicPrediction>>("/calculators/public-predictions/", { params: { user: userId } })).data.results,
    enabled: legacyGamesEnabled && Boolean(userId),
  });
}

/** Um palpite público de UMA partida — usado pra saber se o usuário logado já palpitou nela (evita duplicar, o backend também recusa). */
export function useMinhasPredictionsDaPartida(sm_fixture_id: string | undefined, meuUserId: string | undefined) {
  return useQuery({
    queryKey: ["public-predictions", "fixture", sm_fixture_id, meuUserId],
    queryFn: async () =>
      (
        await api.get<Pagina<PublicPrediction>>("/calculators/public-predictions/", {
          params: { sm_fixture_id, user: meuUserId },
        })
      ).data.results,
    enabled: legacyGamesEnabled && Boolean(sm_fixture_id && meuUserId),
  });
}

/**
 * Registra um palpite público a partir de uma seleção mostrada na aba
 * Previsões da página de uma partida — ver
 * `apps.calculators.services.place_public_prediction`. A odd usada é a da
 * própria previsão (`fair_odd`), não a de nenhuma casa de apostas: o
 * palpite público mede acerto do PRÓPRIO usuário contra o modelo, com a
 * odd "difícil = vale mais pontos" (ver `apps.liga.services.registrar_pontos`).
 */
export function useCreatePublicPrediction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CreatePublicPredictionInput) =>
      (await api.post<PublicPrediction>("/calculators/public-predictions/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["public-predictions"] }),
  });
}
