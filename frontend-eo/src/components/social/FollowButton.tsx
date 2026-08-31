import { UserMinus, UserPlus } from "lucide-react";

import { useAuth } from "@/hooks/useAuth";
import { useFollowUser, useIsFollowing, useUnfollowUser } from "@/hooks/useSocial";

/** Botão de seguir/deixar de seguir outro usuário — escondido quando deslogado ou olhando o próprio perfil. */
export function FollowButton({ targetId }: { targetId: string }) {
  const { profile, isAuthenticated } = useAuth();
  const { isFollowing, relationId, isLoading } = useIsFollowing(targetId);
  const seguir = useFollowUser();
  const deixarDeSeguir = useUnfollowUser();

  if (!isAuthenticated || profile?.user === targetId) return null;

  const pendente = seguir.isPending || deixarDeSeguir.isPending;

  function handleClick() {
    if (isFollowing && relationId) {
      deixarDeSeguir.mutate({ relationId, targetId });
    } else {
      seguir.mutate(targetId);
    }
  }

  return (
    <button
      onClick={handleClick}
      disabled={isLoading || pendente}
      className={`inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold uppercase tracking-wide transition-colors disabled:opacity-50 ${
        isFollowing ? "border border-stone-300 text-stone-600 hover:border-red-300 hover:text-red-600" : "bg-stone-900 text-paper hover:bg-stone-700"
      }`}
    >
      {isFollowing ? (
        <>
          <UserMinus className="h-3.5 w-3.5" /> Seguindo
        </>
      ) : (
        <>
          <UserPlus className="h-3.5 w-3.5" /> Seguir
        </>
      )}
    </button>
  );
}
