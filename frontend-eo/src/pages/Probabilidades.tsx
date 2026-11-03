import { CalendarDays, Info } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSofaFixturePrediction, useSofaFixtures, useSofaLeagues } from "@/hooks/useSofascore";
import type { MatchListItem } from "@/types/catalog";

/** Quantas partidas futuras entram na lista — cada uma dispara um cálculo do motor de previsão, então o número é limitado. */
const MAX_PARTIDAS = 12;

function formatarData(iso: string): string {
  return new Date(iso).toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function Celula({ rotulo, p, destaque }: { rotulo: string; p: number; destaque: boolean }) {
  return (
    <div className="text-center">
      <p className={`font-mono text-lg font-black ${destaque ? "text-stone-900" : "text-stone-500"}`}>{(p * 100).toFixed(0)}%</p>
      <p className="text-[10px] tracking-wider text-stone-400 uppercase">{rotulo}</p>
      <div className="mt-1 h-1 w-full bg-stone-100">
        <div className={`h-full ${destaque ? "bg-stone-900" : "bg-stone-300"}`} style={{ width: `${p * 100}%` }} />
      </div>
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
      <p className="mb-1 text-[10px] tracking-wider text-stone-400 uppercase">{formatarData(partida.date)}</p>
      <p className="mb-3 text-sm font-bold text-stone-900">
        {partida.home_team_name} <span className="font-normal text-stone-400">x</span> {partida.away_team_name}
      </p>
      {isLoading && <p className="text-xs text-stone-400">Calculando probabilidades…</p>}
      {isError && <p className="text-xs text-stone-400">Histórico insuficiente para estimar esta partida.</p>}
      {resultado && (
        <div className="grid grid-cols-3 gap-3">
          <Celula rotulo="Casa" p={probs[0]} destaque={probs[0] === maior} />
          <Celula rotulo="Empate" p={probs[1]} destaque={probs[1] === maior} />
          <Celula rotulo="Fora" p={probs[2]} destaque={probs[2] === maior} />
        </div>
      )}
    </Link>
  );
}

/** Página Probabilidades — próximas partidas de cada campeonato rastreado, com a chance de vitória do mandante, empate e vitória do visitante estimada pelo motor estatístico próprio. Clicar abre a partida com todos os mercados. */
export default function Probabilidades() {
  const { data: ligas, isLoading } = useSofaLeagues();
  const [slug, setSlug] = useState<string>("");

  useEffect(() => {
    if (!slug && ligas && ligas.length > 0) setSlug(ligas[0].slug);
  }, [ligas, slug]);

  const { data: fixtures, isLoading: carregando } = useSofaFixtures(slug || undefined);

  const proximas = useMemo(
    () =>
      (fixtures?.data ?? [])
        .filter((m) => m.status === "scheduled")
        .sort((a, b) => a.date.localeCompare(b.date))
        .slice(0, MAX_PARTIDAS),
    [fixtures],
  );

  if (isLoading) return <LoadingState />;

  return (
    <div>
      <div className="mb-8 flex items-start gap-3 border border-stone-300 bg-stone-50 p-4">
        <Info size={18} className="mt-0.5 shrink-0 text-stone-500" />
        <div className="space-y-1.5">
          <p className="text-sm leading-relaxed font-semibold text-stone-700">Probabilidades estatísticas — conteúdo informativo</p>
          <p className="text-xs leading-relaxed text-stone-500">
            As probabilidades são estimadas por um modelo estatístico (distribuição de Poisson) a partir do desempenho recente dos
            times. São uma leitura do jogo, não uma garantia de resultado. O EntreOdds não é uma casa de apostas e não incentiva
            apostas de qualquer tipo.
          </p>
        </div>
      </div>

      {ligas && ligas.length > 0 && (
        <div className="mb-8 flex flex-wrap gap-2">
          {ligas.map((l) => (
            <button
              key={l.id}
              onClick={() => setSlug(l.slug)}
              className={`border px-3 py-1.5 text-xs font-semibold tracking-wider uppercase transition-colors ${
                slug === l.slug ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-300 text-stone-600 hover:border-stone-500"
              }`}
            >
              {l.name} {l.season_label}
            </button>
          ))}
        </div>
      )}

      {carregando ? (
        <LoadingState />
      ) : proximas.length === 0 ? (
        <EmptyState
          icon={CalendarDays}
          title="Nenhuma partida futura"
          description={ligas?.length ? "Este campeonato não tem partidas agendadas no momento." : "Cadastre um campeonato em Estatísticas para ver as probabilidades."}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {proximas.map((p) => (
            <PartidaCard key={p.id} partida={p} />
          ))}
        </div>
      )}
    </div>
  );
}
