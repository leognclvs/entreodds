import { SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { STAT_CATALOG, STAT_CATEGORY_LABEL } from "@/config/statCatalog";

interface CatalogEntry {
  key: string;
  label: string;
  category: string;
}

interface ColumnSelectorProps {
  selected: Set<string>;
  onChange: (next: Set<string>) => void;
  /** Catálogo de estatísticas a listar — por padrão, o de TIME (`statCatalog.ts`). A tabela de jogador passa `PLAYER_STAT_CATALOG` (nomes de campo diferentes). */
  catalog?: CatalogEntry[];
  /** Rótulo de cada categoria (chave usada em `catalog[].category`) — por padrão, as categorias de estatística de time. */
  categoryLabels?: Record<string, string>;
}

/** Botão "Colunas" → painel de checkboxes agrupados por categoria, para escolher quais estatísticas aparecem numa tabela (aba Estatísticas da competição, o comparativo da página de partida, e a tabela por competição/temporada da página do jogador). Fecha ao clicar fora. */
export function ColumnSelector({ selected, onChange, catalog = STAT_CATALOG, categoryLabels = STAT_CATEGORY_LABEL }: ColumnSelectorProps) {
  const [aberto, setAberto] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function aoClicarFora(evento: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(evento.target as Node)) setAberto(false);
    }
    document.addEventListener("mousedown", aoClicarFora);
    return () => document.removeEventListener("mousedown", aoClicarFora);
  }, []);

  function alternar(chave: string) {
    const proximo = new Set(selected);
    if (proximo.has(chave)) proximo.delete(chave);
    else proximo.add(chave);
    onChange(proximo);
  }

  const porCategoria = new Map<string, CatalogEntry[]>();
  for (const stat of catalog) {
    if (!porCategoria.has(stat.category)) porCategoria.set(stat.category, []);
    porCategoria.get(stat.category)!.push(stat);
  }

  return (
    <div className="relative" ref={containerRef}>
      <button
        onClick={() => setAberto((v) => !v)}
        className="flex items-center gap-2 border border-stone-300 px-3 py-1.5 text-xs font-semibold tracking-wide text-stone-700 uppercase transition-colors hover:border-stone-900 hover:text-stone-900"
      >
        <SlidersHorizontal className="h-3.5 w-3.5" />
        Colunas
      </button>

      {aberto && (
        <div className="absolute right-0 z-20 mt-2 max-h-96 w-[22rem] overflow-y-auto border border-stone-300 bg-paper p-4 shadow-lg">
          {[...porCategoria.entries()].map(([categoria, stats]) => (
            <div key={categoria} className="mb-3 last:mb-0">
              <p className="mb-1.5 text-[10px] font-bold tracking-widest text-stone-400 uppercase">{categoryLabels[categoria] ?? categoria}</p>
              <div className="grid grid-cols-2 gap-x-3 gap-y-1.5">
                {stats.map((stat) => (
                  <label key={stat.key} className="flex cursor-pointer items-center gap-1.5 text-xs text-stone-700">
                    <input
                      type="checkbox"
                      checked={selected.has(stat.key)}
                      onChange={() => alternar(stat.key)}
                      className="h-3.5 w-3.5 accent-stone-900"
                    />
                    {stat.label}
                  </label>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
