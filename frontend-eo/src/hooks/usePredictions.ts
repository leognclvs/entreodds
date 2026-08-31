import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { MatchPrediction, PublicPrediction } from "@/types/predictions";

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
    enabled: Boolean(userId),
  });
}
