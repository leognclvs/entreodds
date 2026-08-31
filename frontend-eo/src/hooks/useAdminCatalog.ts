import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  CompetitionAdmin,
  CompetitionFormInput,
  PlayerAdmin,
  PlayerFormInput,
  SeasonAdmin,
  SeasonFormInput,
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
  const { data } = await api.get<Pagina<T>>(url);
  return data.results;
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

// ─── Competições ────────────────────────────────────────────────────────────

export function useCreateCompetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CompetitionFormInput) => {
      const { image, ...campos } = input;
      const { data } = await api.post<CompetitionAdmin>("/catalog/competitions/", campos);
      return image ? enviarArquivo<CompetitionAdmin>(`/catalog/competitions/${data.id}/`, "logo", image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-competitions"] }),
  });
}

export function useUpdateCompetition() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: CompetitionFormInput }) => {
      const { image, ...campos } = input;
      const { data } = await api.patch<CompetitionAdmin>(`/catalog/competitions/${id}/`, campos);
      return image ? enviarArquivo<CompetitionAdmin>(`/catalog/competitions/${id}/`, "logo", image) : data;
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
      const { image, ...campos } = input;
      const { data } = await api.post<TeamAdmin>("/catalog/teams/", campos);
      return image ? enviarArquivo<TeamAdmin>(`/catalog/teams/${data.id}/`, "logo", image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-teams"] }),
  });
}

export function useUpdateTeam() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: TeamFormInput }) => {
      const { image, ...campos } = input;
      const { data } = await api.patch<TeamAdmin>(`/catalog/teams/${id}/`, campos);
      return image ? enviarArquivo<TeamAdmin>(`/catalog/teams/${id}/`, "logo", image) : data;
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
      const { image, ...campos } = input;
      const { data } = await api.post<PlayerAdmin>("/catalog/players/", campos);
      return image ? enviarArquivo<PlayerAdmin>(`/catalog/players/${data.id}/`, "photo", image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-players"] }),
  });
}

export function useUpdatePlayer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: PlayerFormInput }) => {
      const { image, ...campos } = input;
      const { data } = await api.patch<PlayerAdmin>(`/catalog/players/${id}/`, campos);
      return image ? enviarArquivo<PlayerAdmin>(`/catalog/players/${id}/`, "photo", image) : data;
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
