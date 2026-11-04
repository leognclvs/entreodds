import { Bookmark, BookmarkCheck, Clock } from "lucide-react";
import { Link } from 'react-router-dom';

import { CommentsSection } from "@/components/comments/CommentsSection";
import { Tag } from "@/components/ui/Tag";
import { useAuth } from "@/hooks/useAuth";
import { useIsArticleSaved, useSavedPosts, useSaveArticle, useUnsaveArticle } from "@/hooks/useTools";
import { formatShortDate } from "@/lib/format";
import type { Article, ArticleListItem } from "@/types/article";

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

function humanizarChave(chave: string): string {
  return chave.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatarValor(valor: unknown): string {
  if (valor === null || valor === undefined || valor === "") return "—";
  if (typeof valor === "boolean") return valor ? "Sim" : "Não";
  if (Array.isArray(valor)) return valor.length ? valor.map((v) => (typeof v === "object" ? JSON.stringify(v) : String(v))).join(", ") : "—";
  if (typeof valor === "object") return JSON.stringify(valor);
  return String(valor);
}

/**
 * Grid genérico de "dados estruturados" — usado para renderizar os campos
 * de dict aberto do artigo (`metrics`, `game_projection`, `recent_form`,
 * `market_analysis`) como algo visual em vez de texto corrido. Cobre o
 * pedido de artigos de Estatísticas "mostrarem dados" e de Odds "mostrarem
 * análises de oportunidades, com probabilidades" sem exigir um model novo:
 * esses campos já existem em `Article` (dict aberto, ver docstring do
 * model), só faltava exibi-los — o formulário admin já permite editá-los
 * como JSON.
 */
function BlocoDadosEstruturados({ titulo, dados, destaque = false }: { titulo: string; dados: Record<string, unknown> | null | undefined; destaque?: boolean }) {
  if (!dados || Object.keys(dados).length === 0) return null;
  return (
    <div className={`my-6 border p-4 ${destaque ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 bg-stone-50"}`}>
      <h3 className={`mb-3 font-serif text-sm font-bold uppercase tracking-wide ${destaque ? "text-paper" : "text-stone-900"}`}>{titulo}</h3>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
        {Object.entries(dados).map(([chave, valor]) => (
          <div key={chave}>
            <dt className={`text-[11px] uppercase tracking-wide ${destaque ? "text-stone-400" : "text-stone-400"}`}>{humanizarChave(chave)}</dt>
            <dd className={`text-sm font-semibold ${destaque ? "text-paper" : "text-stone-900"}`}>{formatarValor(valor)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Conteúdo do artigo em si — extraído para ser reaproveitado pelas duas rotas de detalhe (`/artigo/:slug` e `/football/{categoria}/{competição}/{n}`, ver `pages/ArticleDetail.tsx`/`pages/ArticleDetailByPath.tsx`). */
export function ArticleView({ article }: { article: Article }) {
  const { isAuthenticated } = useAuth();

  return (
    <article className="mx-auto max-w-3xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          {article.competition && <Tag label={article.competition} variant="accent" />}
          <Tag label={article.category} />
        </div>
        {isAuthenticated && <BotaoSalvar slug={article.slug} article={article} />}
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
        {article.has_access === false ? <div className="my-6 rounded border border-stone-200 p-6"><p className="text-xs uppercase tracking-widest">Análise Premium</p><p className="my-4">{article.summary}</p><Link to="/premium" className="underline">Assine para ler a análise completa</Link></div> : article.content}
      </div>

      {article.confidence_level !== null && (
        <div className="my-6">
          <p className="mb-1 flex justify-between text-xs font-semibold uppercase tracking-wide text-stone-500">
            <span>Confiança da análise</span>
            <span>{article.confidence_level}%</span>
          </p>
          <div className="h-2 w-full bg-stone-200">
            <div className="h-2 bg-stone-900" style={{ width: `${Math.min(100, Math.max(0, article.confidence_level))}%` }} />
          </div>
        </div>
      )}

      <BlocoDadosEstruturados titulo="Projeção do Confronto" dados={article.game_projection} />
      <BlocoDadosEstruturados titulo="Dados e Métricas" dados={article.metrics} />
      <BlocoDadosEstruturados titulo="Forma Recente" dados={article.recent_form} />
      <BlocoDadosEstruturados titulo="Probabilidades e Oportunidades" dados={article.market_analysis} destaque />

      {article.tactical_notes && article.tactical_notes.length > 0 && (
        <div className="my-6">
          <h3 className="mb-2 font-serif text-sm font-bold uppercase tracking-wide text-stone-900">Notas Táticas</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm text-stone-700">
            {article.tactical_notes.map((nota, i) => (
              <li key={i}>{nota}</li>
            ))}
          </ul>
        </div>
      )}

      <CommentsSection articleId={article.id} />
    </article>
  );
}
