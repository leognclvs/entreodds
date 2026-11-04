import { ChevronDown, Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useSofaCompetitions } from "@/hooks/useSofascore";
import { importancia } from "@/lib/competitionOrder";
import { nomePais } from "@/lib/countryNames";

function semAcento(texto: string) {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * Lista de campeonatos agrupada por país/região (na ordem de importância), com busca e seções recolhíveis:
 * só a do campeonato aberto começa expandida, para a lista não virar uma parede com dezenas de ligas.
 * Cada campeonato aparece UMA vez (na temporada mais recente; a tela de Estatísticas troca de temporada).
 */
export function CompetitionSidebar({ selectedSlug }: { selectedSlug?: string }) {
  const { data: competicoes } = useSofaCompetitions();
  const [busca, setBusca] = useState("");
  // Escolhas do usuário: true = aberta, false = fechada; sem escolha, abre só a seção do campeonato atual.
  const [escolhas, setEscolhas] = useState<Record<string, boolean>>({});

  const porPais = useMemo(() => {
    const grupos = new Map<string, NonNullable<typeof competicoes>>();
    const ordenadas = [...(competicoes ?? [])].sort(
      (a, b) => importancia(a.tournament_id) - importancia(b.tournament_id) || a.name.localeCompare(b.name, "pt-BR"),
    );
    for (const c of ordenadas) {
      const pais = nomePais(c.country);
      if (!grupos.has(pais)) grupos.set(pais, []);
      grupos.get(pais)!.push(c); // a ordem de inserção já segue a importância
    }
    return Array.from(grupos.entries());
  }, [competicoes]);

  const termo = semAcento(busca.trim());
  const filtrados = porPais
    .map(([pais, lista]) => [pais, termo ? lista.filter((c) => semAcento(`${c.name} ${pais}`).includes(termo)) : lista] as const)
    .filter(([, lista]) => lista.length > 0);

  return (
    <aside className="w-full flex-shrink-0 sm:sticky sm:top-4 sm:w-60">
      <p className="mb-3 text-xs font-bold tracking-widest text-stone-400 uppercase">Campeonatos</p>

      <div className="relative mb-3">
        <Search size={15} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-stone-400" />
        <input
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          placeholder="Buscar campeonato"
          aria-label="Buscar campeonato"
          className="w-full rounded-lg border border-stone-200 bg-paper py-2 pr-8 pl-9 text-sm text-stone-900 outline-none placeholder:text-stone-400 focus:border-stone-500"
        />
        {busca && (
          <button type="button" onClick={() => setBusca("")} aria-label="Limpar busca" className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-1 text-stone-400 hover:text-stone-900">
            <X size={13} />
          </button>
        )}
      </div>

      <div className="no-scrollbar sm:max-h-[calc(100vh-9rem)] sm:overflow-y-auto sm:pr-1">
        {porPais.length === 0 && <p className="text-sm text-stone-400">Nenhum campeonato ainda.</p>}
        {porPais.length > 0 && filtrados.length === 0 && <p className="text-sm text-stone-400">Nenhum campeonato encontrado.</p>}

        {filtrados.map(([pais, comps]) => {
          const temAtivo = comps.some((c) => c.slugs.includes(selectedSlug ?? ""));
          const aberta = termo ? true : (escolhas[pais] ?? temAtivo);
          return (
            <section key={pais} className="mb-1 border-b border-stone-100 pb-1">
              <button
                type="button"
                onClick={() => setEscolhas({ ...escolhas, [pais]: !aberta })}
                aria-expanded={aberta}
                className="flex w-full items-center gap-2 px-1 py-2 text-left text-[11px] font-semibold tracking-wider text-stone-500 uppercase hover:text-stone-900"
              >
                <span className="flex-1">{pais}</span>
                <span className="rounded-full bg-stone-100 px-1.5 py-0.5 text-[10px] text-stone-500 tabular-nums">{comps.length}</span>
                <ChevronDown size={14} aria-hidden="true" className={`transition-transform ${aberta ? "" : "-rotate-90"}`} />
              </button>
              {aberta && (
                <ul className="mb-1 space-y-0.5">
                  {comps.map((c) => {
                    const atual = c.seasons[0];
                    const ativo = c.slugs.includes(selectedSlug ?? "");
                    return (
                      <li key={c.tournament_id}>
                        <Link
                          to={`/estatisticas/${atual.slug}`}
                          aria-current={ativo ? "page" : undefined}
                          className={`flex items-center gap-2.5 rounded-sm border-l-2 py-1.5 pr-2 pl-2.5 transition-colors ${
                            ativo ? "border-l-stone-900 bg-stone-100 text-stone-900" : "border-l-transparent text-stone-600 hover:bg-stone-50 hover:text-stone-900"
                          }`}
                        >
                          <TeamLogo name={c.name} logoUrl={c.logo} size={20} />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-semibold leading-tight">{c.name}</span>
                            {!c.membros && c.seasons.length > 1 && <span className="block text-[11px] text-stone-400">{c.seasons.length} temporadas</span>}
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </aside>
  );
}
