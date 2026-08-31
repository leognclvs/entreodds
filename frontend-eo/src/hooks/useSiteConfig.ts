import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

/** Pesos das 5 sub-notas da fórmula de reputação (ver `apps.social.services.recalculate_user_stats`) — soma esperada = 1.0, mas não é validada no backend (staff pode experimentar outras distribuições). */
export interface ReputationWeights {
  roi: number;
  odds: number;
  consistency: number;
  tenure: number;
  recent: number;
}

/** Reputação (0-100) mínima pra cada faixa — `bronze` é sempre o piso implícito (não listado, ver `_categoria_por_reputacao`). */
export interface ReputationThresholds {
  prata: number;
  ouro: number;
  platina: number;
  diamante: number;
  mestre: number;
  elite: number;
  lendario: number;
}

/** Subconjunto de `apps.accounts.models.DEFAULT_SITE_CONFIG` usado pelo frontend — o `config` de verdade é um JSON livre, isto só tipa os campos que o site consome. */
export interface SiteConfigData {
  siteName: string;
  institutionalText: string;
  followedCompetitions: string[];
  categories: string[];
  maintenanceMode: boolean;
  registrationInviteOnly: boolean;
  reputation_weights: ReputationWeights;
  reputation_min_predictions: number;
  reputation_thresholds: ReputationThresholds;
}

export interface SiteConfigResponse {
  config: SiteConfigData;
  updated_at: string;
}

export function useSiteConfig() {
  return useQuery({
    queryKey: ["site-config"],
    queryFn: async () => (await api.get<SiteConfigResponse>("/accounts/site-config/")).data.config,
    staleTime: 5 * 60 * 1000,
  });
}

/**
 * `SiteConfig.config` é substituído por INTEIRO em cada PATCH (não faz
 * merge profundo no backend — ver `SiteConfigView.patch`) — por isso este
 * hook sempre parte do config ATUAL em cache e sobrescreve só as chaves
 * passadas, antes de mandar o objeto completo de volta.
 */
export function useUpdateSiteConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (patch: Partial<SiteConfigData>) => {
      const atual = queryClient.getQueryData<SiteConfigData>(["site-config"]);
      const { data } = await api.patch<SiteConfigResponse>("/accounts/site-config/", { config: { ...atual, ...patch } });
      return data.config;
    },
    onSuccess: (config) => queryClient.setQueryData(["site-config"], config),
  });
}
