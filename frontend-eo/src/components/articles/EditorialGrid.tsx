import { clsx } from "clsx";
import type { ReactNode } from "react";

const COLUMN_CLASSES: Record<1 | 2 | 3 | 4, string> = {
  1: "grid-cols-1",
  2: "grid-cols-1 md:grid-cols-2",
  3: "grid-cols-1 md:grid-cols-2 lg:grid-cols-3",
  4: "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
};

/** Grid responsivo padrão para listas de artigos — número de colunas varia conforme a largura da tela, nunca cria scroll horizontal. */
export function EditorialGrid({ columns, children }: { columns: 1 | 2 | 3 | 4; children: ReactNode }) {
  return <div className={clsx("grid gap-6", COLUMN_CLASSES[columns])}>{children}</div>;
}
