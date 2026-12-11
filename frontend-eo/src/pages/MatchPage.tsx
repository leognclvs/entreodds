import { clsx } from "clsx";
import { BarChart3, Clock, History, Sparkles, Target, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { MatchEventsTimeline } from "@/components/match/MatchEventsTimeline";
import { MatchHeadToHeadPanel } from "@/components/match/MatchHeadToHeadPanel";
import { MatchLineups } from "@/components/match/MatchLineups";
import { MatchPredictionsPanel } from "@/components/match/MatchPredictionsPanel";
import { MatchShotsMomentum } from "@/components/match/MatchShotsMomentum";
import { MatchStatsPanel } from "@/components/match/MatchStatsPanel";
import { MatchFullStatistics } from "@/components/match/MatchFullStatistics";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSofaFixtureDetail, useSofaFixtureH2H, useSofaFixturePrediction } from "@/hooks/useSofascore";
import { formatDataBR, formatHoraBR } from "@/lib/format";

type Aba = "estatisticas" | "previsoes" | "escalacoes" | "eventos" | "finalizacoes" | "historico";

const ABAS: { id: Aba; label: string; icon: typeof BarChart3 }[] = [
  { id: "estatisticas", label: "Estatísticas", icon: BarChart3 },
  { id: "previsoes", label: "Previsões", icon: Sparkles },
  { id: "escalacoes", label: "Escalações", icon: Users },
  { id: "eventos", label: "Eventos", icon: Clock },
  { id: "finalizacoes", label: "Finalizações", icon: Target },
  { id: "historico", label: "Histórico", icon: History },
];

const STATUS_LABEL: Record<string, string> = {
  scheduled: "Agendada",
  live: "Ao vivo",
  finished: "Encerrada",
};

/**
 * Página de uma partida — dados vêm do cache do Sofascore (`apps.sofascore`,
 * ver `useSofaFixtureDetail`/`useSofaFixtureH2H`). As "Previsões" rodam o
 * motor próprio (`apps.predictions.engine`, Poisson) alimentado pelo
 * histórico recente dos dois times, coletado do mesmo cache do Sofascore —
 * ver `useSofaFixturePrediction`/`apps.sofascore.services`.
 */
export default function MatchPage() {
  const { matchId } = useParams<{ matchId: string }>();
  const [params] = useSearchParams();
  const pedida = params.get("aba");
  const [escolhida, setAba] = useState<Aba | null>(ABAS.some((a) => a.id === pedida) ? (pedida as Aba) : null);

  const { data: bundle, isLoading: carregandoMatch, isError: erroAtualizacao } = useSofaFixtureDetail(matchId);
  const { data: h2h, isLoading: carregandoH2h } = useSofaFixtureH2H(matchId);
  const revision = bundle ? `${bundle.data.match?.status}:${bundle.data.match?.home_score}:${bundle.data.match?.away_score}:${bundle.fetched_at ?? ""}` : undefined;
  const { data: prediction, isLoading: carregandoPrevisao } = useSofaFixturePrediction(matchId, bundle?.data.match?.status, revision);

  const match = bundle?.data.match;
  const stats = bundle?.data.stats;
  const lineups = bundle?.data.lineups;
  const events = bundle?.data.events;

  if (carregandoMatch) return <LoadingState />;
  if (!match) return <EmptyState title="Partida não encontrada" />;

  const disputada = match.status === "finished" || match.status === "live";
  // Partida que ainda não terminou não tem estatísticas para mostrar: abre na previsão (ou na aba pedida pelo link).
  const aba: Aba = escolhida ?? (match.status === "finished" ? "estatisticas" : "previsoes");

  return (
    <div className="mx-auto max-w-3xl">
      {/* Cabeçalho: competição/rodada/data, placar, informações da partida */}
      <div className="mb-6 border-b border-stone-200 pb-6">
        <div className="mb-4 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold tracking-widest text-stone-500 uppercase">
          <span>{match.competition_name || "Amistoso"}</span>
          <span className="text-stone-300">·</span>
          <span>Rodada {match.matchday}</span>
          <span className="text-stone-300">·</span>
          <span className={match.status === "live" ? "text-red-600" : ""}>{match.walkover ? match.walkover.label : match.postponed && match.status === "scheduled" ? "Adiada" : STATUS_LABEL[match.status]}</span>
          {match.status === "live" && match.live_time && <span className="live-clock-pulse font-mono tabular-nums text-red-600">{match.live_time}</span>}
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4 sm:gap-8">
          <TimeDoJogo id={match.home_team} nome={match.home_team_name} logo={match.home_team_logo} />

          <div className="flex flex-col items-center">
            {disputada ? (
              <span className="font-mono text-3xl font-black text-stone-900 sm:text-4xl">
                {match.walkover?.home_score ?? match.home_score} - {match.walkover?.away_score ?? match.away_score}
              </span>
            ) : (
              <span className="text-center">
                <span className="block font-mono text-xl font-bold text-stone-900">{formatDataBR(match.date)}</span>
                <span className="block font-mono text-sm text-stone-500">{match.kickoff_tbc ? "Horário a confirmar" : `${formatHoraBR(match.date)} (Brasília)`}</span>
              </span>
            )}
            {(match.home_penalties != null || match.away_penalties != null) && (
              <span className="mt-1 font-mono text-xs text-stone-400">
                pên. {match.home_penalties ?? 0} - {match.away_penalties ?? 0}
              </span>
            )}
          </div>

          <TimeDoJogo id={match.away_team} nome={match.away_team_name} logo={match.away_team_logo} />
        </div>

        {match.walkover && <p className="mx-auto mt-4 max-w-2xl text-center text-xs leading-relaxed text-stone-500">{match.walkover.reason}</p>}
        <div className="mt-5 flex flex-wrap justify-center gap-x-6 gap-y-1 text-xs text-stone-400">
          {match.venue_name && <span>{match.venue_name}{match.venue_city && `, ${match.venue_city}`}</span>}
          {match.referee_name && <Link className="hover:underline" to={`/arbitros/${encodeURIComponent(match.referee_name)}`}>Árbitro: {match.referee_name}</Link>}
          {match.home_coach && <span>Téc. {match.home_team_name}: {match.home_coach}</span>}
          {match.away_coach && <span>Téc. {match.away_team_name}: {match.away_coach}</span>}
        </div>
      </div>

      {match.status === "live" && <p role="status" className="mb-4 text-center text-xs text-stone-500">{bundle?.stale || erroAtualizacao ? "Atualização ao vivo interrompida. Exibindo os últimos dados recebidos." : "Atualização automática durante a partida"}{bundle?.fetched_at && ` · Última atualização ${new Date(bundle.fetched_at).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo" })}`}</p>}
      {Object.values(bundle?.resources ?? {}).some(resource => resource.error) && <p className="mb-4 text-center text-xs text-stone-500">Alguns recursos ainda não foram atualizados pela fonte. Os últimos dados disponíveis foram preservados.</p>}

      {/* Abas */}
      <div className="mb-6 flex flex-wrap justify-center gap-1 border-b border-stone-200">
        {ABAS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => setAba(item.id)}
              className={clsx(
                "flex items-center gap-1.5 px-3 py-2 text-xs font-semibold uppercase",
                aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </div>

      {aba === "estatisticas" &&
        (!disputada ? (
          <EmptyState title="Partida ainda não disputada" description="As estatísticas ficam disponíveis depois que a partida é encerrada." />
        ) : !stats ? (
          <EmptyState title="Estatísticas indisponíveis" description="Esta partida ainda não teve estatísticas coletadas." />
        ) : (
          bundle?.data.statistics_periods?.length ? <MatchFullStatistics periods={bundle.data.statistics_periods} home={match.home_team_name} away={match.away_team_name} /> : <MatchStatsPanel stats={stats} />
        ))}

      {aba === "previsoes" &&
        (carregandoPrevisao ? (
          <LoadingState />
        ) : !prediction ? (
          <EmptyState
            title="Previsão indisponível"
            description="Histórico insuficiente dos dois times nesta competição/temporada para gerar uma previsão confiável."
          />
        ) : (
          <MatchPredictionsPanel
            prediction={prediction}
            fixtureId={match.id}
            matchDate={match.date}
            competition={match.competition_name}
            podePalpitar={match.status === "scheduled"}
          />
        ))}

      {aba === "escalacoes" && (
        <MatchLineups
          homeFormation={match.home_formation}
          awayFormation={match.away_formation}
          homeTeamName={match.home_team_name}
          awayTeamName={match.away_team_name}
          players={lineups ?? []}
        />
      )}

      {aba === "eventos" && <MatchEventsTimeline events={events ?? []} />}

      {aba === "finalizacoes" && <MatchShotsMomentum extras={bundle?.data.extras} home={match.home_team_name} away={match.away_team_name} />}

      {aba === "historico" &&
        (carregandoH2h ? (
          <LoadingState />
        ) : !h2h?.data ? (
          <EmptyState title="Histórico indisponível" />
        ) : (
          <MatchHeadToHeadPanel h2h={h2h.data} homeTeamName={match.home_team_name} awayTeamName={match.away_team_name} />
        ))}
    </div>
  );
}

function TimeDoJogo({ id, nome, logo }: { id: string | null; nome: string; logo?: string | null }) {
  const conteudo = (
    <div className="flex flex-col items-center gap-2 text-center">
      <TeamLogo name={nome} logoUrl={logo ?? undefined} size={48} />
      <span className="max-w-28 text-sm font-bold text-stone-900 sm:max-w-40 sm:text-base">{nome}</span>
    </div>
  );
  return id ? <Link className="min-w-0 justify-self-center" to={`/times/${id}`}>{conteudo}</Link> : conteudo;
}
