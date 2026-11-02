import { useState } from "react";
import { clsx } from "clsx";

/** Foto redonda do jogador; sem foto (ou se a imagem falhar) mostra a inicial do nome. */
export function PlayerAvatar({ photo, name, className = "h-8 w-8" }: { photo?: string | null; name: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  if (photo && !failed) {
    return <img src={photo} alt="" loading="lazy" onError={() => setFailed(true)} className={clsx("shrink-0 rounded-full bg-stone-100 object-cover", className)} />;
  }
  return (
    <span aria-hidden className={clsx("flex shrink-0 items-center justify-center rounded-full bg-stone-100 font-serif text-xs font-bold text-stone-500", className)}>
      {name.trim().charAt(0).toUpperCase()}
    </span>
  );
}
