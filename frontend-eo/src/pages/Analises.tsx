import { clsx } from "clsx";
import { useMemo, useState } from "react";

import { ArticleCard } from "@/components/articles/ArticleCard";
import { EditorialGrid } from "@/components/articles/EditorialGrid";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { Tag } from "@/components/ui/Tag";
import { useArticles } from "@/hooks/useArticles";
import type { ArticleListItem } from "@/types/article";

const FILTROS = ["Todas", "Pré-jogo", "Pós-jogo", "Tática", "Estatística"];

function temTag(article: ArticleListItem, trecho: string) {
  return article.tags.some((t) => t.toLowerCase().includes(trecho.toLowerCase()));
}

export default function Analises() {
  const { data: articles, isLoading } = useArticles({ category: "analise" });
  const [filtro, setFiltro] = useState("Todas");

  const filtrados = useMemo(() => {
    if (!articles) return [];
    if (filtro === "Todas") return articles;
    return articles.filter((a) => temTag(a, filtro.replace("-jogo", "")));
  }, [articles, filtro]);

  if (isLoading) return <LoadingState />;

  const [destaque, ...resto] = filtrados;
  const preJogo = resto.filter((a) => temTag(a, "pré"));
  const posJogo = resto.filter((a) => temTag(a, "pós"));
  const leituras = resto.filter((a) => !temTag(a, "pré") && !temTag(a, "pós"));

  return (
    <div>
      <div className="mb-8 flex flex-wrap gap-2">
        {FILTROS.map((f) => (
          <button
            key={f}
            onClick={() => setFiltro(f)}
            className={clsx(
              "border px-3 py-1.5 text-xs font-semibold tracking-wider uppercase",
              filtro === f
                ? "border-stone-800 bg-stone-800 text-paper"
                : "border-stone-300 text-stone-600 hover:border-stone-500",
            )}
          >
            {f}
          </button>
        ))}
      </div>

      {filtrados.length === 0 && <EmptyState />}

      {destaque && (
        <div className="mb-10 border-b border-stone-300 pb-10">
          <div className="mb-3 flex flex-wrap gap-2">
            <Tag label="Análise em Destaque" variant="accent" />
          </div>
          <ArticleCard article={destaque} variant="featured" />
        </div>
      )}

      {preJogo.length > 0 && (
        <section className="mb-10">
          <h3 className="mb-4 border-b border-stone-200 pb-2 font-serif text-xl font-bold text-stone-900">
            Pré-Jogos
          </h3>
          <EditorialGrid columns={2}>
            {preJogo.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </EditorialGrid>
        </section>
      )}

      {posJogo.length > 0 && (
        <section className="mb-10">
          <h3 className="mb-4 border-b border-stone-200 pb-2 font-serif text-xl font-bold text-stone-900">
            Pós-Jogo
          </h3>
          <EditorialGrid columns={2}>
            {posJogo.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </EditorialGrid>
        </section>
      )}

      {leituras.length > 0 && (
        <section className="mb-8">
          <h3 className="mb-4 border-b border-stone-200 pb-2 font-serif text-xl font-bold text-stone-900">
            Leituras Recomendadas
          </h3>
          <EditorialGrid columns={3}>
            {leituras.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </EditorialGrid>
        </section>
      )}
    </div>
  );
}
