import { clsx } from "clsx";
import { Plus, Star, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useDeleteArticle } from "@/hooks/useAdminArticles";
import { useArticles } from "@/hooks/useArticles";
import { formatShortDate } from "@/lib/format";
import { AutoresTab } from "@/pages/admin/conteudo/AutoresTab";
import type { ArticleStatus } from "@/types/article";

type Secao = "artigos" | "autores";
type ArticleTab = ArticleStatus | "todos";

const SECOES: { id: Secao; label: string }[] = [
  { id: "artigos", label: "Artigos" },
  { id: "autores", label: "Autores" },
];

const STATUS_TABS: { id: ArticleTab; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "publicado", label: "Publicados" },
  { id: "rascunho", label: "Rascunhos" },
  { id: "arquivado", label: "Arquivados" },
];

const STATUS_BADGE: Record<ArticleStatus, string> = {
  publicado: "bg-emerald-100 text-emerald-800",
  rascunho: "bg-amber-100 text-amber-800",
  arquivado: "bg-stone-200 text-stone-600",
};

/** Conteúdo Editorial: artigos (lista, filtro por status, exclusão) e autores (CRUD, aba "Autores" — novo, `AuthorViewSet` já era staff-write, só faltava o frontend). */
export default function AdminArticles() {
  const [secao, setSecao] = useState<Secao>("artigos");

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Conteúdo Editorial</h2>
          <p className="text-sm text-stone-500">Artigos, notícias, análises e autores do site.</p>
        </div>
        {secao === "artigos" && (
          <Link
            to="/admin/conteudo/novo"
            className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
          >
            <Plus className="h-3.5 w-3.5" />
            Novo Artigo
          </Link>
        )}
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {SECOES.map((item) => (
          <button
            key={item.id}
            onClick={() => setSecao(item.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              secao === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {secao === "artigos" && <ArtigosTab />}
      {secao === "autores" && <AutoresTab />}
    </div>
  );
}

function ArtigosTab() {
  const [aba, setAba] = useState<ArticleTab>("todos");
  const { data: artigos, isLoading } = useArticles(aba === "todos" ? {} : { status: aba });
  const excluir = useDeleteArticle();

  function handleExcluir(slug: string, titulo: string) {
    if (!window.confirm(`Excluir o artigo "${titulo || slug}"? Essa ação não pode ser desfeita.`)) return;
    excluir.mutate(slug);
  }

  return (
    <div>
      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {STATUS_TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setAba(tab.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === tab.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !artigos || artigos.length === 0 ? (
        <EmptyState title="Nenhum artigo encontrado" description="Crie o primeiro artigo pelo botão acima." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Título</th>
                <th className="py-2 text-left">Categoria</th>
                <th className="py-2 text-left">Status</th>
                <th className="py-2 text-left">Publicado em</th>
                <th className="w-10 py-2 text-center">Destaque</th>
                <th className="w-16 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {artigos.map((a) => (
                <tr key={a.slug} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 pr-2">
                    <Link to={`/admin/conteudo/${a.slug}`} className="font-semibold text-stone-900 hover:underline">
                      {a.title || a.slug}
                    </Link>
                  </td>
                  <td className="py-2.5 text-stone-500 capitalize">{a.category}</td>
                  <td className="py-2.5">
                    <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_BADGE[a.status]}`}>{a.status}</span>
                  </td>
                  <td className="py-2.5 text-stone-500">{formatShortDate(a.published_at)}</td>
                  <td className="py-2.5 text-center">{a.featured && <Star className="mx-auto h-3.5 w-3.5 fill-amber-400 text-amber-400" />}</td>
                  <td className="py-2.5 text-center">
                    <button
                      onClick={() => handleExcluir(a.slug, a.title)}
                      className="text-stone-400 hover:text-red-600"
                      title="Excluir"
                    >
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
