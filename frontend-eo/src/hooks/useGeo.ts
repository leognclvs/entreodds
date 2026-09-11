import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { GeoBairro, GeoCidade, GeoEstado, GeoNodeFormInput, GeoPais, GeoRegional } from "@/types/geo";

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

/** Hierarquia geográfica administrativa da Liga (País → Estado → Regional → Cidade → Bairro) — cada nível só carrega quando o pai foi escolhido, para alimentar o seletor em cascata de origem geográfica. */
export function usePaises() {
  return useQuery({ queryKey: ["geo-paises"], queryFn: () => listarTudo<GeoPais>("/geo/paises/", { status: "ativo" }) });
}

export function useEstados(paisId: string | undefined) {
  return useQuery({
    queryKey: ["geo-estados", paisId],
    queryFn: () => listarTudo<GeoEstado>("/geo/estados/", { pais: paisId, status: "ativo" }),
    enabled: Boolean(paisId),
  });
}

export function useRegionais(estadoId: string | undefined) {
  return useQuery({
    queryKey: ["geo-regionais", estadoId],
    queryFn: () => listarTudo<GeoRegional>("/geo/regionais/", { estado: estadoId, status: "ativo" }),
    enabled: Boolean(estadoId),
  });
}

export function useCidades(regionalId: string | undefined) {
  return useQuery({
    queryKey: ["geo-cidades", regionalId],
    queryFn: () => listarTudo<GeoCidade>("/geo/cidades/", { regional: regionalId, status: "ativo" }),
    enabled: Boolean(regionalId),
  });
}

export function useBairros(cidadeId: string | undefined) {
  return useQuery({
    queryKey: ["geo-bairros", cidadeId],
    queryFn: () => listarTudo<GeoBairro>("/geo/bairros/", { cidade: cidadeId, status: "ativo" }),
    enabled: Boolean(cidadeId),
  });
}

// ─── Admin: navegação SEM filtro de status (pra staff ver o que já existe,
// inclusive inativo, antes de criar algo novo — evita duplicar) + criação
// controlada em cada nível. Réplica do CRUD que já existe no backend
// (`IsStaffOrReadOnly` em todos os ViewSets de `apps.geo`), só faltava o
// frontend consumir a escrita.

export function useAdminPaises() {
  return useQuery({ queryKey: ["geo-admin-paises"], queryFn: () => listarTudo<GeoPais>("/geo/paises/") });
}

export function useAdminEstados(paisId: string | undefined) {
  return useQuery({
    queryKey: ["geo-admin-estados", paisId],
    queryFn: () => listarTudo<GeoEstado>("/geo/estados/", { pais: paisId }),
    enabled: Boolean(paisId),
  });
}

export function useAdminRegionais(estadoId: string | undefined) {
  return useQuery({
    queryKey: ["geo-admin-regionais", estadoId],
    queryFn: () => listarTudo<GeoRegional>("/geo/regionais/", { estado: estadoId }),
    enabled: Boolean(estadoId),
  });
}

export function useAdminCidades(regionalId: string | undefined) {
  return useQuery({
    queryKey: ["geo-admin-cidades", regionalId],
    queryFn: () => listarTudo<GeoCidade>("/geo/cidades/", { regional: regionalId }),
    enabled: Boolean(regionalId),
  });
}

export function useAdminBairros(cidadeId: string | undefined) {
  return useQuery({
    queryKey: ["geo-admin-bairros", cidadeId],
    queryFn: () => listarTudo<GeoBairro>("/geo/bairros/", { cidade: cidadeId }),
    enabled: Boolean(cidadeId),
  });
}

function useCriarNoGeo<T>(url: string, adminKey: unknown[], publicKey: unknown[]) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: GeoNodeFormInput) => (await api.post<T>(url, input)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: adminKey });
      queryClient.invalidateQueries({ queryKey: publicKey });
    },
  });
}

export function useCreatePais() {
  return useCriarNoGeo<GeoPais>("/geo/paises/", ["geo-admin-paises"], ["geo-paises"]);
}

export function useCreateEstado(paisId: string | undefined) {
  return useCriarNoGeo<GeoEstado>("/geo/estados/", ["geo-admin-estados", paisId], ["geo-estados", paisId]);
}

export function useCreateRegional(estadoId: string | undefined) {
  return useCriarNoGeo<GeoRegional>("/geo/regionais/", ["geo-admin-regionais", estadoId], ["geo-regionais", estadoId]);
}

export function useCreateCidade(regionalId: string | undefined) {
  return useCriarNoGeo<GeoCidade>("/geo/cidades/", ["geo-admin-cidades", regionalId], ["geo-cidades", regionalId]);
}

export function useCreateBairro(cidadeId: string | undefined) {
  return useCriarNoGeo<GeoBairro>("/geo/bairros/", ["geo-admin-bairros", cidadeId], ["geo-bairros", cidadeId]);
}

// ─── Editar / apagar um nó ──────────────────────────────────────────────────
// Mesmo CRUD do backend (`ModelViewSet` + `IsStaffOrReadOnly`), só faltava o
// frontend consumir PATCH/DELETE — criar já existia, editar/apagar não.

function useEditarNoGeo<T>(baseUrl: string, adminKey: unknown[], publicKey: unknown[]) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: Partial<GeoNodeFormInput> }) =>
      (await api.patch<T>(`${baseUrl}${id}/`, input)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: adminKey });
      queryClient.invalidateQueries({ queryKey: publicKey });
    },
  });
}

function useApagarNoGeo(baseUrl: string, adminKey: unknown[], publicKey: unknown[]) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`${baseUrl}${id}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: adminKey });
      queryClient.invalidateQueries({ queryKey: publicKey });
    },
  });
}

export function useUpdatePais() {
  return useEditarNoGeo<GeoPais>("/geo/paises/", ["geo-admin-paises"], ["geo-paises"]);
}
export function useDeletePais() {
  return useApagarNoGeo("/geo/paises/", ["geo-admin-paises"], ["geo-paises"]);
}

export function useUpdateEstado(paisId: string | undefined) {
  return useEditarNoGeo<GeoEstado>("/geo/estados/", ["geo-admin-estados", paisId], ["geo-estados", paisId]);
}
export function useDeleteEstado(paisId: string | undefined) {
  return useApagarNoGeo("/geo/estados/", ["geo-admin-estados", paisId], ["geo-estados", paisId]);
}

export function useUpdateRegional(estadoId: string | undefined) {
  return useEditarNoGeo<GeoRegional>("/geo/regionais/", ["geo-admin-regionais", estadoId], ["geo-regionais", estadoId]);
}
export function useDeleteRegional(estadoId: string | undefined) {
  return useApagarNoGeo("/geo/regionais/", ["geo-admin-regionais", estadoId], ["geo-regionais", estadoId]);
}

export function useUpdateCidade(regionalId: string | undefined) {
  return useEditarNoGeo<GeoCidade>("/geo/cidades/", ["geo-admin-cidades", regionalId], ["geo-cidades", regionalId]);
}
export function useDeleteCidade(regionalId: string | undefined) {
  return useApagarNoGeo("/geo/cidades/", ["geo-admin-cidades", regionalId], ["geo-cidades", regionalId]);
}

export function useUpdateBairro(cidadeId: string | undefined) {
  return useEditarNoGeo<GeoBairro>("/geo/bairros/", ["geo-admin-bairros", cidadeId], ["geo-bairros", cidadeId]);
}
export function useDeleteBairro(cidadeId: string | undefined) {
  return useApagarNoGeo("/geo/bairros/", ["geo-admin-bairros", cidadeId], ["geo-bairros", cidadeId]);
}

/** Cria N bots num bairro de uma vez (quantidade/pontuação configuráveis) — ver `apps.liga.services.criar_bots`. */
export function useCriarBots(bairroId: string | undefined) {
  return useMutation({
    mutationFn: async (input: { quantidade: number; pontos_min?: number; pontos_max?: number }) =>
      (await api.post<{ criados: number }>(`/geo/bairros/${bairroId}/criar-bots/`, input)).data,
  });
}

/** Apaga TODOS os bots de um bairro de uma vez. */
export function useApagarBots() {
  return useMutation({
    mutationFn: async (bairroId: string) => (await api.post<{ apagados: number }>(`/geo/bairros/${bairroId}/apagar-bots/`)).data,
  });
}
