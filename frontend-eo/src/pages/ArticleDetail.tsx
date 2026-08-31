import { Bookmark, BookmarkCheck, Clock } from "lucide-react";
import { useParams } from "react-router-dom";

import { CommentsSection } from "@/components/comments/CommentsSection";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { Tag } from "@/components/ui/Tag";
import { useArticle } from "@/hooks/useArticles";
import { useAuth } from "@/hooks/useAuth";
import { useIsArticleSaved, useSavedPosts, useSaveArticle, useUnsaveArticle } from "@/hooks/useTools";
import { formatShortDate } from "@/lib/format";
import type { ArticleListItem } from "@/types/article";

function BotaoSalvar({ slug, article }: { slug: string; article: ArticleListItem }) {
  const { data: salvos } = useSavedPosts();
  const salvo = useIsArticleSaved(slug);
  const salvar = useSaveArticle();
  const remover = useUnsaveArticle();

  function alternar() {
    if (salvo) {
      const registro = salvos?.find((s) => s.article_slug === slug);
      if (registro) remover.mutate(registro.id);
    } else {
      salvar.mutate(article);
    }
  }

  return (
    <button
      onClick={alternar}
      disabled={salvar.isPending || remover.isPending}
      className="flex items-center gap-1.5 text-xs font-semibold text-stone-500 hover:text-stone-900 disabled:opacity-50"
    >
      {salvo ? <BookmarkCheck className="h-4 w-4 text-stone-900" /> : <Bookmark className="h-4 w-4" />}
      {salvo ? "Salvo" : "Salvar"}
    </button>
  );
}

export default function ArticleDetail() {
  const { slug } = useParams<{ slug: string }>();
  const { data: article, isLoading, isError } = useArticle(slug);
  const { isAuthenticated } = useAuth();

  if (isLoading) return <LoadingState />;
  if (isError || !article) return <EmptyState title="Artigo não encontrado" />;

  return (
    <article className="mx-auto max-w-3xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          {article.competition && <Tag label={article.competition} variant="accent" />}
          <Tag label={article.category} />
        </div>
        {isAuthenticated && slug && <BotaoSalvar slug={slug} article={article} />}
      </div>

      <h1 className="font-serif text-3xl font-bold text-stone-900 sm:text-4xl">{article.title}</h1>
      {article.subtitle && <p className="mt-3 text-lg text-stone-600">{article.subtitle}</p>}

      <div className="mt-4 flex items-center gap-1 border-b border-stone-200 pb-6 text-xs text-stone-400">
        {article.author && <span className="font-medium text-stone-500">{article.author}</span>}
        {article.author && <span>|</span>}
        <span>{formatShortDate(article.published_at)}</span>
        <span>|</span>
        <Clock className="h-3 w-3" />
        <span>{article.read_time} min de leitura</span>
      </div>

      {article.image && (
        <div className="my-8 aspect-16/9 overflow-hidden bg-stone-200">
          <img src={article.image} alt={article.title} className="h-full w-full object-cover" />
        </div>
      )}

      <div className="prose prose-stone max-w-none prose-headings:font-serif whitespace-pre-line">
        {article.content}
      </div>

      <CommentsSection articleId={article.id} />
    </article>
  );
}
