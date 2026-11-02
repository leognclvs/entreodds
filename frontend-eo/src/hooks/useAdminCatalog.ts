import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  CompetitionAdmin,
  CompetitionChampionAdmin,
  CompetitionChampionFormInput,
  CompetitionFormInput,
  CompetitionRuleAdmin,
  CompetitionRuleFormInput,
  PlayerAdmin,
  PlayerFormInput,
  SeasonAdmin,
  SeasonFormInput,
  StandingsAdjustmentAdmin,
  StandingsAdjustmentFormInput,
  TeamAdmin,
  TeamFormInput,
} from "@/types/catalogAdmin";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarTudo<T>(url: string): Promise<T[]> {
  let proxima: string | null = url;
  const registros: T[] = [];
  while (proxima) {
    const { data }: { data: Pagina<T> } = await api.get<Pagina<T>>(proxima);
    registros.push(...data.results);
    proxima = data.next;
  }
  return registros;
}

// ─── Leitura (forma COMPLETA — `types/catalogAdmin.ts`) ────────────────────

export function useAdminCompetitions() {
  return useQuery({ queryKey: ["admin-competitions"], queryFn: () => listarTudo<CompetitionAdmin>("/catalog/competitions/") });
}

export function useAdminTeams() {
  return useQuery({ queryKey: ["admin-teams"], queryFn: () => listarTudo<TeamAdmin>("/catalog/teams/") });
}

export function useAdminPlayers() {
  return useQuery({ queryKey: ["admin-players"], queryFn: () => listarTudo<PlayerAdmin>("/catalog/players/") });
}

export function useAdminSeasons() {
  return useQuery({ queryKey: ["admin-seasons"], queryFn: () => listarTudo<SeasonAdmin>("/catalog/seasons/") });
}

/**
 * Envia um arquivo (logo/foto) numa requisição PATCH multipart SEPARADA,
 * depois de criar/atualizar os campos "normais" via JSON — mesmo motivo já
 * documentado em `hooks/useAdminArticles.ts`: campos `JSONField` (como
 * `Competition.format_config`) não sobrevivem corretamente a uma request
 * multipart no DRF padrão. Times/Jogadores não têm `JSONField`, mas o
 * mesmo padrão é usado nos três por consistência (e porque simplifica o
 * `mutationFn` não precisar saber qual entidade "precisa" do cuidado
 * extra).
 */
async function enviarArquivo<T>(url: string, campo: string, arquivo: File): Promise<T> {
  const formData = new FormData();
  formData.append(campo, arquivo);
  const { data } = await api.patch<T>(url, formData);
  return data;
}

/**
 * Alternativa a `enviarArquivo`: manda uma URL externa pro backend BAIXAR
 * (evita CORS de fazer `fetch()` da imagem direto no navegador — ver
 * `apps.core.image_urls`). `image` (arquivo) tem prioridade sobre
 * `image_url` quando os dois vêm preenchidos por engano.
 */
async function enviarImagemDeUrl<T>(url: string, imageUrl: string): Promise<T> {
  const { data } = await api.post<T>(url, { url: imageUrl });
  return data;
}

// ─── Competições ────────────────────────────────────────────────────────────

export function useCreateCompetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CompetitionFormInput) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.post<CompetitionAdmin>("/catalog/competitions/", campos);
      if (image) return enviarArquivo<CompetitionAdmin>(`/catalog/competitions/${data.id}/`, "logo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<CompetitionAdmin>(`/catalog/competitions/${data.id}/logo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competitions"] }),
  });
}

export function useUpdateCompetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: CompetitionFormInput }) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.patch<CompetitionAdmin>(`/catalog/competitions/${id}/`, campos);
      if (image) return enviarArquivo<CompetitionAdmin>(`/catalog/competitions/${id}/`, "logo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<CompetitionAdmin>(`/catalog/competitions/${id}/logo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competitions"] }),
  });
}

export function useDeleteCompetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/competitions/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competitions"] }),
  });
}

// ─── Times ──────────────────────────────────────────────────────────────────

export function useCreateTeam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: TeamFormInput) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.post<TeamAdmin>("/catalog/teams/", campos);
      if (image) return enviarArquivo<TeamAdmin>(`/catalog/teams/${data.id}/`, "logo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<TeamAdmin>(`/catalog/teams/${data.id}/logo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-teams"] }),
  });
}

export function useUpdateTeam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: TeamFormInput }) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.patch<TeamAdmin>(`/catalog/teams/${id}/`, campos);
      if (image) return enviarArquivo<TeamAdmin>(`/catalog/teams/${id}/`, "logo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<TeamAdmin>(`/catalog/teams/${id}/logo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-teams"] }),
  });
}

export function useDeleteTeam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/teams/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-teams"] }),
  });
}

// ─── Jogadores ──────────────────────────────────────────────────────────────

export function useCreatePlayer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: PlayerFormInput) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.post<PlayerAdmin>("/catalog/players/", campos);
      if (image) return enviarArquivo<PlayerAdmin>(`/catalog/players/${data.id}/`, "photo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<PlayerAdmin>(`/catalog/players/${data.id}/photo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-players"] }),
  });
}

export function useUpdatePlayer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: PlayerFormInput }) => {
      const { image, image_url, ...campos } = input;
      const { data } = await api.patch<PlayerAdmin>(`/catalog/players/${id}/`, campos);
      if (image) return enviarArquivo<PlayerAdmin>(`/catalog/players/${id}/`, "photo", image);
      if (image_url?.trim()) return enviarImagemDeUrl<PlayerAdmin>(`/catalog/players/${id}/photo-from-url/`, image_url.trim());
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-players"] }),
  });
}

export function useDeletePlayer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/players/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-players"] }),
  });
}

// ─── Temporadas ─────────────────────────────────────────────────────────────

export function useCreateSeason() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: SeasonFormInput) => (await api.post<SeasonAdmin>("/catalog/seasons/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-seasons"] }),
  });
}

export function useUpdateSeason() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: SeasonFormInput }) =>
      (await api.patch<SeasonAdmin>(`/catalog/seasons/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-seasons"] }),
  });
}

export function useDeleteSeason() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/seasons/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-seasons"] }),
  });
}

// ─── Regras de classificação, campeões e ajustes de tabela ("Regras", ver
// `pages/admin/catalog/RegrasTab.tsx`) — todas escopadas a UMA competição
// por vez (`?competition=`), igual ao padrão de filtro já usado no resto do
// catálogo (`PlayerSeason` por `player`, etc.).
// ────────────────────────────────────────────────────────────────────────

export function useAdminCompetitionRules(competitionId: string | undefined) {
  return useQuery({
    queryKey: ["admin-competition-rules", competitionId],
    queryFn: () => listarTudo<CompetitionRuleAdmin>(`/catalog/competition-rules/?competition=${competitionId}`),
    enabled: Boolean(competitionId),
  });
}

export function useCreateCompetitionRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CompetitionRuleFormInput) => (await api.post<CompetitionRuleAdmin>("/catalog/competition-rules/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competition-rules"] }),
  });
}

export function useUpdateCompetitionRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: CompetitionRuleFormInput }) =>
      (await api.patch<CompetitionRuleAdmin>(`/catalog/competition-rules/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competition-rules"] }),
  });
}

export function useDeleteCompetitionRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/competition-rules/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competition-rules"] }),
  });
}

export function useAdminCompetitionChampions(competitionId: string | undefined) {
  return useQuery({
    queryKey: ["admin-competition-champions", competitionId],
    queryFn: () => listarTudo<CompetitionChampionAdmin>(`/catalog/competition-champions/?competition=${competitionId}`),
    enabled: Boolean(competitionId),
  });
}

export function useCreateCompetitionChampion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CompetitionChampionFormInput) => (await api.post<CompetitionChampionAdmin>("/catalog/competition-champions/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competition-champions"] }),
  });
}

export function useDeleteCompetitionChampion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/competition-champions/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competition-champions"] }),
  });
}

export function useAdminStandingsAdjustments(competitionId: string | undefined) {
  return useQuery({
    queryKey: ["admin-standings-adjustments", competitionId],
    queryFn: () => listarTudo<StandingsAdjustmentAdmin>(`/catalog/standings-adjustments/?competition=${competitionId}`),
    enabled: Boolean(competitionId),
  });
}

export function useCreateStandingsAdjustment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: StandingsAdjustmentFormInput) => (await api.post<StandingsAdjustmentAdmin>("/catalog/standings-adjustments/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-standings-adjustments"] }),
  });
}

export function useDeleteStandingsAdjustment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/standings-adjustments/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-standings-adjustments"] }),
  });
}
