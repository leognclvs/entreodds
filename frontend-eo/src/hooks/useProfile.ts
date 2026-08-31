import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { ProfileFull, ProfileUpdateInput } from "@/types/profile";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Perfil público de QUALQUER usuário por username — 404 quando não existe (nome errado) ou a visibilidade bloqueia (ver `apps.accounts.views.ProfileViewSet.get_queryset`). */
export function usePublicProfile(username: string | undefined) {
  return useQuery({
    queryKey: ["public-profile", username],
    queryFn: async () => (await api.get<ProfileFull>(`/accounts/profiles/${username}/`)).data,
    enabled: Boolean(username),
    retry: false,
  });
}

/** Perfil completo do PRÓPRIO usuário logado — usa o atalho `/profiles/me/` (ver `ProfileViewSet.get_object`), que não exige saber o próprio username de antemão. */
export function useMyFullProfile() {
  return useQuery({
    queryKey: ["public-profile", "me"],
    queryFn: async () => (await api.get<ProfileFull>("/accounts/profiles/me/")).data,
  });
}

/** Busca perfis por username/nome (`?search=`) — usado pelos painéis admin que precisam encontrar um usuário específico (Economia: ajuste manual de Tackle; Ranking: prêmio manual) sem exigir que staff já saiba o UUID de cor. */
export function useSearchProfiles(query: string) {
  return useQuery({
    queryKey: ["search-profiles", query],
    queryFn: async () => (await api.get<Pagina<ProfileFull>>("/accounts/profiles/", { params: { search: query } })).data.results,
    enabled: query.trim().length >= 2,
  });
}

function invalidarPerfil(queryClient: ReturnType<typeof useQueryClient>, username: string | undefined) {
  queryClient.invalidateQueries({ queryKey: ["public-profile"] });
  queryClient.invalidateQueries({ queryKey: ["me"] });
  if (username) queryClient.invalidateQueries({ queryKey: ["public-profile", username] });
}

export function useUpdateMyProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: ProfileUpdateInput) => (await api.patch<ProfileFull>("/accounts/profiles/me/", input)).data,
    onSuccess: (data) => invalidarPerfil(queryClient, data.username),
  });
}

/** Avatar/banner em requisição multipart SEPARADA dos campos JSON — `social_links` é um `JSONField`, que quebraria numa request multipart combinada (mesmo motivo documentado em `hooks/useAdminArticles.ts`). */
export function useUpdateMyAvatar() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("avatar", file);
      return (await api.patch<ProfileFull>("/accounts/profiles/me/", formData)).data;
    },
    onSuccess: (data) => invalidarPerfil(queryClient, data.username),
  });
}

export function useUpdateMyBanner() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("banner", file);
      return (await api.patch<ProfileFull>("/accounts/profiles/me/", formData)).data;
    },
    onSuccess: (data) => invalidarPerfil(queryClient, data.username),
  });
}

/** Resolve username/avatar de uma lista de user ids (ex.: as linhas de `UserRelation`, que só trazem o id cru) — uma requisição por id, em paralelo. Só usado para listas curtas (seguidores/seguindo de UM perfil). */
export function useProfilesByUserIds(userIds: string[]) {
  const queries = useQueries({
    queries: userIds.map((id) => ({
      queryKey: ["profile-by-user-id", id],
      queryFn: async () => (await api.get<Pagina<ProfileFull>>("/accounts/profiles/", { params: { user: id } })).data.results[0] ?? null,
      staleTime: 5 * 60 * 1000,
    })),
  });
  return {
    data: queries.map((q) => q.data).filter((p): p is ProfileFull => Boolean(p)),
    isLoading: queries.some((q) => q.isLoading),
  };
}

export function useChangePassword() {
  return useMutation({
    mutationFn: async (input: { current_password: string; new_password: string }) =>
      (await api.post<{ detail: string }>("/accounts/change-password/", input)).data,
  });
}
