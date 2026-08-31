import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { ArticleListItem } from "@/types/article";
import type { BetJournalEntry, BetJournalFormInput, SavedPost, StrategySimulation, StrategySimulationFormInput } from "@/types/tools";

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

export function useBetJournal() {
  return useQuery({ queryKey: ["bet-journal"], queryFn: () => listarTudo<BetJournalEntry>("/calculators/bet-journal/") });
}

export function useCreateBetJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: BetJournalFormInput) => (await api.post<BetJournalEntry>("/calculators/bet-journal/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bet-journal"] }),
  });
}

export function useUpdateBetJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: Partial<BetJournalFormInput> }) =>
      (await api.patch<BetJournalEntry>(`/calculators/bet-journal/${id}/`, input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bet-journal"] }),
  });
}

export function useDeleteBetJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/calculators/bet-journal/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bet-journal"] }),
  });
}

// ─── Simulador de estratégias ───────────────────────────────────────────────

export function useStrategySimulations() {
  return useQuery({ queryKey: ["strategy-simulations"], queryFn: () => listarTudo<StrategySimulation>("/calculators/strategy-simulations/") });
}

/** `result_summary` já vem PRONTO (calculado no cliente por `lib/strategySimulation.ts`) — este hook só persiste o experimento, não recalcula nada. */
export function useCreateStrategySimulation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: StrategySimulationFormInput & { source: "win_probability"; result_summary: StrategySimulation["result_summary"] }) =>
      (await api.post<StrategySimulation>("/calculators/strategy-simulations/", payload)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["strategy-simulations"] }),
  });
}

export function useDeleteStrategySimulation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/calculators/strategy-simulations/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["strategy-simulations"] }),
  });
}
