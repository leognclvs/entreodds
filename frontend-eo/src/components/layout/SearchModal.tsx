import { useQuery } from "@tanstack/react-query";
import { Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "@/lib/api";
import { articleUrl } from "@/lib/format";
import type { ArticleListItem } from "@/types/article";

/**
 * Modal de busca global, aberto por Ctrl/Cmd+K ou pelo botão "Buscar" da
 * Navbar. Busca direto na API (`?search=`, suportado por
 * `apps.content.ArticleViewSet.search_fields` no backend) com um pequeno
 * debounce manual (o `useQuery` só refaz a busca quando `termo` já parou de
 * mudar por 300ms) para não disparar uma requisição a cada tecla digitada.
 */
export function SearchModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [termo, setTermo] = useState("");
  const [termoDebounced, setTermoDebounced] = useState("");

  useEffect(() => {
    const id = setTimeout(() => setTermoDebounced(termo), 300);
    return () => clearTimeout(id);
  }, [termo]);

  useEffect(() => {
    if (!open) {
      setTermo("");
      setTermoDebounced("");
    }
  }, [open]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    if (open) document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const { data: resultados, isFetching } = useQuery({
    queryKey: ["search", termoDebounced],
    queryFn: async () => {
      const { data } = await api.get<{ results: ArticleListItem[] }>("/content/articles/", {
        params: { search: termoDebounced },
      });
      return data.results;
    },
    enabled: termoDebounced.length >= 2,
  });

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-stone-900/40 px-4 pt-24" onClick={onClose}>
      <div
        className="w-full max-w-xl bg-paper shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b border-stone-200 px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-stone-400" />
          <input
            autoFocus
            value={termo}
            onChange={(event) => setTermo(event.target.value)}
            placeholder="Buscar artigos..."
            className="w-full bg-transparent text-sm text-stone-900 placeholder:text-stone-400 focus:outline-none"
          />
          <button onClick={onClose} className="text-stone-400 hover:text-stone-700">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-96 overflow-y-auto">
          {termoDebounced.length < 2 && (
            <p className="px-4 py-6 text-center text-sm text-stone-400">Digite ao menos 2 caracteres para buscar.</p>
          )}
          {termoDebounced.length >= 2 && isFetching && (
            <p className="px-4 py-6 text-center text-sm text-stone-400">Buscando...</p>
          )}
          {termoDebounced.length >= 2 && !isFetching && resultados?.length === 0 && (
            <p className="px-4 py-6 text-center text-sm text-stone-400">Nenhum artigo encontrado.</p>
          )}
          {resultados?.map((artigo) => (
            <Link
              key={artigo.id}
              to={articleUrl(artigo.slug)}
              onClick={onClose}
              className="block border-b border-stone-100 px-4 py-3 hover:bg-stone-50"
            >
              <p className="font-serif text-sm font-bold text-stone-900">{artigo.title}</p>
              {artigo.summary && <p className="mt-0.5 line-clamp-1 text-xs text-stone-500">{artigo.summary}</p>}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
