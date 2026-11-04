import { CalendarDays, Info } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { LeaguePicker } from "@/components/stats/LeaguePicker";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSofaCompetitions, useSofaFixturePrediction, useSofaFixtures } from "@/hooks/useSofascore";
import { importancia } from "@/lib/competitionOrder";
import type { MatchListItem } from "@/types/catalog";

/** Quantas partidas futuras entram na lista — cada uma dispara um cálculo do motor de previsão, então o número é limitado. */
const MAX_PARTIDAS = 12;

const COR = ["bg-stone-900", "bg-stone-400", "bg-stone-600"];
const CHAVE = "entreodds:prob-liga";

function lerLiga(): string {
  try {
    return localStorage.getItem(CHAVE) ?? "";
  } catch {
    return "";
  }
}

function formatarHora(iso: string): string {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

function formatarDia(iso: string): string {
  return new Date(iso).toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
}

function Celula({ rotulo, p, destaque }: { rotulo: string; p: number; destaque: boolean }) {
  return (
    <div className="text-center">
      <p className={`font-mono text-lg font-black ${destaque ? "text-stone-900" : "text-stone-400"}`}>{(p * 100).toFixed(0)}%</p>
      <p className="text-[10px] tracking-wider text-stone-400 uppercase">{rotulo}</p>
    </div>
  );
}

function Esqueleto() {
  return (
    <div className="animate-pulse space-y-2" aria-label="Calculando probabilidades">
      <div className="h-6 bg-stone-100" />
      <div className="h-1.5 bg-stone-100" />
    </div>
  );
}

function PartidaCard({ partida }: { partida: MatchListItem }) {
  const { data, isLoading, isError } = useSofaFixturePrediction(partida.id, partida.status);
  const resultado = data?.markets.find((m) => m.id === "1x2");
  const probs = [0, 1, 2].map((i) => resultado?.outcomes[i]?.probability ?? 0);
  const maior = Math.max(...probs);

  return (
    <Link to={`/partidas/${partida.id}?aba=previsoes`} className="block border border-stone-300 p-4 transition-colors hover:border-stone-900">
      <p className="mb-1 text-[10px] tracking-wider text-stone-400 uppercase">
        {formatarHora(partida.date)}
        {partida.round_label ? ` · ${partida.round_label}` : ""}
      </p>
      <p className="mb-3 text-sm font-bold text-stone-900">
        {partida.home_team_name} <span className="font-normal text-stone-400">x</span> {partida.away_team_name}
      </p>
      {isLoading && <Esqueleto />}
      {isError && <p className="text-xs text-stone-400">Histórico insuficiente para estimar esta partida.</p>}
      {resultado && (
        <>
          <div className="grid grid-cols-3 gap-3">
            <Celula rotulo="Casa" p={probs[0]} destaque={probs[0] === maior} />
            <Celula rotulo="Empate" p={probs[1]} destaque={probs[1] === maior} />
            <Celula rotulo="Fora" p={probs[2]} destaque={probs[2] === maior} />
          </div>
          <div
            className="mt-3 flex h-1.5 w-full overflow-hidden bg-stone-100"
            role="img"
            aria-label={`Casa ${(probs[0] * 100).toFixed(0)}%, empate ${(probs[1] * 100).toFixed(0)}%, fora ${(probs[2] * 100).toFixed(0)}%`}
          >
            {probs.map((p, i) => (
              <div key={i} className={COR[i]} style={{ width: `${p * 100}%` }} />
            ))}
          </div>
        </>
      )}
    </Link>
  );
}

/** Página Probabilidades — próximas partidas de cada campeonato rastreado, com a chance de vitória do mandante, empate e vitória do visitante estimada pelo motor estatístico próprio. Clicar abre a partida com todos os mercados. */
export default function Probabilidades() {
  const { data: competicoes, isLoading } = useSofaCompetitions();
  const [slug, setSlug] = useState<string>(lerLiga);

  // Garante um campeonato válido: o lembrado da última visita ou o primeiro da lista (por importância).
  const slugs = useMemo(() => new Set((competicoes ?? []).flatMap((c) => c.slugs)), [competicoes]);
  const primeiro = useMemo(
    () => [...(competicoes ?? [])].sort((a, b) => importancia(a.tournament_id) - importancia(b.tournament_id))[0]?.seasons[0]?.slug ?? "",
    [competicoes],
  );
  const efetivo = slugs.has(slug) ? slug : primeiro;

  function escolher(novo: string) {
    setSlug(novo);
    try {
      localStorage.setItem(CHAVE, novo);
    } catch {
      /* preferência opcional */
    }
  }

  const { data: fixtures, isLoading: carregando } = useSofaFixtures(efetivo || undefined);

  const proximas = useMemo(
    () =>
      (fixtures?.data ?? [])
        .filter((m) => m.status === "scheduled")
        .sort((a, b) => a.date.localeCompare(b.date))
        .slice(0, MAX_PARTIDAS),
    [fixtures],
  );

  const porDia = useMemo(() => {
    const dias = new Map<string, MatchListItem[]>();
    for (const p of proximas) {
      const chave = new Date(p.date).toLocaleDateString("sv-SE"); // AAAA-MM-DD no fuso local
      dias.set(chave, [...(dias.get(chave) ?? []), p]);
    }
    return Array.from(dias.values());
  }, [proximas]);

  if (isLoading) return <LoadingState />;

  return (
    <div>
      <header className="mb-8 flex flex-wrap items-end justify-between gap-5 border-b border-stone-200 pb-6">
        <div className="max-w-xl">
          <p className="mb-2 text-[10px] font-semibold tracking-[0.2em] text-stone-500 uppercase">Análise pré-jogo</p>
          <h1 className="font-serif text-3xl font-bold tracking-tight text-stone-900 sm:text-4xl">Antes da bola rolar</h1>
          <p className="mt-2 text-sm leading-relaxed text-stone-500">Explore as chances de vitória, empate e derrota nos próximos confrontos.</p>
        </div>
        <details className="group w-full rounded-lg bg-stone-50 px-4 py-3 text-xs text-stone-500 sm:w-80">
          <summary className="flex cursor-pointer list-none items-center gap-2 font-medium text-stone-600"><Info size={15} aria-hidden="true" /> Sobre estas probabilidades<span aria-hidden="true" className="ml-auto text-base group-open:hidden">+</span><span aria-hidden="true" className="ml-auto hidden text-base group-open:inline">−</span></summary>
          <p className="mt-3 leading-relaxed">
            As probabilidades são estimadas por um modelo estatístico (distribuição de Poisson) a partir do desempenho recente dos
            times. São uma leitura do jogo, não uma garantia de resultado. O EntreOdds não é uma casa de apostas e não incentiva
            apostas de qualquer tipo.
          </p>
        </details>
      </header>

      {competicoes && competicoes.length > 0 && <LeaguePicker competicoes={competicoes} selecionadoSlug={efetivo} onSelect={escolher} />}

      {carregando ? (
        <LoadingState />
      ) : proximas.length === 0 ? (
        <EmptyState
          icon={CalendarDays}
          title="Nenhuma partida futura"
          description={competicoes?.length ? "Este campeonato não tem partidas agendadas no momento." : "Cadastre um campeonato em Estatísticas para ver as probabilidades."}
        />
      ) : (
        <div className="space-y-8">
          {porDia.map((jogos) => (
            <section key={jogos[0].id}>
              <h2 className="mb-4 flex items-center gap-2 text-xs font-semibold tracking-wider text-stone-500 uppercase"><CalendarDays size={15} aria-hidden="true" />{formatarDia(jogos[0].date)}<span className="ml-2 h-px flex-1 bg-stone-200" /></h2>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {jogos.map((p) => (
                  <PartidaCard key={p.id} partida={p} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
