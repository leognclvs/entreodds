import { Reply, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";

import { useAuth } from "@/hooks/useAuth";
import { isAdminEmail } from "@/lib/adminAccess";
import { formatShortDate } from "@/lib/format";
import type { Comment } from "@/types/social";

interface Props {
  comment: Comment;
  onReply: (parentId: string, username: string) => void;
  onDelete: (commentId: string) => void;
  deleting: boolean;
  isReply?: boolean;
}

/** Um comentário (ou resposta, quando `isReply`) — réplica visual de `CommentItem.tsx` do projeto original, sem o selo de reputação (exigiria buscar `UserStats` extra por autor). */
export function CommentItem({ comment, onReply, onDelete, deleting, isReply = false }: Props) {
  const { profile } = useAuth();
  const podeExcluir = Boolean(profile) && (profile?.user === comment.user || isAdminEmail(profile?.email));

  return (
    <div className={isReply ? "ml-9 mt-3" : ""}>
      <div className="flex gap-2.5">
        <Link to={`/perfil/${comment.username}`} className="shrink-0">
          <div className="flex h-8 w-8 items-center justify-center overflow-hidden rounded-full bg-stone-200">
            <span className="text-[10px] font-bold text-stone-600">{comment.username.slice(0, 2).toUpperCase()}</span>
          </div>
        </Link>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <Link to={`/perfil/${comment.username}`} className="text-xs font-bold text-stone-900 hover:underline">
              {comment.username}
            </Link>
            <span className="text-[10px] text-stone-400">{formatShortDate(comment.created_at)}</span>
          </div>
          <p className="mt-1 text-sm leading-relaxed text-stone-700">{comment.body}</p>
          <div className="mt-1.5 flex items-center gap-3">
            {!isReply && (
              <button
                onClick={() => onReply(comment.id, comment.username)}
                className="inline-flex items-center gap-1 text-[10px] font-semibold text-stone-400 hover:text-stone-700"
              >
                <Reply size={11} /> Responder
              </button>
            )}
            {podeExcluir && (
              <button
                onClick={() => onDelete(comment.id)}
                disabled={deleting}
                className="inline-flex items-center gap-1 text-[10px] font-semibold text-stone-400 hover:text-red-600 disabled:opacity-50"
              >
                <Trash2 size={11} /> Excluir
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
