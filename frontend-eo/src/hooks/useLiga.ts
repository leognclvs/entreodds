import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  FormarGruposResultado,
  LigaConfigGlobalData,
  LigaDivisao,
  LigaDivisaoComConfig,
  LigaDivisaoConfig,
  LigaGrupo,
  LigaGrupoMembro,
  LigaHistoricoMovimentacao,
  LigaMembroAtual,
  LigaRecompensa,
  LigaTemporada,
  LigaTitulo,
  ProcessarFimTemporadaResultado,
} from "@/types/liga";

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

/** Posição atual do usuário na Liga — `null` quando ele nunca participou (404 é uma resposta válida, não tenta de novo). */
export function useLigaPosicaoAtual(userId: string | undefined) {
  return useQuery({
    queryKey: ["liga-posicao-atual", userId],
    queryFn: async () => {
      try {
        return (await api.get<LigaMembroAtual>(`/liga/posicao-atual/${userId}/`)).data;
      } catch (err) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 404) return null;
        throw err;
      }
    },
    enabled: Boolean(userId),
    retry: false,
  });
}

export function useLigaHistorico(userId: string | undefined) {
  return useQuery({
    queryKey: ["liga-historico", userId],
    queryFn: () => listarTudo<LigaHistoricoMovimentacao>("/liga/historico/", { user: userId }),
    enabled: Boolean(userId),
  });
}

export function useLigaTitulos(userId: string | undefined) {
  return useQuery({
    queryKey: ["liga-titulos", userId],
    queryFn: () => listarTudo<LigaTitulo>("/liga/titulos/", { user: userId }),
    enabled: Boolean(userId),
  });
}

/** Divisão + config aninhada (`vagas_promocao`/`vagas_rebaixamento`/`rebaixa_para_origem`) — usada para desenhar as zonas de promoção/rebaixamento da classificação. */
export function useLigaDivisao(divisaoId: string | undefined) {
  return useQuery({
    queryKey: ["liga-divisao", divisaoId],
    queryFn: async () => (await api.get<LigaDivisaoComConfig>(`/liga/divisoes/${divisaoId}/`)).data,
    enabled: Boolean(divisaoId),
  });
}

/** Classificação (tabela) de UM grupo — já vem ordenada por pontos/vitórias/total_previsoes (ver `LigaGrupoMembro.Meta.ordering`). */
export function useLigaGrupoMembros(grupoId: string | undefined) {
  return useQuery({
    queryKey: ["liga-grupo-membros", grupoId],
    queryFn: () => listarTudo<LigaGrupoMembro>("/liga/grupo-membros/", { grupo: grupoId }),
    enabled: Boolean(grupoId),
  });
}

/** Define a origem geográfica PERMANENTE do usuário logado (só uma vez — ver `apps.accounts.services.definir_origem_geografica`) — pré-requisito para entrar na Liga. */
export function useDefinirOrigemGeografica(username: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (bairroId: string) =>
      (await api.post(`/accounts/profiles/${username}/definir-origem/`, { bairro_id: bairroId })).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["public-profile"] });
      queryClient.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

// ─── Admin: Temporadas ───────────────────────────────────────────────────────

export function useLigaTemporadas() {
  return useQuery({ queryKey: ["liga-temporadas"], queryFn: () => listarTudo<LigaTemporada>("/liga/temporadas/") });
}

export function useCreateLigaTemporada() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { numero: number; data_inicio: string; data_fim: string; duracao_dias: number }) =>
      (await api.post<LigaTemporada>("/liga/temporadas/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-temporadas"] }),
  });
}

/** Aloca usuários com origem geográfica definida (e ainda sem grupo nesta temporada) nos grupos da divisão bairro — ver `apps.liga.services.formar_grupos`. Idempotente. */
export function useFormarGrupos() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (temporadaId: string) =>
      (await api.post<FormarGruposResultado>(`/liga/temporadas/${temporadaId}/formar-grupos/`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-temporadas"] }),
  });
}

/** Processa promoção/rebaixamento/títulos/recompensas e encerra a temporada — ver `apps.liga.services.processar_fim_temporada`. Só pode rodar UMA vez por temporada ativa. */
export function useProcessarFimTemporada() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (temporadaId: string) =>
      (await api.post<ProcessarFimTemporadaResultado>(`/liga/temporadas/${temporadaId}/processar-fim/`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-temporadas"] }),
  });
}

// ─── Admin: Divisões (nível geográfico + grupos/vagas/promoção/rebaixamento) ─

/** As divisões com a config aninhada (`GET /liga/divisoes/` inclui `config` de leitura — editar vai por `divisao-configs/`, ver abaixo). */
export function useAdminDivisoes() {
  return useQuery({ queryKey: ["liga-admin-divisoes"], queryFn: () => listarTudo<LigaDivisaoComConfig>("/liga/divisoes/") });
}

export function useCreateDivisao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: Pick<LigaDivisao, "nivel" | "codigo" | "nome" | "ordem">) =>
      (await api.post<LigaDivisao>("/liga/divisoes/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-admin-divisoes"] }),
  });
}

export function useUpdateDivisao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: Partial<Pick<LigaDivisao, "nome" | "ordem">> }) =>
      (await api.patch<LigaDivisao>(`/liga/divisoes/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-admin-divisoes"] }),
  });
}

export function useDeleteDivisao() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/liga/divisoes/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-admin-divisoes"] }),
  });
}

/** Uma divisão nova não ganha config sozinha — precisa deste POST logo depois de criada (ver `LigaDivisaoConfigViewSet`). */
export function useCreateDivisaoConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: Omit<LigaDivisaoConfig, "id">) =>
      (await api.post<LigaDivisaoConfig>("/liga/divisao-configs/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-admin-divisoes"] }),
  });
}

export function useUpdateDivisaoConfig() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: Partial<Omit<LigaDivisaoConfig, "id" | "divisao">> }) =>
      (await api.patch<LigaDivisaoConfig>(`/liga/divisao-configs/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-admin-divisoes"] }),
  });
}

// ─── Admin: Ligas (LigaGrupo — classificação + escopo geográfico = liga real) ─

export function useAdminGrupos(temporadaId: string | undefined) {
  return useQuery({
    queryKey: ["liga-admin-grupos", temporadaId],
    queryFn: () => listarTudo<LigaGrupo>("/liga/grupos/", { temporada: temporadaId }),
    enabled: Boolean(temporadaId),
  });
}

export function useCreateGrupo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      input: Pick<LigaGrupo, "temporada" | "divisao" | "grupo_numero"> &
        Partial<Pick<LigaGrupo, "geo_pais" | "geo_estado" | "geo_regional" | "geo_cidade" | "geo_bairro">>,
    ) => (await api.post<LigaGrupo>("/liga/grupos/", input)).data,
    onSuccess: (data) => queryClient.invalidateQueries({ queryKey: ["liga-admin-grupos", data.temporada] }),
  });
}

export function useDeleteGrupo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id }: { id: string; temporada: string }) => {
      await api.delete(`/liga/grupos/${id}/`);
    },
    onSuccess: (_d, vars) => queryClient.invalidateQueries({ queryKey: ["liga-admin-grupos", vars.temporada] }),
  });
}

// ─── Admin: Configuração global (duração de temporada, recompensas, fórmula de pontos) ─

export function useLigaConfigGlobal() {
  return useQuery({
    queryKey: ["liga-config-global"],
    queryFn: async () => (await api.get<LigaConfigGlobalData>("/liga/config/")).data,
  });
}

export function useUpdateLigaConfigGlobal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: Partial<Omit<LigaConfigGlobalData, "id" | "updated_at">>) =>
      (await api.patch<LigaConfigGlobalData>("/liga/config/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["liga-config-global"] }),
  });
}

// ─── Admin: Recompensas (premiação em Tackle por faixa de posição, por divisão) ─

export function useAdminRecompensas(divisaoId: string | undefined) {
  return useQuery({
    queryKey: ["liga-admin-recompensas", divisaoId],
    queryFn: () => listarTudo<LigaRecompensa>("/liga/recompensas/", { divisao: divisaoId }),
    enabled: Boolean(divisaoId),
  });
}

export function useCreateRecompensa() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: Omit<LigaRecompensa, "id" | "created_at">) =>
      (await api.post<LigaRecompensa>("/liga/recompensas/", input)).data,
    onSuccess: (_d, vars) => queryClient.invalidateQueries({ queryKey: ["liga-admin-recompensas", vars.divisao] }),
  });
}

export function useUpdateRecompensa() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; divisao: string; input: Partial<Omit<LigaRecompensa, "id" | "created_at">> }) =>
      (await api.patch<LigaRecompensa>(`/liga/recompensas/${id}/`, input)).data,
    onSuccess: (_d, vars) => queryClient.invalidateQueries({ queryKey: ["liga-admin-recompensas", vars.divisao] }),
  });
}

export function useDeleteRecompensa() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id }: { id: string; divisao: string }) => {
      await api.delete(`/liga/recompensas/${id}/`);
    },
    onSuccess: (_d, vars) => queryClient.invalidateQueries({ queryKey: ["liga-admin-recompensas", vars.divisao] }),
  });
}
