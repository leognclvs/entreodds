import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { FeedPost, FeedPostInput } from "@/types/social";

const CHAVE = ["feed-posts"];

/** Publicações do Feed (postagens e enquetes) — leitura pública. O voto "meu" depende do login, então a chave inclui o estado do token. */
export function useFeedPosts() {
  return useQuery({
    queryKey: CHAVE,
    queryFn: async () => (await api.get<{ results: FeedPost[] }>("/social/feed/")).data.results,
  });
}

export function useCreateFeedPost() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: FeedPostInput) => (await api.post<FeedPost>("/social/feed/", input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: CHAVE }),
  });
}

export function useUpdateFeedPost() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, ...dados }: { id: string } & Partial<FeedPostInput>) => (await api.patch<FeedPost>(`/social/feed/${id}/`, dados)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: CHAVE }),
  });
}

export function useDeleteFeedPost() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/social/feed/${id}/`),
    onSuccess: () => qc.invalidateQueries({ queryKey: CHAVE }),
  });
}

export function useVoteFeedPoll() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ postId, optionId }: { postId: string; optionId: string }) =>
      (await api.post<FeedPost>(`/social/feed/${postId}/vote/`, { option: optionId })).data,
    onSuccess: (post) => qc.setQueryData<FeedPost[]>(CHAVE, (atual) => atual?.map((p) => (p.id === post.id ? post : p))),
  });
}
