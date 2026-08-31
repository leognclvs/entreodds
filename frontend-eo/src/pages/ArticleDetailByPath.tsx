import { useParams } from "react-router-dom";

import { ArticleView } from "@/components/articles/ArticleView";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useArticleByPath } from "@/hooks/useArticles";

/** URL hierárquica `football/{news|analysis}/{competição}/{n}` (ver `lib/format.ts:articleUrl` e `ArticleViewSet.by_path` no backend). Só Notícia/Análise chegam aqui — qualquer outro caso (número/competição errados, ou artigo de outra categoria) cai no "não encontrado". */
export default function ArticleDetailByPath() {
  const { category, competitionSlug, number } = useParams<{ category: string; competitionSlug: string; number: string }>();
  const { data: article, isLoading, isError } = useArticleByPath(category, competitionSlug, number);

  if (isLoading) return <LoadingState />;
  if (isError || !article) return <EmptyState title="Artigo não encontrado" />;

  return <ArticleView article={article} />;
}
