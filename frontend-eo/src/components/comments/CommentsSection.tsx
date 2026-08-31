import { MessageSquare, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { CommentItem } from "@/components/comments/CommentItem";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useComments, useDeleteComment, usePostComment } from "@/hooks/useSocial";

/** Seção de comentários de um artigo — réplica de `CommentsSection.tsx`/`CommentItem.tsx` do projeto original, montada sobre `CommentViewSet` (`apps.social`). Respostas (`parent`) são exibidas com um nível de indentação, sem permitir responder a uma resposta (mesma regra do original). */
export function CommentsSection({ articleId }: { articleId: string }) {
  const { isAuthenticated } = useAuth();
  const { data: comments, isLoading } = useComments(articleId);
  const postar = usePostComment(articleId);
  const excluir = useDeleteComment(articleId);

  const [body, setBody] = useState("");
  const [replyTo, setReplyTo] = useState<{ id: string; username: string } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [excluindoId, setExcluindoId] = useState<string | null>(null);

  const raizes = (comments ?? []).filter((c) => !c.parent);
  const respostasPorPai = new Map<string, typeof raizes>();
  for (const c of comments ?? []) {
    if (!c.parent) continue;
    const lista = respostasPorPai.get(c.parent) ?? [];
    lista.push(c);
    respostasPorPai.set(c.parent, lista);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!body.trim()) return;
    setErro(null);
    try {
      await postar.mutateAsync({ body: body.trim(), parent: replyTo?.id });
      setBody("");
      setReplyTo(null);
    } catch {
      setErro("Não foi possível publicar o comentário. Tente novamente.");
    }
  }

  async function handleDelete(commentId: string) {
    setExcluindoId(commentId);
    try {
      await excluir.mutateAsync(commentId);
    } finally {
      setExcluindoId(null);
    }
  }

  return (
    <div className="mt-10 border-t border-stone-200 pt-8">
      <h2 className="mb-5 flex items-center gap-2 font-serif text-xl font-bold text-stone-900">
        <MessageSquare size={18} /> Comentários {comments && comments.length > 0 && `(${comments.length})`}
      </h2>

      <form onSubmit={handleSubmit} className="mb-6">
        {replyTo && (
          <div className="mb-1.5 flex items-center justify-between px-1 text-xs text-stone-500">
            <span>
              Respondendo a <strong>{replyTo.username}</strong>
            </span>
            <button type="button" onClick={() => setReplyTo(null)} className="text-stone-400 hover:text-stone-700">
              <X size={12} />
            </button>
          </div>
        )}
        <textarea
          value={body}
          onChange={(event) => setBody(event.target.value)}
          rows={3}
          maxLength={2000}
          disabled={!isAuthenticated}
          placeholder={isAuthenticated ? "Escreva um comentário..." : "Entre na sua conta para comentar"}
          className="w-full resize-none border border-stone-300 bg-white px-3 py-2.5 text-sm text-stone-900 transition-colors focus:border-stone-600 focus:outline-none disabled:bg-stone-50 disabled:text-stone-400"
        />
        {erro && <p className="mt-1 text-xs text-red-600">{erro}</p>}
        <div className="mt-2 flex items-center justify-end gap-3">
          {!isAuthenticated && (
            <Link to="/entrar" className="text-xs font-semibold text-stone-500 underline underline-offset-2 hover:text-stone-800">
              Entrar
            </Link>
          )}
          <button
            type="submit"
            disabled={!isAuthenticated || postar.isPending || !body.trim()}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wider text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {postar.isPending ? "Enviando..." : "Comentar"}
          </button>
        </div>
      </form>

      {isLoading ? (
        <LoadingState />
      ) : raizes.length === 0 ? (
        <p className="py-8 text-center text-sm text-stone-400">Seja o primeiro a comentar.</p>
      ) : (
        <div className="space-y-5">
          {raizes.map((c) => (
            <div key={c.id}>
              <CommentItem
                comment={c}
                onReply={(id, username) => setReplyTo({ id, username })}
                onDelete={handleDelete}
                deleting={excluindoId === c.id}
              />
              {(respostasPorPai.get(c.id) ?? []).map((resposta) => (
                <CommentItem
                  key={resposta.id}
                  comment={resposta}
                  onReply={(id, username) => setReplyTo({ id, username })}
                  onDelete={handleDelete}
                  deleting={excluindoId === resposta.id}
                  isReply
                />
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
