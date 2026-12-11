import { useEffect, useState } from "react";

/** Escudo/logo. Sem imagem cadastrada — ou se ela falhar ao carregar — cai num quadrado com a inicial do nome: nunca deixa um ícone quebrado. */
export function TeamLogo({ name, logoUrl, size = 20 }: { name: string; logoUrl?: string | null; size?: number }) {
  const [falhou, setFalhou] = useState(false);
  useEffect(() => setFalhou(false), [logoUrl]);

  if (logoUrl && !falhou) {
    return (
      <img
        src={logoUrl}
        alt={name}
        loading="lazy"
        onError={() => setFalhou(true)}
        style={{ width: size, height: size }}
        className="object-contain"
      />
    );
  }

  return (
    <span
      style={{ width: size, height: size }}
      className="flex shrink-0 items-center justify-center rounded-sm bg-stone-200 text-[10px] font-bold text-stone-500"
    >
      {name.charAt(0).toUpperCase()}
    </span>
  );
}
