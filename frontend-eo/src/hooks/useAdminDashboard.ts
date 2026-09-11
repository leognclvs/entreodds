import { useQueries } from "@tanstack/react-query";

import { api } from "@/lib/api";

/**
 * Toda listagem paginada do DRF devolve `count` (o TOTAL de linhas que
 * batem com o filtro, calculado por uma query `COUNT` separada da página
 * em si) — então dá pra usar o endpoint de listagem já existente de cada
 * app como uma "contagem" sem precisar de nenhum endpoint novo no backend,
 * só ignorando o array `results` e lendo `count`.
 */
async function contar(url: string, params?: Record<string, unknown>): Promise<number> {
  const { data } = await api.get<{ count: number }>(url, { params });
  return data.count;
}

/**
 * Números de visão geral do painel administrativo — só cobre o que já tem
 * endpoint de listagem hoje (conteúdo, ligas rastreadas, odds, perfis).
 * Catálogo/partidas saíram daqui junto com a aposentadoria do catálogo
 * editável — dados esportivos agora vêm da SportMonks (`/admin/sportmonks`).
 * Métricas de assinatura/receita ficam de fora por enquanto: o app `billing`
 * só expõe endpoints escopados ao próprio usuário (`/my-subscription/`...),
 * não um admin-wide de todas as assinaturas.
 */
export function useAdminDashboard() {
  return useQueries({
    queries: [
      { queryKey: ["admin-count", "articles"], queryFn: () => contar("/content/articles/") },
      { queryKey: ["admin-count", "articles-publicados"], queryFn: () => contar("/content/articles/", { status: "publicado" }) },
      { queryKey: ["admin-count", "articles-rascunho"], queryFn: () => contar("/content/articles/", { status: "rascunho" }) },
      { queryKey: ["admin-count", "sm-leagues"], queryFn: () => contar("/sportmonks/leagues/") },
      { queryKey: ["admin-count", "odds"], queryFn: () => contar("/odds/betting-opportunities/") },
      { queryKey: ["admin-count", "odds-ativas"], queryFn: () => contar("/odds/betting-opportunities/", { status: "active" }) },
      { queryKey: ["admin-count", "usuarios"], queryFn: () => contar("/accounts/profiles/") },
    ],
    combine: (results) => ({
      isLoading: results.some((r) => r.isLoading),
      articles: results[0].data ?? 0,
      articlesPublicados: results[1].data ?? 0,
      articlesRascunho: results[2].data ?? 0,
      smLeagues: results[3].data ?? 0,
      odds: results[4].data ?? 0,
      oddsAtivas: results[5].data ?? 0,
      usuarios: results[6].data ?? 0,
    }),
  });
}
