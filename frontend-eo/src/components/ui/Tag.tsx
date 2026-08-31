import { clsx } from "clsx";

type TagVariant = "default" | "accent" | "muted";

const VARIANT_CLASSES: Record<TagVariant, string> = {
  default: "bg-stone-200 text-stone-700",
  accent: "bg-stone-800 text-paper",
  muted: "border border-stone-300 text-stone-500",
};

/** Selo pequeno em caixa alta (categoria do artigo, competição, "Análise em Destaque"...). */
export function Tag({ label, variant = "default" }: { label: string; variant?: TagVariant }) {
  return (
    <span
      className={clsx(
        "inline-block px-2 py-0.5 text-[10px] font-semibold tracking-wider uppercase sm:text-xs",
        VARIANT_CLASSES[variant],
      )}
    >
      {label}
    </span>
  );
}
