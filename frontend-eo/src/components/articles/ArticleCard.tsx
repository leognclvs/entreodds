import { Clock } from "lucide-react";
import { Link } from "react-router-dom";

import { Tag } from "@/components/ui/Tag";
import { articleUrl, formatShortDate } from "@/lib/format";
import type { ArticleCategory, ArticleListItem } from "@/types/article";

const CATEGORY_LABEL: Record<ArticleCategory, string> = {
  noticia: "Notícia",
  analise: "Análise",
  estatisticas: "Estatísticas",
  odds: "Probabilidades",
};

type ArticleCardVariant = "default" | "featured" | "compact";

/**
 * Card de artigo — o componente mais reaproveitado do site (Home,
 * Notícias, Análises e qualquer listagem futura passam por aqui). Três
 * variantes, todas cobrindo o card inteiro com um único `<Link>` (o card
 * inteiro é clicável, não só o título):
 *
 * - `default`: imagem em cima, texto embaixo — usado nas grids normais.
 * - `featured`: imagem e texto lado a lado (2 colunas a partir de `md`) —
 *   usado no destaque principal de Notícias/Análises e nos cards menores
 *   da Home.
 * - `compact`: sem imagem, só uma linha de texto com borda inferior — para
 *   listagens densas (não usado nas 3 páginas atuais, mas útil em telas
 *   futuras como uma sidebar "mais lidas").
 */
export function ArticleCard({ article, variant = "default" }: { article: ArticleListItem; variant?: ArticleCardVariant }) {
  const href = articleUrl(article);
  const metaAuthor = article.author || article.author_username;

  if (variant === "compact") {
    return (
      <Link to={href} className="group block border-b border-stone-200 py-3">
        <p className="font-serif text-base font-bold text-stone-900 group-hover:underline">{article.title}</p>
        <p className="mt-1 text-xs text-stone-400">
          {metaAuthor && <span className="font-medium text-stone-500">{metaAuthor}</span>}
          {metaAuthor && " | "}
          {formatShortDate(article.published_at)}
        </p>
      </Link>
    );
  }

  if (variant === "featured") {
    return (
      <Link to={href} className="group grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="aspect-16/10 overflow-hidden bg-stone-200">
          {article.image && (
            <img
              src={article.image}
              alt={article.title}
              className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
            />
          )}
        </div>
        <div className="flex flex-col justify-center py-2">
          <div className="mb-3 flex flex-wrap gap-2">
            {article.competition && <Tag label={article.competition} variant="accent" />}
            <Tag label={CATEGORY_LABEL[article.category]} />
          </div>
          <h3 className="font-serif text-2xl font-bold text-stone-900 sm:text-3xl lg:text-4xl">{article.title}</h3>
          {article.subtitle && <p className="mt-3 line-clamp-3 text-stone-600">{article.subtitle}</p>}
          <div className="mt-4 flex items-center gap-1 text-xs text-stone-400">
            {metaAuthor && <span className="font-medium text-stone-500">{metaAuthor}</span>}
            {metaAuthor && <span>|</span>}
            <span>{formatShortDate(article.published_at)}</span>
            <span>|</span>
            <Clock className="h-3 w-3" />
            <span>{article.read_time} min</span>
          </div>
        </div>
      </Link>
    );
  }

  return (
    <Link to={href} className="group block">
      <div className="mb-3 aspect-16/10 overflow-hidden bg-stone-200">
        {article.image && (
          <img
            src={article.image}
            alt={article.title}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        )}
      </div>
      <div className="mb-2 flex flex-wrap gap-2">
        {article.competition && <Tag label={article.competition} variant="accent" />}
        <Tag label={CATEGORY_LABEL[article.category]} />
      </div>
      <h3 className="line-clamp-3 font-serif text-lg font-bold text-stone-900 sm:text-xl">{article.title}</h3>
      {article.summary && <p className="mt-2 line-clamp-2 text-sm text-stone-500">{article.summary}</p>}
      <div className="mt-3 flex items-center gap-1 text-xs text-stone-400">
        {metaAuthor && <span className="font-medium text-stone-500">{metaAuthor}</span>}
        {metaAuthor && <span>|</span>}
        <span>{formatShortDate(article.published_at)}</span>
        <span>|</span>
        <Clock className="h-3 w-3" />
        <span>{article.read_time} min</span>
      </div>
    </Link>
  );
}
