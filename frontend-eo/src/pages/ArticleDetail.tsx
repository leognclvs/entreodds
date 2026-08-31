import { useParams } from "react-router-dom";

import { ArticleView } from "@/components/articles/ArticleView";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useArticle } from "@/hooks/useArticles";

/** Permalink por slug — sempre válido, independente da categoria (Estatísticas/Odds só têm esta rota; Notícia/Análise também ganham `football/{categoria}/{competição}/{n}`, ver `ArticleDetailByPath.tsx`). */
export default function ArticleDetail() {
  const { slug } = useParams<{ slug: string }>();
  const { data: article, isLoading, isError } = useArticle(slug);

  if (isLoading) return <LoadingState />;
  if (isError || !article) return <EmptyState title="Artigo não encontrado" />;

  return <ArticleView article={article} />;
}
