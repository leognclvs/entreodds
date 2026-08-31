import { clsx } from "clsx";
import { useMemo, useState } from "react";

import { ArticleCard } from "@/components/articles/ArticleCard";
import { EditorialGrid } from "@/components/articles/EditorialGrid";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useArticles } from "@/hooks/useArticles";

/**
 * Listagem de notícias. Busca só a categoria "noticia" da API (o filtro de
 * CATEGORIA é feito no servidor — `?category=noticia`), e filtra por
 * COMPETIÇÃO em memória, já que as competições disponíveis dependem de
 * quais artigos existem agora (não é uma lista fixa).
 */
export default function Noticias() {
  const { data: articles, isLoading } = useArticles({ category: "noticia" });
  const [competicao, setCompeticao] = useState<string>("Todas");

  const competicoes = useMemo(() => {
    const unicas = new Set((articles ?? []).map((a) => a.competition).filter(Boolean));
    return ["Todas", ...Array.from(unicas)];
  }, [articles]);

  const filtrados = useMemo(() => {
    if (!articles) return [];
    if (competicao === "Todas") return articles;
    return articles.filter((a) => a.competition === competicao);
  }, [articles, competicao]);

  if (isLoading) return <LoadingState />;

  const [destaque, ...resto] = filtrados;

  return (
    <div>
      <div className="mb-8 flex flex-wrap gap-2">
        {competicoes.map((c) => (
          <button
            key={c}
            onClick={() => setCompeticao(c)}
            className={clsx(
              "border px-3 py-1.5 text-xs font-semibold tracking-wider uppercase",
              competicao === c
                ? "border-stone-800 bg-stone-800 text-paper"
                : "border-stone-300 text-stone-600 hover:border-stone-500",
            )}
          >
            {c}
          </button>
        ))}
      </div>

      {filtrados.length === 0 && <EmptyState />}

      {destaque && (
        <div className="mb-10 border-b border-stone-300 pb-10">
          <ArticleCard article={destaque} variant="featured" />
        </div>
      )}

      {resto.length > 0 && (
        <EditorialGrid columns={3}>
          {resto.map((article) => (
            <ArticleCard key={article.id} article={article} />
          ))}
        </EditorialGrid>
      )}
    </div>
  );
}
