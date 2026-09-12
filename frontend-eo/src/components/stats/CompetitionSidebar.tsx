import { useMemo } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useSofaCompetitions } from "@/hooks/useSofascore";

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
 * Lista de campeonatos, agrupada por país com um cabeçalho leve e SEM
 * colapsar. Cada campeonato aparece UMA vez (mesmo tendo várias temporadas
 * rastreadas — ver `useSofaCompetitions`) e leva pra temporada mais recente;
 * a própria tela de Estatísticas deixa trocar de temporada.
 */
export function CompetitionSidebar({ selectedSlug }: { selectedSlug?: string }) {
  const { data: competicoes } = useSofaCompetitions();

  const porPais = useMemo(() => {
    const grupos = new Map<string, NonNullable<typeof competicoes>>();
    for (const c of competicoes ?? []) {
      const pais = nomePais(c.country);
      if (!grupos.has(pais)) grupos.set(pais, []);
      grupos.get(pais)!.push(c);
    }
    for (const lista of grupos.values()) {
      lista.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    }
    return Array.from(grupos.entries()).sort(([a], [b]) => a.localeCompare(b, "pt-BR"));
  }, [competicoes]);

  return (
    <aside className="w-full flex-shrink-0 sm:sticky sm:top-4 sm:w-56">
      <p className="mb-3 text-xs font-bold tracking-widest text-stone-400 uppercase">Campeonatos</p>

      {porPais.length === 0 && <p className="text-sm text-stone-400">Nenhum campeonato ainda.</p>}

      {porPais.map(([pais, comps]) => (
        <div key={pais} className="mb-4">
          <p className="mb-1 px-1 text-[10px] font-semibold tracking-wider text-stone-400 uppercase">{pais}</p>
          <ul className="space-y-0.5">
            {comps.map((c) => {
              const atual = c.seasons[0];
              const ativo = c.seasons.some((s) => s.slug === selectedSlug);
              return (
                <li key={c.tournament_id}>
                  <Link
                    to={`/estatisticas/${atual.slug}`}
                    aria-current={ativo ? "page" : undefined}
                    className={`flex items-center gap-2.5 rounded-sm border-l-2 py-2 pr-2 pl-2.5 transition-colors ${
                      ativo
                        ? "border-l-stone-900 bg-stone-100 text-stone-900"
                        : "border-l-transparent text-stone-600 hover:bg-stone-50 hover:text-stone-900"
                    }`}
                  >
                    <TeamLogo name={c.name} logoUrl={c.logo} size={20} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold leading-tight">{c.name}</span>
                      {c.seasons.length > 1 && (
                        <span className="block text-[11px] text-stone-400">{c.seasons.length} temporadas</span>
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
