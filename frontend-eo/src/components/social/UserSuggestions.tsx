import { Users } from "lucide-react";
import { Link } from "react-router-dom";

import { legacyPagesEnabled } from "@/config/productFeatures";
import { FollowButton } from "@/components/social/FollowButton";
import { LoadingState } from "@/components/ui/LoadingState";
import { useUserSuggestions } from "@/hooks/useSocial";

/** "Sugestões para você" — réplica de `UserSuggestions.tsx` do projeto original, montado sobre `GET /api/social/suggestions/`. Não renderiza nada (nem título) se não houver sugestões, mesmo comportamento do original. */
export function UserSuggestions({ limit = 5, title = "Sugestões para você" }: { limit?: number; title?: string }) {
  const { data: sugestoes, isLoading } = useUserSuggestions(limit);

  if (isLoading) return <LoadingState label="Buscando sugestões..." />;
  if (!sugestoes || sugestoes.length === 0) return null;

  return (
    <div className="border border-stone-200 bg-white p-4">
      <h3 className="mb-3 flex items-center gap-1.5 text-xs font-bold tracking-wider text-stone-500 uppercase">
        <Users size={13} /> {title}
      </h3>
      <div className="space-y-3">
        {sugestoes.map((s) => (
          <div key={s.user_id} className="flex items-center gap-2.5">
            <Link to={`/perfil/${s.username}`} className="flex min-w-0 flex-1 items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-stone-200">
                {s.avatar ? (
                  <img src={s.avatar} alt="" className="h-full w-full object-cover" />
                ) : (
                  <span className="text-[10px] font-bold text-stone-600">{s.name.slice(0, 2).toUpperCase()}</span>
                )}
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-stone-800">{s.name || s.username}</p>
                {legacyPagesEnabled && <p className="text-[10px] text-stone-400">Nível {s.level}</p>}
              </div>
            </Link>
            <FollowButton targetId={s.user_id} />
          </div>
        ))}
      </div>
    </div>
  );
}
