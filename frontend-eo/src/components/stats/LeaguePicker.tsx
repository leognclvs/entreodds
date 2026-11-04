import { Check, Search, SlidersHorizontal, X } from "lucide-react";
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
  // Agrupa por país na ordem de importância (`visiveis` já está ordenada), para a lista longa ter cabeçalhos.
  const grupos = Array.from(
    visiveis.reduce((mapa, c) => mapa.set(nomePais(c.country), [...(mapa.get(nomePais(c.country)) ?? []), c]), new Map<string, SofaCompetition[]>()),
  );
  const atual = ordenadas.find((c) => c.slugs.includes(selecionadoSlug));

  return (
    <section aria-label="Escolher campeonato" className="mb-10">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="mb-1 text-[10px] font-semibold tracking-[0.18em] text-stone-500 uppercase">Explore as competições</p>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Escolha seu campeonato</h2>
        </div>
        {atual && (
          <div className="flex max-w-full items-center gap-3 rounded-lg border border-stone-200 bg-stone-50 px-3.5 py-2.5">
            <TeamLogo name={atual.name} logoUrl={atual.logo} size={28} />
            <div className="min-w-0">
              <p className="flex items-center gap-1 text-[10px] text-stone-500"><Check size={11} aria-hidden="true" /> Campeonato selecionado</p>
              <p className="truncate text-sm font-semibold text-stone-900">{atual.name}<span className="ml-2 text-xs font-normal text-stone-500">{[...atual.seasons, ...(atual.membros?.flatMap((m) => m.seasons) ?? [])].find((s) => s.slug === selecionadoSlug)?.season_label}</span></p>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-stone-200 bg-stone-50/50 p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full sm:max-w-md">
          <Search size={17} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-stone-400" />
          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar campeonato ou país"
            aria-label="Buscar campeonato"
            className="w-full rounded-lg border border-stone-200 bg-paper py-3 pr-10 pl-10 text-sm text-stone-900 outline-none transition-shadow placeholder:text-stone-400 focus:border-stone-500 focus:ring-2 focus:ring-stone-200"
          />
          {busca && (
            <button type="button" onClick={() => setBusca("")} aria-label="Limpar busca" className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-stone-400 hover:bg-stone-100 hover:text-stone-900">
              <X size={14} />
            </button>
          )}
        </div>
        <span className="flex items-center gap-2 text-xs text-stone-500"><SlidersHorizontal size={14} aria-hidden="true" /> {ordenadas.length} campeonatos · {paises.length} países e regiões</span>
        </div>

      <div className="no-scrollbar flex gap-2 overflow-x-auto pb-1 md:flex-wrap" role="group" aria-label="Filtrar por país ou região">
        {[["", ordenadas.length] as const, ...paises].map(([nome, total]) => (
          <button
            key={nome || "todos"}
            type="button"
            aria-pressed={pais === nome}
            onClick={() => setPais(nome)}
            className={`inline-flex shrink-0 items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-stone-500 ${
              pais === nome ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 bg-paper text-stone-600 hover:border-stone-400 hover:text-stone-900"
            }`}
          >
            {nome || "Todos"} <span className={`rounded-full px-1.5 py-0.5 text-[10px] tabular-nums ${pais === nome ? "bg-paper/15" : "bg-stone-100 text-stone-500"}`}>{total}</span>
          </button>
        ))}
      </div>

      <div className="mt-4 mb-3 flex min-h-5 items-center justify-between gap-3 border-t border-stone-200 pt-3 text-xs text-stone-500">
        <p role="status" aria-live="polite">{visiveis.length} {visiveis.length === 1 ? "campeonato disponível" : "campeonatos disponíveis"}{pais ? ` · ${pais}` : ""}</p>
        {(busca || pais) && <button type="button" className="inline-flex shrink-0 items-center gap-1 hover:text-stone-900" onClick={() => { setBusca(""); setPais(""); }}><X size={12} aria-hidden="true" /> Limpar filtros</button>}
      </div>
      <div className="max-h-[28rem] overflow-y-auto pr-1" style={{ scrollbarWidth: "thin", scrollbarColor: "var(--color-stone-300) transparent" }}>
        {visiveis.length === 0 ? (
          <div className="py-9 text-center"><Search size={24} aria-hidden="true" className="mx-auto mb-3 text-stone-400" /><p className="font-serif text-lg font-semibold text-stone-700">Nenhum campeonato encontrado</p><p className="mt-1 text-xs text-stone-500">Tente outro nome ou ajuste o filtro de país.</p></div>
        ) : (
          <div className="space-y-5">
            {grupos.map(([nomeGrupo, lista]) => (
              <div key={nomeGrupo}>
                {grupos.length > 1 && (
                  <h3 className="sticky top-0 z-10 mb-2 flex items-center gap-2 bg-stone-50 py-1 text-[11px] font-semibold tracking-wider text-stone-500 uppercase backdrop-blur">
                    {nomeGrupo}
                    <span className="h-px flex-1 bg-stone-200" />
                    <span className="tabular-nums">{lista.length}</span>
                  </h3>
                )}
                <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                  {lista.map((c) => {
                    const temporada = c.seasons[0];
                    const ativo = c.slugs.includes(selecionadoSlug);
                    return (
                      <li key={c.tournament_id}>
                        <button
                          onClick={() => onSelect(temporada.slug)}
                          aria-pressed={ativo}
                          className={`flex w-full items-center gap-2.5 border px-3 py-2 text-left transition-colors ${
                            ativo ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 bg-paper hover:border-stone-500"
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
              </div>
            ))}
          </div>
        )}
      </div>
      </div>
    </section>
  );
}
