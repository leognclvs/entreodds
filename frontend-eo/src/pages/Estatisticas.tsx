import { clsx } from "clsx";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { CompetitionSidebar } from "@/components/stats/CompetitionSidebar";
import { MatchesByRound } from "@/components/stats/MatchesByRound";
import { ScorersTable } from "@/components/stats/ScorersTable";
import { StandingsTable } from "@/components/stats/StandingsTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useSofaFixtures,
  useSofaLeague,
  useSofaSeasonsDoCampeonato,
  useSofaStandings,
  useSofaTopScorers,
} from "@/hooks/useSofascore";

type Aba = "classificacao" | "partidas" | "artilheiros";

const ABAS: { id: Aba; label: string }[] = [
  { id: "classificacao", label: "Classificação" },
  { id: "partidas", label: "Partidas" },
  { id: "artilheiros", label: "Artilheiros" },
];

function Atualizacao({ fetchedAt, stale }: { fetchedAt: string | null; stale: boolean }) {
  if (!fetchedAt) return null;
  const quando = new Date(fetchedAt).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  return (
    <p className={clsx("mb-3 text-xs", stale ? "text-amber-600" : "text-stone-400")}>
      {stale ? "⚠ Dados possivelmente desatualizados (a fonte não respondeu). " : ""}
      Atualizado em {quando}
    </p>
  );
}

/**
 * Tela de Estatísticas: sidebar de campeonatos (`CompetitionSidebar`) +
 * painel com abas Classificação / Partidas. A fonte dos dados é o Sofascore,
 * via backend `apps.sofascore` (cache com TTL, atualiza sozinho). Cada
 * campeonato aqui é uma "liga rastreada" (`TrackedLeague`), cadastrada pelo
 * admin (Admin → Estatísticas).
 */
export default function Estatisticas() {
  const { competitionId: slug } = useParams<{ competitionId: string }>();
  const navigate = useNavigate();
  const [aba, setAba] = useState<Aba>("classificacao");

  const league = useSofaLeague(slug);
  const temporadas = useSofaSeasonsDoCampeonato(slug);
  const { data: standings, isLoading: carregandoStandings } = useSofaStandings(slug);
  const { data: fixtures, isLoading: carregandoFixtures } = useSofaFixtures(slug);
  const { data: scorers, isLoading: carregandoScorers } = useSofaTopScorers(slug);

  useEffect(() => setAba("classificacao"), [slug]);

  return (
    <div className="flex flex-col gap-8 sm:flex-row">
      <CompetitionSidebar selectedSlug={slug} />

      <div className="min-w-0 flex-1">
        {!slug && (
          <EmptyState
            title="Escolha um campeonato"
            description="Selecione um campeonato na lista ao lado para ver a tabela e as partidas."
          />
        )}

        {slug && !league && <LoadingState />}

        {slug && league && (
          <div>
            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h2 className="font-serif text-2xl font-bold text-stone-900">{league.name}</h2>
              {temporadas && temporadas.length > 1 ? (
                <div className="flex flex-wrap gap-2">
                  {temporadas.map((t) => (
                    <button
                      key={t.slug}
                      onClick={() => navigate(`/estatisticas/${t.slug}`)}
                      className={clsx(
                        "border px-3 py-1 text-xs font-semibold uppercase",
                        t.slug === slug
                          ? "border-stone-800 bg-stone-800 text-paper"
                          : "border-stone-200 text-stone-600 hover:border-stone-400",
                      )}
                    >
                      {t.season_label}
                    </button>
                  ))}
                </div>
              ) : (
                <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                  Temporada {league.season_label}
                </span>
              )}
            </div>

            <div className="mb-6 flex gap-1 overflow-x-auto border-b border-stone-200">
              {ABAS.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setAba(item.id)}
                  className={clsx(
                    "px-4 py-2 text-sm font-semibold uppercase",
                    aba === item.id
                      ? "border-b-2 border-stone-900 text-stone-900"
                      : "text-stone-400 hover:text-stone-700",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>

            {aba === "classificacao" &&
              (carregandoStandings ? (
                <LoadingState />
              ) : !standings || standings.data.length === 0 ? (
                <EmptyState title="Classificação indisponível para esta temporada" />
              ) : (
                <>
                  <Atualizacao fetchedAt={standings.fetched_at} stale={standings.stale} />
                  <StandingsTable standings={standings.data} />
                </>
              ))}

            {aba === "partidas" &&
              (carregandoFixtures ? (
                <LoadingState />
              ) : !fixtures || fixtures.data.length === 0 ? (
                <EmptyState title="Sem partidas para esta temporada" />
              ) : (
                <>
                  <Atualizacao fetchedAt={fixtures.fetched_at} stale={fixtures.stale} />
                  <MatchesByRound matches={fixtures.data} />
                </>
              ))}

            {aba === "artilheiros" &&
              (carregandoScorers ? (
                <LoadingState />
              ) : (
                <>
                  {scorers && <Atualizacao fetchedAt={scorers.fetched_at} stale={scorers.stale} />}
                  <ScorersTable scorers={scorers?.data ?? []} />
                </>
              ))}
          </div>
        )}
      </div>
    </div>
  );
}
