import { clsx } from "clsx";
import { BarChart3, Clock, History, Sparkles, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { MatchEventsTimeline } from "@/components/match/MatchEventsTimeline";
import { MatchHeadToHeadPanel } from "@/components/match/MatchHeadToHeadPanel";
import { MatchLineups } from "@/components/match/MatchLineups";
import { MatchPredictionsPanel } from "@/components/match/MatchPredictionsPanel";
import { MatchStatsPanel } from "@/components/match/MatchStatsPanel";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { EmptyState } from "@/components/ui/EmptyState";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useMatch,
  useMatchEvents,
  useMatchHeadToHead,
  useMatchLineups,
  useMatchStats,
} from "@/hooks/useCatalog";
import { useMatchPrediction } from "@/hooks/usePredictions";

type Aba = "estatisticas" | "previsoes" | "escalacoes" | "eventos" | "historico";

const ABAS: { id: Aba; label: string; icon: typeof BarChart3 }[] = [
  { id: "estatisticas", label: "Estatísticas", icon: BarChart3 },
  { id: "previsoes", label: "Previsões", icon: Sparkles },
  { id: "escalacoes", label: "Escalações", icon: Users },
  { id: "eventos", label: "Eventos", icon: Clock },
  { id: "historico", label: "Histórico", icon: History },
];

const STATUS_LABEL: Record<string, string> = {
  scheduled: "Agendada",
  live: "Ao vivo",
  finished: "Encerrada",
};

export default function MatchPage() {
  const { matchId } = useParams<{ matchId: string }>();
  const [aba, setAba] = useState<Aba>("estatisticas");

  const { data: match, isLoading: carregandoMatch } = useMatch(matchId);
  const { data: stats, isLoading: carregandoStats } = useMatchStats(matchId);
  const { data: lineups, isLoading: carregandoLineups } = useMatchLineups(matchId);
  const { data: events, isLoading: carregandoEventos } = useMatchEvents(matchId);
  const { data: h2h, isLoading: carregandoH2h } = useMatchHeadToHead(matchId);
  const { data: prediction, isLoading: carregandoPrevisao } = useMatchPrediction(matchId);

  if (carregandoMatch) return <LoadingState />;
  if (!match) return <EmptyState title="Partida não encontrada" />;

  const disputada = match.status === "finished" || match.status === "live";

  return (
    <div className="mx-auto max-w-3xl">
      {/* Cabeçalho: competição/rodada/data, placar, informações da partida */}
      <div className="mb-6 border-b border-stone-200 pb-6">
        <div className="mb-4 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold tracking-widest text-stone-500 uppercase">
          <span>{match.competition_name || "Amistoso"}</span>
          <span className="text-stone-300">·</span>
          <span>Rodada {match.matchday}</span>
          <span className="text-stone-300">·</span>
          <span className={match.status === "live" ? "text-red-600" : ""}>{STATUS_LABEL[match.status]}</span>
        </div>

        <div className="flex items-center justify-center gap-6 sm:gap-12">
          <TimeDoJogo id={match.home_team} nome={match.home_team_name} />

          <div className="flex flex-col items-center">
            {disputada ? (
              <span className="font-mono text-3xl font-black text-stone-900 sm:text-4xl">
                {match.home_score} - {match.away_score}
              </span>
            ) : (
              <span className="text-center">
                <span className="block font-mono text-xl font-bold text-stone-900">
                  {new Date(match.date).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}
                </span>
                <span className="block font-mono text-sm text-stone-500">
                  {new Date(match.date).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
                </span>
              </span>
            )}
            {(match.home_penalties != null || match.away_penalties != null) && (
              <span className="mt-1 font-mono text-xs text-stone-400">
                pên. {match.home_penalties ?? 0} - {match.away_penalties ?? 0}
              </span>
            )}
          </div>

          <TimeDoJogo id={match.away_team} nome={match.away_team_name} />
        </div>

        <div className="mt-5 flex flex-wrap justify-center gap-x-6 gap-y-1 text-xs text-stone-400">
          {match.venue_name && <span>{match.venue_name}{match.venue_city && `, ${match.venue_city}`}</span>}
          {match.referee_name && <span>Árbitro: {match.referee_name}</span>}
          {match.home_coach && <span>Téc. {match.home_team_name}: {match.home_coach}</span>}
          {match.away_coach && <span>Téc. {match.away_team_name}: {match.away_coach}</span>}
        </div>

        {(match.odds_home || match.odds_draw || match.odds_away) && (
          <div className="mt-4 flex justify-center gap-3">
            {[
              ["1", match.odds_home],
              ["X", match.odds_draw],
              ["2", match.odds_away],
            ].map(([label, odd]) => (
              <div key={label} className="border border-stone-200 px-3 py-1.5 text-center">
                <p className="text-[10px] tracking-wider text-stone-400 uppercase">{label}</p>
                <p className="font-mono text-sm font-bold text-stone-900">{odd ?? "–"}</p>
              </div>
            ))}
          </div>
        )}
      </div>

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
        ) : carregandoStats ? (
          <LoadingState />
        ) : !stats ? (
          <EmptyState title="Estatísticas indisponíveis" description="Esta partida ainda não teve estatísticas coletadas." />
        ) : (
          <MatchStatsPanel stats={stats} />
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

      {aba === "escalacoes" &&
        (carregandoLineups ? (
          <LoadingState />
        ) : (
          <MatchLineups
            homeFormation={match.home_formation}
            awayFormation={match.away_formation}
            homeTeamName={match.home_team_name}
            awayTeamName={match.away_team_name}
            players={lineups ?? []}
          />
        ))}

      {aba === "eventos" && (carregandoEventos ? <LoadingState /> : <MatchEventsTimeline events={events ?? []} />)}

      {aba === "historico" &&
        (carregandoH2h ? (
          <LoadingState />
        ) : !h2h ? (
          <EmptyState title="Histórico indisponível" />
        ) : (
          <MatchHeadToHeadPanel h2h={h2h} homeTeamName={match.home_team_name} awayTeamName={match.away_team_name} />
        ))}
    </div>
  );
}

function TimeDoJogo({ id, nome }: { id: string | null; nome: string }) {
  const logos = useTeamLogoMap();
  const conteudo = (
    <div className="flex flex-col items-center gap-2 text-center">
      <TeamLogo name={nome} logoUrl={logos.get(nome)} size={48} />
      <span className="max-w-28 text-sm font-bold text-stone-900 sm:max-w-40 sm:text-base">{nome}</span>
    </div>
  );
  return id ? <Link to={`/times/${id}`}>{conteudo}</Link> : conteudo;
}
