import { ChevronLeft, ChevronRight, Search, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useSofaCompetitions } from "@/hooks/useSofascore";
import { importancia } from "@/lib/competitionOrder";
import { nomePais } from "@/lib/countryNames";

function semAcento(texto: string) {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * Lista de campeonatos em dois níveis, como o menu do ge: primeiro os países/regiões (na ordem de importância); ao escolher um,
 * o painel troca para os campeonatos dele, com "voltar". Abre direto no país do campeonato atual. A busca atravessa todos os níveis.
 * Cada campeonato aparece UMA vez (na temporada mais recente; a tela de Estatísticas troca de temporada).
 */
export function CompetitionSidebar({ selectedSlug }: { selectedSlug?: string }) {
  const { data: competicoes } = useSofaCompetitions();
  const [busca, setBusca] = useState("");
  // País aberto escolhido pelo usuário: null = lista de países; undefined = sem escolha (abre o país do campeonato atual).
  const [escolha, setEscolha] = useState<string | null | undefined>(undefined);
  const voltarRef = useRef<HTMLButtonElement>(null);
  const paisesRef = useRef(new Map<string, HTMLButtonElement>());
  // Para onde levar o foco depois de trocar de nível (só quando a troca veio de um clique, nunca na carga da página).
  const focarRef = useRef<string | null>(null);

  // Trocar de campeonato por fora do menu (link na página, voltar do navegador) volta a acompanhar o campeonato atual.
  useEffect(() => setEscolha(undefined), [selectedSlug]);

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
  const filtrados = termo
    ? porPais
        .map(([pais, lista]) => [pais, lista.filter((c) => semAcento(`${c.name} ${pais}`).includes(termo))] as const)
        .filter(([, lista]) => lista.length > 0)
    : [];

  const paisAtivo = porPais.find(([, lista]) => lista.some((c) => c.slugs.includes(selectedSlug ?? "")))?.[0] ?? null;
  const paisAberto = escolha === undefined ? paisAtivo : escolha;
  const aberto = porPais.find(([pais]) => pais === paisAberto);

  useEffect(() => {
    const alvo = focarRef.current;
    if (alvo === null) return;
    focarRef.current = null;
    if (paisAberto) voltarRef.current?.focus();
    else paisesRef.current.get(alvo)?.focus();
  }, [paisAberto]);

  const abrir = (pais: string) => {
    focarRef.current = pais;
    setEscolha(pais);
  };
  const voltar = () => {
    focarRef.current = paisAberto;
    setEscolha(null);
  };

  const campeonatos = (comps: NonNullable<typeof competicoes>) => (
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
  );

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
        {termo ? (
          <>
            {porPais.length > 0 && filtrados.length === 0 && <p className="text-sm text-stone-400">Nenhum campeonato encontrado.</p>}
            {filtrados.map(([pais, comps]) => (
              <section key={pais} className="mb-1 border-b border-stone-100 pb-1">
                <p className="px-1 py-2 text-[11px] font-semibold tracking-wider text-stone-500 uppercase">{pais}</p>
                {campeonatos(comps)}
              </section>
            ))}
          </>
        ) : aberto ? (
          <div key={aberto[0]} className="motion-safe:animate-[entra-direita_.18s_ease-out]">
            <button
              ref={voltarRef}
              type="button"
              onClick={voltar}
              aria-label={`${aberto[0]}: voltar para a lista de países`}
              className="mb-1 flex w-full items-center gap-2 border-b border-stone-100 px-1 py-2 text-left text-[11px] font-semibold tracking-wider text-stone-900 uppercase hover:text-stone-500"
            >
              <ChevronLeft size={14} aria-hidden="true" />
              <span className="flex-1">{aberto[0]}</span>
            </button>
            {campeonatos(aberto[1])}
          </div>
        ) : (
          <div className="motion-safe:animate-[entra-esquerda_.18s_ease-out]">
            {porPais.map(([pais, comps]) => (
              <section key={pais} className="mb-1 border-b border-stone-100 pb-1">
                <button
                  ref={(el) => {
                    if (el) paisesRef.current.set(pais, el);
                    else paisesRef.current.delete(pais);
                  }}
                  type="button"
                  onClick={() => abrir(pais)}
                  className="flex w-full items-center gap-2 px-1 py-2 text-left text-[11px] font-semibold tracking-wider text-stone-500 uppercase hover:text-stone-900"
                >
                  <span className="flex-1">{pais}</span>
                  <span className="rounded-full bg-stone-100 px-1.5 py-0.5 text-[10px] text-stone-500 tabular-nums">{comps.length}</span>
                  <ChevronRight size={14} aria-hidden="true" />
                </button>
              </section>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
