import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { ArticleListItem } from "@/types/article";
import type { SavedPost } from "@/types/tools";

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

// ─── Artigos salvos ─────────────────────────────────────────────────────────

export function useSavedPosts() {
  return useQuery({ queryKey: ["saved-posts"], queryFn: () => listarTudo<SavedPost>("/content/saved-posts/") });
}

/** Se o artigo já está salvo (por `article_slug`) — usado pelo botão "Salvar" em `ArticleDetail`. */
export function useIsArticleSaved(slug: string | undefined) {
  const { data: salvos } = useSavedPosts();
  return Boolean(slug && salvos?.some((s) => s.article_slug === slug));
}

export function useSaveArticle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (article: ArticleListItem) =>
      (await api.post<SavedPost>("/content/saved-posts/", {
        article_slug: article.slug,
        article_title: article.title,
        article_image_url: article.image,
      })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["saved-posts"] }),
  });
}

export function useUnsaveArticle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (savedPostId: string) => {
      await api.delete(`/content/saved-posts/${savedPostId}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["saved-posts"] }),
  });
}

// ─── Diário de apostas ──────────────────────────────────────────────────────
