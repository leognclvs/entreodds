import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { ModelVersion, PredictionSettings, PredictionSettingsFormInput } from "@/types/predictions";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** A configuração viva do motor — pública (o próprio motor de previsão a lê para gerar mercados), mas só staff pode alterar. */
export function usePredictionSettings() {
  return useQuery({
    queryKey: ["prediction-settings"],
    queryFn: async () => (await api.get<PredictionSettings>("/predictions/settings/")).data,
  });
}

/** Cada PATCH cria automaticamente um novo `ModelVersion` (ver `views.PredictionSettingsView.patch`) — este hook só faz o PATCH; a lista de versões é invalidada junto para o histórico atualizar sem precisar de F5. */
export function useUpdatePredictionSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: PredictionSettingsFormInput) =>
      (await api.patch<PredictionSettings>("/predictions/settings/", input)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prediction-settings"] });
      queryClient.invalidateQueries({ queryKey: ["model-versions"] });
    },
  });
}

export function useModelVersions() {
  return useQuery({
    queryKey: ["model-versions"],
    queryFn: async () => (await api.get<Pagina<ModelVersion>>("/predictions/model-versions/")).data.results,
  });
}
