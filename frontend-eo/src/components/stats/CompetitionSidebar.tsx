import { useMemo } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useSmLeagues } from "@/hooks/useSportmonks";

const PAIS_PT: Record<string, string> = {
  Brazil: "Brasil",
  England: "Inglaterra",
  Spain: "Espanha",
  Germany: "Alemanha",
  France: "França",
  Italy: "Itália",
  Portugal: "Portugal",
  Netherlands: "Holanda",
  Europe: "Europa",
  "South America": "América do Sul",
  World: "Internacional",
};

function nomePais(c: string): string {
  return PAIS_PT[c] ?? c ?? "Outros";
}

/**
 * Lista de campeonatos (ligas rastreadas na SportMonks), agrupada por país
 * com um cabeçalho leve e SEM colapsar — com poucas ligas rastreadas,
 * esconder itens atrás de um clique só atrapalha.
 */
export function CompetitionSidebar({ selectedSlug }: { selectedSlug?: string }) {
  const { data: leagues } = useSmLeagues();

  const porPais = useMemo(() => {
    const grupos = new Map<string, NonNullable<typeof leagues>>();
    for (const lg of leagues ?? []) {
      const pais = nomePais(lg.country);
      if (!grupos.has(pais)) grupos.set(pais, []);
      grupos.get(pais)!.push(lg);
    }
    for (const lista of grupos.values()) {
      lista.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    }
    return Array.from(grupos.entries()).sort(([a], [b]) => a.localeCompare(b, "pt-BR"));
  }, [leagues]);

  return (
    <aside className="w-full flex-shrink-0 sm:sticky sm:top-4 sm:w-56">
      <p className="mb-3 text-xs font-bold tracking-widest text-stone-400 uppercase">Campeonatos</p>

      {porPais.length === 0 && <p className="text-sm text-stone-400">Nenhum campeonato ainda.</p>}

      {porPais.map(([pais, ligas]) => (
        <div key={pais} className="mb-4">
          <p className="mb-1 px-1 text-[10px] font-semibold tracking-wider text-stone-400 uppercase">{pais}</p>
          <ul className="space-y-0.5">
            {ligas.map((lg) => {
              const ativo = selectedSlug === lg.slug;
              return (
                <li key={lg.id}>
                  <Link
                    to={`/estatisticas/${lg.slug}`}
                    aria-current={ativo ? "page" : undefined}
                    className={`flex items-center gap-2.5 rounded-sm border-l-2 py-2 pr-2 pl-2.5 transition-colors ${
                      ativo
                        ? "border-l-stone-900 bg-stone-100 text-stone-900"
                        : "border-l-transparent text-stone-600 hover:bg-stone-50 hover:text-stone-900"
                    }`}
                  >
                    <TeamLogo name={lg.name} logoUrl={lg.logo} size={20} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold leading-tight">{lg.name}</span>
                      {lg.season_label && (
                        <span className="block text-[11px] text-stone-400">{lg.season_label}</span>
                      )}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </aside>
  );
}
