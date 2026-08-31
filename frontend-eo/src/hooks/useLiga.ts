import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  FormarGruposResultado,
  LigaDivisaoComConfig,
  LigaGrupoMembro,
  LigaHistoricoMovimentacao,
  LigaMembroAtual,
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
