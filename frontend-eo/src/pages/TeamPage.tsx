import { clsx } from "clsx";
import { BarChart3, ClipboardList, Trophy, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { PlayerListItem } from "@/components/stats/PlayerListItem";
import { TeamInsightCard } from "@/components/stats/TeamInsightCard";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useTeam,
  useTeamCareerStandings,
  useTeamInsight,
  useTeamMatches,
  useTeamSquad,
} from "@/hooks/useCatalog";
import { formatShortDate } from "@/lib/format";

type Aba = "visao-geral" | "estatisticas" | "elenco" | "partidas";

const ABAS: { id: Aba; label: string; icon: typeof Trophy }[] = [
  { id: "visao-geral", label: "Visão Geral", icon: Trophy },
  { id: "estatisticas", label: "Estatísticas", icon: BarChart3 },
  { id: "elenco", label: "Elenco", icon: Users },
  { id: "partidas", label: "Partidas", icon: ClipboardList },
];

export default function TeamPage() {
  const { teamId } = useParams<{ teamId: string }>();
  const [aba, setAba] = useState<Aba>("visao-geral");

  const { data: team, isLoading: carregandoTeam } = useTeam(teamId);
  const { data: standings } = useTeamCareerStandings(teamId);
  const { data: insight } = useTeamInsight(teamId);
  const { data: squad, isLoading: carregandoElenco } = useTeamSquad(teamId);
  const { data: matches, isLoading: carregandoPartidas } = useTeamMatches(teamId);

  if (carregandoTeam) return <LoadingState />;
  if (!team) return <EmptyState title="Time não encontrado" />;

  const jogos = matches ?? [];
  const passadas = jogos.filter((m) => m.status === "finished").slice(0, 5);
  const proximas = jogos.filter((m) => m.status === "scheduled").slice(0, 5);

  return (
    <div>
      <div className="mb-6 flex items-center gap-4 border-b border-stone-200 pb-6">
        <TeamLogo name={team.name} logoUrl={team.logo} size={56} />
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900 sm:text-3xl">{team.name}</h2>
          <p className="text-sm text-stone-500">
            {team.country}
            {team.stadium && ` · ${team.stadium}`}
            {team.founded_year && ` · Fundado em ${team.founded_year}`}
          </p>
        </div>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {ABAS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => setAba(item.id)}
              className={clsx(
                "flex items-center gap-1.5 px-4 py-2 text-sm font-semibold uppercase",
                aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
              )}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      {aba === "visao-geral" && (
        <div className="space-y-8">
          {insight && <TeamInsightCard insight={insight} />}

          <div className="grid gap-6 sm:grid-cols-2">
            <div>
              <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Últimos Resultados</h3>
              {passadas.length === 0 && <p className="text-sm text-stone-400">Sem partidas encerradas registradas.</p>}
              <div className="space-y-1">
                {passadas.map((m) => {
                  const casa = m.home_team_name === team.name;
                  const golsTime = casa ? m.home_score : m.away_score;
                  const golsAdv = casa ? m.away_score : m.home_score;
                  const resultado = golsTime > golsAdv ? "V" : golsTime < golsAdv ? "D" : "E";
                  const cor = resultado === "V" ? "text-emerald-700" : resultado === "D" ? "text-red-600" : "text-stone-500";
                  return (
                    <div key={m.id} className="flex items-center justify-between border-b border-stone-100 py-2 text-sm">
                      <span className="text-stone-600">{casa ? m.away_team_name : m.home_team_name}</span>
                      <span className={clsx("font-mono font-bold", cor)}>
                        {resultado} {m.home_score}-{m.away_score}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div>
              <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Próximas Partidas</h3>
              {proximas.length === 0 && <p className="text-sm text-stone-400">Sem partidas agendadas.</p>}
              <div className="space-y-1">
                {proximas.map((m) => (
                  <div key={m.id} className="flex items-center justify-between border-b border-stone-100 py-2 text-sm">
                    <span className="text-stone-600">{m.home_team_name === team.name ? m.away_team_name : m.home_team_name}</span>
                    <span className="text-xs text-stone-400">{formatShortDate(m.date)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {team.history && (
            <div>
              <h3 className="mb-2 font-serif text-lg font-bold text-stone-900">História</h3>
              <p className="text-sm text-stone-600">{team.history}</p>
            </div>
          )}
        </div>
      )}

      {aba === "estatisticas" && (
        <div className="space-y-4">
          {(!standings || standings.length === 0) && <EmptyState title="Sem estatísticas suficientes" />}
          {standings?.map((s) => (
            <div key={s.competition_name} className="border border-stone-200 p-4">
              <p className="mb-3 text-sm font-bold text-stone-900">{s.competition_name}</p>
              <div className="grid grid-cols-4 gap-3 text-center sm:grid-cols-8">
                {[
                  ["J", s.played], ["V", s.wins], ["E", s.draws], ["D", s.losses],
                  ["xG", s.xg.toFixed(2)], ["xGA", s.xga.toFixed(2)],
                  ["Posse", `${s.possession.toFixed(0)}%`], ["SG", s.goal_diff],
                ].map(([label, value]) => (
                  <div key={label as string}>
                    <p className="font-mono text-lg font-bold text-stone-900">{value}</p>
                    <p className="text-[10px] tracking-wider text-stone-400 uppercase">{label}</p>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {aba === "elenco" && (
        carregandoElenco ? <LoadingState /> :
        !squad || squad.length === 0 ? <EmptyState title="Elenco não cadastrado" /> :
        <div>{squad.map((p) => <PlayerListItem key={p.id} player={p} />)}</div>
      )}

      {aba === "partidas" && (
        carregandoPartidas ? <LoadingState /> :
        jogos.length === 0 ? <EmptyState title="Nenhuma partida registrada" /> :
        <div className="space-y-1">
          {jogos.map((m) => (
            <Link
              key={m.id}
              to={`/partidas/${m.id}`}
              className="flex items-center justify-between border-b border-stone-100 py-2 text-sm hover:bg-stone-50"
            >
              <span className="flex-1 text-right text-stone-700">{m.home_team_name}</span>
              <span className="mx-4 font-mono font-bold text-stone-900">
                {m.status === "finished" ? `${m.home_score} - ${m.away_score}` : "vs"}
              </span>
              <span className="flex-1 text-stone-700">{m.away_team_name}</span>
              <span className="ml-4 w-16 text-right text-xs text-stone-400">{formatShortDate(m.date)}</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
