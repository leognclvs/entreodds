import { clsx } from "clsx";
import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";

import { CompetitionBracket } from "@/components/stats/CompetitionBracket";
import { CompetitionSidebar } from "@/components/stats/CompetitionSidebar";
import { CompetitionSimulator } from "@/components/stats/CompetitionSimulator";
import { CompetitionTimeline } from "@/components/stats/CompetitionTimeline";
import { GroupStandingsView } from "@/components/stats/GroupStandingsView";
import { MatchesByRound } from "@/components/stats/MatchesByRound";
import { ScorersTable } from "@/components/stats/ScorersTable";
import { StandingsTable } from "@/components/stats/StandingsTable";
import { TeamStatsTable } from "@/components/stats/TeamStatsTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useCompetition,
  useCompetitionMatches,
  useCompetitionSeasons,
  useGroupStandings,
  useStandings,
  useTopScorers,
} from "@/hooks/useCatalog";
import { effectiveFormatConfig } from "@/lib/standings";

type Aba = "classificacao" | "partidas" | "artilheiros" | "estatisticas" | "simulador" | "timeline" | "chaveamento";

const ABAS: { id: Aba; label: string }[] = [
  { id: "classificacao", label: "Classificação" },
  { id: "partidas", label: "Partidas" },
  { id: "artilheiros", label: "Artilheiros" },
  { id: "estatisticas", label: "Estatísticas" },
  { id: "simulador", label: "Simulador" },
  { id: "timeline", label: "Timeline" },
  { id: "chaveamento", label: "Chaveamento" },
];

/**
 * Tela de Estatísticas: sidebar de campeonatos (`CompetitionSidebar`) +
 * painel principal com seletor de temporada e abas — Classificação,
 * Partidas, Artilheiros, Estatísticas (médias por time, calculadas no
 * backend, ver `apps.catalog.standings`), mais 3 abas 100% client-side
 * (réplica de `CompetitionPage.tsx` do original): Simulador (placares
 * hipotéticos → classificação projetada), Timeline (posição por rodada) e
 * Chaveamento (mata-mata configurado em `format_config.knockout_bracket`,
 * só aparece quando a competição tem um configurado).
 */
export default function Estatisticas() {
  const { competitionId } = useParams<{ competitionId: string }>();
  const [aba, setAba] = useState<Aba>("classificacao");
  const [seasonId, setSeasonId] = useState<string | undefined>();

  const { data: competition } = useCompetition(competitionId);
  const { data: seasons } = useCompetitionSeasons(competitionId);
  const season = seasons?.find((s) => s.id === seasonId);

  useEffect(() => {
    if (!seasons || seasons.length === 0) return;
    const atual = seasons.find((s) => s.is_current) ?? seasons[0];
    setSeasonId(atual.id);
  }, [seasons]);

  useEffect(() => setAba("classificacao"), [competitionId]);

  const { data: standings, isLoading: carregandoStandings } = useStandings(competitionId, seasonId);
  const { data: groupStandings, isLoading: carregandoGrupos } = useGroupStandings(competitionId, seasonId);
  const { data: scorers, isLoading: carregandoScorers } = useTopScorers(competitionId, seasonId);
  const { data: matches, isLoading: carregandoMatches } = useCompetitionMatches(competitionId, seasonId);

  const formatConfig = useMemo(() => effectiveFormatConfig(competition, season), [competition, season]);
  const temGrupos = Boolean(groupStandings && groupStandings.groups.length > 0);
  const temChaveamento = Boolean(formatConfig.knockout_bracket && formatConfig.knockout_bracket.length > 0);
  const matchdays = useMemo(() => [...new Set((matches ?? []).map((m) => m.matchday))].sort((a, b) => a - b), [matches]);

  const abasVisiveis = ABAS.filter((item) => item.id !== "chaveamento" || temChaveamento);

  return (
    <div className="flex flex-col gap-8 sm:flex-row">
      <CompetitionSidebar selectedId={competitionId} />

      <div className="min-w-0 flex-1">
        {!competitionId && (
          <EmptyState title="Escolha um campeonato" description="Selecione um campeonato na lista ao lado para ver a tabela, partidas e artilheiros." />
        )}

        {competitionId && !competition && <LoadingState />}

        {competitionId && competition && (
          <div>
            <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <h2 className="font-serif text-2xl font-bold text-stone-900">{competition.name}</h2>
              {seasons && seasons.length > 1 && (
                <div className="flex flex-wrap gap-2">
                  {seasons.map((s) => (
                    <button
                      key={s.id}
                      onClick={() => setSeasonId(s.id)}
                      className={clsx(
                        "border px-3 py-1 text-xs font-semibold uppercase",
                        seasonId === s.id
                          ? "border-stone-800 bg-stone-800 text-paper"
                          : "border-stone-200 text-stone-600 hover:border-stone-400",
                      )}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="mb-6 flex gap-1 overflow-x-auto border-b border-stone-200">
              {abasVisiveis.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setAba(item.id)}
                  className={clsx(
                    "px-4 py-2 text-sm font-semibold uppercase",
                    aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>

            {!seasonId && <EmptyState title="Sem temporadas cadastradas" description="Cadastre uma temporada para este campeonato pelo painel administrativo." />}

            {seasonId && aba === "classificacao" && (
              carregandoStandings || carregandoGrupos ? <LoadingState /> :
              temGrupos && groupStandings ? (
                <GroupStandingsView data={groupStandings} qualifiersPerGroup={formatConfig.qualifiers_per_group ?? 2} />
              ) : !standings || standings.length === 0 ? (
                <EmptyState title="Sem partidas encerradas nesta temporada" />
              ) : (
                <StandingsTable standings={standings} />
              )
            )}

            {seasonId && aba === "partidas" && (
              carregandoMatches ? <LoadingState /> : <MatchesByRound matches={matches ?? []} />
            )}

            {seasonId && aba === "artilheiros" && (
              carregandoScorers ? <LoadingState /> : <ScorersTable scorers={scorers ?? []} />
            )}

            {seasonId && aba === "estatisticas" && (
              carregandoStandings ? <LoadingState /> :
              !standings || standings.length === 0 ? <EmptyState title="Sem dados suficientes" /> :
              <TeamStatsTable standings={standings} />
            )}

            {seasonId && aba === "simulador" && (
              carregandoMatches ? <LoadingState /> :
              !matches || matches.length === 0 ? <EmptyState title="Nenhuma partida cadastrada ainda" /> :
              <CompetitionSimulator matches={matches} matchdays={matchdays} />
            )}

            {seasonId && aba === "timeline" && (
              carregandoMatches ? <LoadingState /> :
              <CompetitionTimeline key={seasonId} matches={matches ?? []} matchdays={matchdays} />
            )}

            {seasonId && aba === "chaveamento" && (
              carregandoGrupos ? <LoadingState /> :
              !formatConfig.knockout_bracket || formatConfig.knockout_bracket.length === 0 ? (
                <EmptyState title="Chaveamento não configurado para esta competição" />
              ) : (
                <CompetitionBracket
                  bracket={formatConfig.knockout_bracket}
                  groupData={groupStandings?.groups ?? []}
                  bestThirds={groupStandings?.best_thirds ?? []}
                />
              )
            )}
          </div>
        )}
      </div>
    </div>
  );
}
