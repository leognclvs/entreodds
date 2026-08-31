import { ArrowRight, Clock } from "lucide-react";
import { Link } from "react-router-dom";

import { ArticleCard } from "@/components/articles/ArticleCard";
import { EditorialGrid } from "@/components/articles/EditorialGrid";
import { LiveGamesSection } from "@/components/home/LiveGamesSection";
import { LoadingState } from "@/components/ui/LoadingState";
import { Tag } from "@/components/ui/Tag";
import { useArticles } from "@/hooks/useArticles";
import { articleUrl, formatShortDate } from "@/lib/format";
import type { ArticleListItem } from "@/types/article";

/**
 * Home. Busca os artigos publicados uma única vez e separa em memória —
 * réplica do comportamento do site original: `featured` (até 3, o destaque
 * principal + até 2 cards laterais), `latestNews` (até 4 da categoria
 * "notícia") e `latestAnalyses` (até 3 da categoria "análise").
 */
export default function Home() {
  const { data: articles, isLoading } = useArticles();

  if (isLoading) return <LoadingState />;

  const featured = (articles ?? []).filter((a) => a.featured).slice(0, 3);
  const latestNews = (articles ?? []).filter((a) => a.category === "noticia").slice(0, 4);
  const latestAnalyses = (articles ?? []).filter((a) => a.category === "analise").slice(0, 3);

  const [mainFeatured, ...sideFeatured] = featured;

  return (
    <div>
      <LiveGamesSection />

      {mainFeatured && (
        <section className="mb-12 border-b-2 border-stone-800 pb-10">
          <div className="grid gap-8 lg:grid-cols-3">
            <Link to={articleUrl(mainFeatured.slug)} className="group block lg:col-span-2">
              <div className="mb-4 aspect-16/9 overflow-hidden bg-stone-200">
                {mainFeatured.image && (
                  <img
                    src={mainFeatured.image}
                    alt={mainFeatured.title}
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                )}
              </div>
              <div className="mb-3 flex flex-wrap gap-2">
                {mainFeatured.competition && <Tag label={mainFeatured.competition} variant="accent" />}
                <Tag label={mainFeatured.category} />
              </div>
              <h2 className="font-serif text-3xl font-bold text-stone-900 sm:text-4xl lg:text-5xl">
                {mainFeatured.title}
              </h2>
              {mainFeatured.subtitle && (
                <p className="mt-3 line-clamp-2 text-lg text-stone-600">{mainFeatured.subtitle}</p>
              )}
              <div className="mt-4 flex items-center gap-1 text-xs text-stone-400">
                {mainFeatured.author && <span className="font-medium text-stone-500">{mainFeatured.author}</span>}
                {mainFeatured.author && <span>|</span>}
                <span>{formatShortDate(mainFeatured.published_at)}</span>
              </div>
            </Link>

            <div className="space-y-6">
              {sideFeatured.map((article) => (
                <SideFeaturedCard key={article.id} article={article} />
              ))}
            </div>
          </div>
        </section>
      )}

      {latestNews.length > 0 && (
        <section className="mb-12 border-b border-stone-300 pb-10">
          <SectionHeader title="Últimas Notícias" to="/noticias" />
          <EditorialGrid columns={4}>
            {latestNews.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </EditorialGrid>
        </section>
      )}

      {latestAnalyses.length > 0 && (
        <section className="mb-8">
          <SectionHeader title="Análises Recentes" to="/analises" />
          <EditorialGrid columns={3}>
            {latestAnalyses.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </EditorialGrid>
        </section>
      )}

      {!mainFeatured && latestNews.length === 0 && latestAnalyses.length === 0 && (
        <p className="py-16 text-center text-stone-400">
          Nenhum artigo publicado ainda — publique o primeiro pelo{" "}
          <a className="underline" href="/admin/">
            painel administrativo
          </a>
          .
        </p>
      )}
    </div>
  );
}

function SectionHeader({ title, to }: { title: string; to: string }) {
  return (
    <div className="mb-6 flex items-end justify-between">
      <h3 className="font-serif text-2xl font-bold text-stone-900">{title}</h3>
      <Link to={to} className="flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-stone-900">
        Ver todas
        <ArrowRight className="h-4 w-4" />
      </Link>
    </div>
  );
}

function SideFeaturedCard({ article }: { article: ArticleListItem }) {
  return (
    <Link to={articleUrl(article.slug)} className="group block">
      <div className="mb-2 aspect-16/9 overflow-hidden bg-stone-200">
        {article.image && (
          <img
            src={article.image}
            alt={article.title}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        )}
      </div>
      <h4 className="line-clamp-2 font-serif text-lg font-bold text-stone-900">{article.title}</h4>
      <div className="mt-1 flex items-center gap-1 text-xs text-stone-400">
        {article.author && <span className="font-medium text-stone-500">{article.author}</span>}
        <Clock className="ml-1 h-3 w-3" />
        <span>{article.read_time} min</span>
      </div>
    </Link>
  );
}
