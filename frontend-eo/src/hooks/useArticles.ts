import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { Article, ArticleCategory, ArticleListItem, ArticleStatus } from "@/types/article";

/**
 * Resposta paginada padrão do Django REST Framework
 * (`rest_framework.pagination.PageNumberPagination`, configurada
 * globalmente em `REST_FRAMEWORK` no backend) — toda listagem da API vem
 * embrulhada assim, nunca como um array solto.
 */
interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

interface ListarArtigosParams {
  category?: ArticleCategory;
  /** Só tem efeito para quem é staff — a leitura pública nunca vê rascunho/arquivado (ver `ArticleViewSet.get_queryset`). Usado pelo painel administrativo. */
  status?: ArticleStatus;
  featured?: boolean;
  search?: string;
  /** Página do DRF é 1-indexada. */
  page?: number;
}

async function listarArtigos(params: ListarArtigosParams): Promise<ArticleListItem[]> {
  const { data } = await api.get<Pagina<ArticleListItem>>("/content/articles/", { params });
  return data.results;
}

/**
 * Busca a lista de artigos publicados. `enabled` controla se a query já
 * dispara ao montar o componente — útil para telas que só devem buscar
 * depois de algum outro dado estar pronto.
 */
export function useArticles(params: ListarArtigosParams = {}) {
  return useQuery({
    queryKey: ["articles", params],
    queryFn: () => listarArtigos(params),
  });
}

async function buscarArtigoPorSlug(slug: string): Promise<Article> {
  const { data } = await api.get<Article>(`/content/articles/${slug}/`);
  return data;
}

export function useArticle(slug: string | undefined) {
  return useQuery({
    queryKey: ["article", slug],
    queryFn: () => buscarArtigoPorSlug(slug as string),
    enabled: Boolean(slug),
  });
}
