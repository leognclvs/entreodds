import type { LucideIcon } from "lucide-react";
import { FileText } from "lucide-react";

export function EmptyState({
  title = "Nenhum conteúdo encontrado",
  description,
  icon: Icon = FileText,
}: {
  title?: string;
  description?: string;
  icon?: LucideIcon;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <Icon className="mb-4 h-10 w-10 text-stone-300" strokeWidth={1.5} />
      <p className="font-serif text-lg font-semibold text-stone-700">{title}</p>
      {description && <p className="mt-1 text-sm text-stone-500">{description}</p>}
    </div>
  );
}
