import { ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useCompetitions } from "@/hooks/useCatalog";

const SEM_PAIS = "Outros";

/**
 * Lista de campeonatos agrupada por país, em ordem alfabética — réplica do
 * comportamento da tela "Estatísticas" original. Cada grupo de país é
 * colapsável; o país do PRIMEIRO campeonato da lista já começa aberto (os
 * outros começam fechados, para a sidebar não nascer gigante numa base com
 * muitos países cadastrados).
 */
export function CompetitionSidebar({ selectedId }: { selectedId?: string }) {
  const { data: competitions } = useCompetitions();
  const [abertos, setAbertos] = useState<Set<string>>(new Set());
  const [inicializado, setInicializado] = useState(false);

  const porPais = useMemo(() => {
    const grupos = new Map<string, typeof competitions>();
    for (const comp of competitions ?? []) {
      const pais = comp.country || SEM_PAIS;
      if (!grupos.has(pais)) grupos.set(pais, []);
      grupos.get(pais)!.push(comp);
    }
    for (const lista of grupos.values()) {
      lista!.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    }
    return Array.from(grupos.entries()).sort(([a], [b]) => {
      if (a === SEM_PAIS) return 1;
      if (b === SEM_PAIS) return -1;
      return a.localeCompare(b, "pt-BR");
    });
  }, [competitions]);

  if (porPais.length > 0 && !inicializado) {
    setAbertos(new Set([porPais[0][0]]));
    setInicializado(true);
  }

  function alternar(pais: string) {
    setAbertos((atual) => {
      const novo = new Set(atual);
      if (novo.has(pais)) novo.delete(pais);
      else novo.add(pais);
      return novo;
    });
  }

  return (
    <aside className="w-full flex-shrink-0 sm:sticky sm:top-4 sm:w-56">
      {porPais.map(([pais, comps]) => (
        <div key={pais} className="mb-1">
          <button
            onClick={() => alternar(pais)}
            className="flex w-full items-center justify-between py-2 text-xs font-bold tracking-wider text-stone-500 uppercase hover:text-stone-800"
          >
            <span className="flex items-center gap-1.5">
              <ChevronRight className={`h-3.5 w-3.5 transition-transform ${abertos.has(pais) ? "rotate-90" : ""}`} />
              {pais}
            </span>
            <span className="font-mono text-[10px] text-stone-400">{comps!.length}</span>
          </button>

          {abertos.has(pais) && (
            <ul>
              {comps!.map((comp) => (
                <li key={comp.id}>
                  <Link
                    to={`/estatisticas/${comp.id}`}
                    className={`flex items-center gap-2 border-l-2 py-1.5 pl-3 text-sm font-semibold ${
                      selectedId === comp.id
                        ? "border-l-stone-900 bg-stone-50 text-stone-900"
                        : "border-l-transparent text-stone-600 hover:text-stone-900"
                    }`}
                  >
                    <TeamLogo name={comp.name} logoUrl={comp.logo} size={18} />
                    <span className="truncate">{comp.name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </aside>
  );
}
