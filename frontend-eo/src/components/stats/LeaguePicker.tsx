import { Search, X } from "lucide-react";
import { useMemo, useState } from "react";

import { TeamLogo } from "@/components/ui/TeamLogo";
import type { SofaCompetition } from "@/hooks/useSofascore";
import { importancia } from "@/lib/competitionOrder";
import { nomePais } from "@/lib/countryNames";

function semAcento(texto: string) {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * Seletor de campeonato para telas com muitas competições: busca por nome ou país, abas por país
 * (ordenadas por importância) e cartões com escudo. Cada campeonato aparece uma vez, na temporada mais recente.
 */
export function LeaguePicker({
  competicoes,
  selecionadoSlug,
  onSelect,
}: {
  competicoes: SofaCompetition[];
  selecionadoSlug: string;
  onSelect: (slug: string) => void;
}) {
  const [busca, setBusca] = useState("");
  const [pais, setPais] = useState("");

  const ordenadas = useMemo(
    () => [...competicoes].sort((a, b) => importancia(a.tournament_id) - importancia(b.tournament_id) || a.name.localeCompare(b.name, "pt-BR")),
    [competicoes],
  );

  const paises = useMemo(() => {
    const mapa = new Map<string, number>();
    for (const c of ordenadas) {
      const nome = nomePais(c.country);
      mapa.set(nome, (mapa.get(nome) ?? 0) + 1);
    }
    return Array.from(mapa.entries()); // já na ordem de importância, porque `ordenadas` está ordenada
  }, [ordenadas]);

  const termo = semAcento(busca.trim());
  const visiveis = ordenadas.filter(
    (c) => (!pais || nomePais(c.country) === pais) && (!termo || semAcento(`${c.name} ${nomePais(c.country)}`).includes(termo)),
  );
  const atual = ordenadas.find((c) => c.seasons.some((s) => s.slug === selecionadoSlug));

  return (
    <section aria-label="Escolher campeonato" className="mb-8 border border-stone-300">
      <div className="flex flex-wrap items-center gap-3 border-b border-stone-200 p-3">
        <div className="relative min-w-52 flex-1">
          <Search size={15} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-stone-400" />
          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar campeonato ou país"
            aria-label="Buscar campeonato"
            className="w-full border border-stone-300 bg-transparent py-2 pr-8 pl-9 text-sm outline-none focus:border-stone-900"
          />
          {busca && (
            <button onClick={() => setBusca("")} aria-label="Limpar busca" className="absolute top-1/2 right-2 -translate-y-1/2 text-stone-400 hover:text-stone-900">
              <X size={14} />
            </button>
          )}
        </div>
        {atual && (
          <p className="flex items-center gap-2 text-xs text-stone-500">
            <TeamLogo name={atual.name} logoUrl={atual.logo} size={18} />
            <span>
              Exibindo <strong className="text-stone-900">{atual.name}</strong> · {atual.seasons.find((s) => s.slug === selecionadoSlug)?.season_label}
            </span>
          </p>
        )}
      </div>

      <div className="flex gap-1 overflow-x-auto border-b border-stone-200 px-3 py-2" role="tablist" aria-label="Países">
        {[["", ordenadas.length] as const, ...paises].map(([nome, total]) => (
          <button
            key={nome || "todos"}
            role="tab"
            aria-selected={pais === nome}
            onClick={() => setPais(nome)}
            className={`shrink-0 px-3 py-1.5 text-xs font-semibold tracking-wider whitespace-nowrap uppercase transition-colors ${
              pais === nome ? "bg-stone-900 text-paper" : "text-stone-500 hover:bg-stone-100 hover:text-stone-900"
            }`}
          >
            {nome || "Todos"} <span className="font-normal opacity-60">{total}</span>
          </button>
        ))}
      </div>

      <div className="max-h-64 overflow-y-auto p-3">
        {visiveis.length === 0 ? (
          <p className="py-6 text-center text-sm text-stone-400">Nenhum campeonato encontrado para “{busca}”.</p>
        ) : (
          <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {visiveis.map((c) => {
              const temporada = c.seasons[0];
              const ativo = c.seasons.some((s) => s.slug === selecionadoSlug);
              return (
                <li key={c.tournament_id}>
                  <button
                    onClick={() => onSelect(temporada.slug)}
                    aria-pressed={ativo}
                    className={`flex w-full items-center gap-2.5 border px-3 py-2 text-left transition-colors ${
                      ativo ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 hover:border-stone-500"
                    }`}
                  >
                    <TeamLogo name={c.name} logoUrl={c.logo} size={24} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{c.name}</span>
                      <span className={`block truncate text-[11px] ${ativo ? "opacity-70" : "text-stone-400"}`}>
                        {nomePais(c.country)} · {temporada.season_label}
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}
