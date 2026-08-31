import { X } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect } from "react";

/** Modal genérico do painel administrativo — usado pelas telas de Catálogo (Competições/Times/Jogadores/Temporadas), que preferem um formulário rápido em cima da lista a navegar para uma página nova (diferente de Artigos/Odds, que têm campos demais pra caber num modal confortavelmente). Fecha com Esc ou clique fora. */
export function AdminModal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    function aoTeclar(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", aoTeclar);
    return () => document.removeEventListener("keydown", aoTeclar);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-stone-900/40 px-4 py-10" onClick={onClose}>
      <div
        className="w-full max-w-lg bg-paper shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-stone-200 px-5 py-3">
          <h3 className="font-serif text-lg font-bold text-stone-900">{title}</h3>
          <button onClick={onClose} className="text-stone-400 hover:text-stone-900">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
