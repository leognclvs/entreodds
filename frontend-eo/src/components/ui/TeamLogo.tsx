/** Escudo do time. Sem imagem cadastrada, cai num quadrado com a inicial do nome — nunca deixa um espaço vazio/quebrado. */
export function TeamLogo({ name, logoUrl, size = 20 }: { name: string; logoUrl?: string | null; size?: number }) {
  if (logoUrl) {
    return (
      <img
        src={logoUrl}
        alt={name}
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
