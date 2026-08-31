import { Trash2 } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSavedPosts, useUnsaveArticle } from "@/hooks/useTools";
import { articleUrl, formatShortDate } from "@/lib/format";

export function SavedArticlesTab() {
  const { data: salvos, isLoading } = useSavedPosts();
  const remover = useUnsaveArticle();

  if (isLoading) return <LoadingState />;
  if (!salvos || salvos.length === 0) {
    return <EmptyState title="Nenhum artigo salvo" description='Use o botão "Salvar" na página de um artigo para guardá-lo aqui.' />;
  }

  return (
    <div className="space-y-1">
      {salvos.map((s) => (
        <div key={s.id} className="flex items-center gap-3 border-b border-stone-100 py-3">
          {s.article_image_url && (
            <img src={s.article_image_url} alt="" className="h-14 w-20 shrink-0 object-cover" />
          )}
          <div className="min-w-0 flex-1">
            <Link to={articleUrl(s.article_slug)} className="block truncate font-semibold text-stone-900 hover:underline">
              {s.article_title}
            </Link>
            <p className="text-xs text-stone-400">Salvo em {formatShortDate(s.saved_at)}</p>
          </div>
          <button onClick={() => remover.mutate(s.id)} className="shrink-0 text-stone-400 hover:text-red-600" title="Remover">
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
