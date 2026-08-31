import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type {
  Achievement,
  ActivityEvent,
  Comment,
  GrantRankingRewardsInput,
  GrantRankingRewardsResult,
  RankingEntry,
  RankingScope,
  UserAchievement,
  UserRelation,
  UserStats,
  UserSuggestion,
} from "@/types/social";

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

/** Feed de atividades do usuário logado — `ActivityEventViewSet` é filtrável por `?user=`, então "meu feed" é só filtrar pelo próprio id (não existe um feed "global" separado no backend hoje). */
export function useMyFeed() {
  const { profile } = useAuth();
  return useQuery({
    queryKey: ["feed", profile?.user],
    queryFn: async () => (await api.get<Pagina<ActivityEvent>>("/social/activity/", { params: { user: profile?.user } })).data.results,
    enabled: Boolean(profile?.user),
  });
}

export function useRanking(
  params: { scope?: RankingScope; competition?: string; country?: string; search?: string; min_predictions?: number } = {},
) {
  return useQuery({
    queryKey: ["ranking", params],
    queryFn: async () => (await api.get<{ results: RankingEntry[] }>("/social/ranking/", { params })).data.results,
    // Escopos "campeonato"/"pais" exigem o filtro correspondente preenchido — o backend devolve
    // lista vazia sem ele, então nem vale a pena disparar a requisição.
    enabled:
      (params.scope !== "campeonato" || Boolean(params.competition)) &&
      (params.scope !== "pais" || Boolean(params.country)),
  });
}

// ─── Reputação/XP e conquistas ──────────────────────────────────────────────

/** `UserStatsViewSet` usa `user_id` como `lookup_field` — 404 quando o usuário ainda não tem nenhuma linha calculada (nunca fez um palpite público). */
export function useUserStats(userId: string | undefined) {
  return useQuery({
    queryKey: ["user-stats", userId],
    queryFn: async () => (await api.get<UserStats>(`/social/stats/${userId}/`)).data,
    enabled: Boolean(userId),
    retry: false,
  });
}

export function useUserAchievements(userId: string | undefined) {
  return useQuery({
    queryKey: ["user-achievements", userId],
    queryFn: () => listarTudo<UserAchievement>("/social/user-achievements/", { user: userId }),
    enabled: Boolean(userId),
  });
}

export function useAchievements() {
  return useQuery({ queryKey: ["achievements"], queryFn: () => listarTudo<Achievement>("/social/achievements/") });
}

export function useUserActivity(userId: string | undefined) {
  return useQuery({
    queryKey: ["activity", userId],
    queryFn: () => listarTudo<ActivityEvent>("/social/activity/", { user: userId }),
    enabled: Boolean(userId),
  });
}

// ─── Seguir / seguidores ────────────────────────────────────────────────────
// `UserRelationViewSet`: leitura de `relation_type=following` é pública, então dá pra montar
// seguidores/seguindo/status de qualquer perfil sem estar logado.

export function useFollowers(userId: string | undefined) {
  return useQuery({
    queryKey: ["followers", userId],
    queryFn: () => listarTudo<UserRelation>("/social/relations/", { target: userId, relation_type: "following" }),
    enabled: Boolean(userId),
  });
}

export function useFollowing(userId: string | undefined) {
  return useQuery({
    queryKey: ["following", userId],
    queryFn: () => listarTudo<UserRelation>("/social/relations/", { actor: userId, relation_type: "following" }),
    enabled: Boolean(userId),
  });
}

/** Se o usuário logado já segue `targetId` (e o id da própria relação, necessário pra deixar de seguir) — usado pelo `FollowButton`. */
export function useIsFollowing(targetId: string | undefined) {
  const { profile } = useAuth();
  const seguindo = useFollowing(profile?.user);
  const relacao = targetId ? seguindo.data?.find((r) => r.target === targetId) : undefined;
  return { isFollowing: Boolean(relacao), relationId: relacao?.id, isLoading: seguindo.isLoading };
}

export function useFollowUser() {
  const queryClient = useQueryClient();
  const { profile } = useAuth();
  return useMutation({
    mutationFn: async (targetId: string) =>
      (await api.post<UserRelation>("/social/relations/", { target: targetId, relation_type: "following" })).data,
    onSuccess: (_data, targetId) => {
      queryClient.invalidateQueries({ queryKey: ["following", profile?.user] });
      queryClient.invalidateQueries({ queryKey: ["followers", targetId] });
      queryClient.invalidateQueries({ queryKey: ["user-suggestions"] });
    },
  });
}

export function useUnfollowUser() {
  const queryClient = useQueryClient();
  const { profile } = useAuth();
  return useMutation({
    mutationFn: async ({ relationId }: { relationId: string; targetId: string }) => {
      await api.delete(`/social/relations/${relationId}/`);
    },
    onSuccess: (_data, { targetId }) => {
      queryClient.invalidateQueries({ queryKey: ["following", profile?.user] });
      queryClient.invalidateQueries({ queryKey: ["followers", targetId] });
    },
  });
}

// ─── Comentários ────────────────────────────────────────────────────────────

export function useComments(articleId: string | undefined) {
  return useQuery({
    queryKey: ["comments", articleId],
    queryFn: () => listarTudo<Comment>("/social/comments/", { article: articleId }),
    enabled: Boolean(articleId),
  });
}

export function usePostComment(articleId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ body, parent }: { body: string; parent?: string }) =>
      (await api.post<Comment>("/social/comments/", { article: articleId, body, parent: parent ?? null })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["comments", articleId] }),
  });
}

export function useDeleteComment(articleId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (commentId: string) => {
      await api.delete(`/social/comments/${commentId}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["comments", articleId] }),
  });
}

/** "Sugestões para você" — mesmos critérios do `get_user_suggestions()` original (país, nível, competição favorita), ver `apps.social.services.sugerir_usuarios`. */
export function useUserSuggestions(limit = 5) {
  const { isAuthenticated } = useAuth();
  return useQuery({
    queryKey: ["user-suggestions", limit],
    queryFn: async () => (await api.get<UserSuggestion[]>("/social/suggestions/", { params: { limit } })).data,
    enabled: isAuthenticated,
  });
}

/** Concede Tackle aos `top_n` primeiros de um recorte do ranking, de uma vez — só staff (ver `GrantRankingRewardsSerializer`). */
export function useGrantRankingRewards() {
  return useMutation({
    mutationFn: async (input: GrantRankingRewardsInput) =>
      (await api.post<GrantRankingRewardsResult>("/social/ranking/reward/", input)).data,
  });
}
