import { clsx } from "clsx";
import { BarChart3, ClipboardList, Trophy, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { PlayerListItem } from "@/components/stats/PlayerListItem";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useSofaTeam } from "@/hooks/useSofascore";
import { formatDataBR } from "@/lib/format";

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

  const { data: bundle, isLoading: carregandoTeam } = useSofaTeam(teamId);
  const team = bundle?.data.team;
  const squad = bundle?.data.squad;
  const matches = bundle?.data.matches;
  const seasonStats = bundle?.data.season_stats ?? [];
  const carregandoElenco = carregandoTeam;
  const carregandoPartidas = carregandoTeam;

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
          <div className="grid gap-6 sm:grid-cols-2">
            <div>
              <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Últimos resultados</h3>
              {passadas.length === 0 && <p className="text-sm text-stone-400">Sem partidas encerradas.</p>}
              <div className="space-y-1">
                {passadas.map((m) => {
                  const casa = m.home_team_name === team.name;
                  const golsTime = casa ? m.home_score : m.away_score;
                  const golsAdv = casa ? m.away_score : m.home_score;
                  const r = golsTime > golsAdv ? "V" : golsTime < golsAdv ? "D" : "E";
                  const advNome = casa ? m.away_team_name : m.home_team_name;
                  const advLogo = casa ? m.away_team_logo : m.home_team_logo;
                  return (
                    <Link key={m.id} to={`/partidas/${m.id}`} className="flex items-center gap-2 border-b border-stone-100 py-2 text-sm hover:bg-stone-50">
                      <span className={clsx("flex h-4 w-4 shrink-0 items-center justify-center text-[10px] font-bold text-white", r === "V" ? "bg-emerald-600" : r === "D" ? "bg-red-500" : "bg-stone-400")}>{r}</span>
                      <TeamLogo name={advNome} logoUrl={advLogo} size={16} />
                      <span className="flex-1 truncate text-stone-600">{advNome}</span>
                      <span className="font-mono font-bold text-stone-800">{m.home_score}-{m.away_score}</span>
                    </Link>
                  );
                })}
              </div>
            </div>

            <div>
              <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Próximas partidas</h3>
              {proximas.length === 0 && <p className="text-sm text-stone-400">Sem partidas agendadas.</p>}
              <div className="space-y-1">
                {proximas.map((m) => {
                  const advNome = m.home_team_name === team.name ? m.away_team_name : m.home_team_name;
                  const advLogo = m.home_team_name === team.name ? m.away_team_logo : m.home_team_logo;
                  return (
                    <Link key={m.id} to={`/partidas/${m.id}`} className="flex items-center gap-2 border-b border-stone-100 py-2 text-sm hover:bg-stone-50">
                      <span className="text-[10px] text-stone-400">{m.home_team_name === team.name ? "casa" : "fora"}</span>
                      <TeamLogo name={advNome} logoUrl={advLogo} size={16} />
                      <span className="flex-1 truncate text-stone-600">{advNome}</span>
                      <span className="text-xs text-stone-400">{formatDataBR(m.date)}</span>
                    </Link>
                  );
                })}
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

      {aba === "estatisticas" &&
        (seasonStats.length === 0 ? (
          <EmptyState title="Sem estatísticas por competição" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="py-2 text-left">Competição</th>
                  <th className="w-10 py-2 text-center">J</th>
                  <th className="w-10 py-2 text-center">V</th>
                  <th className="w-10 py-2 text-center">E</th>
                  <th className="w-10 py-2 text-center">D</th>
                  <th className="w-12 py-2 text-center">GP</th>
                  <th className="w-12 py-2 text-center">GC</th>
                  <th className="w-12 py-2 text-center">SG</th>
                  <th className="w-16 py-2 text-center">Posse</th>
                </tr>
              </thead>
              <tbody>
                {seasonStats.map((s) => (
                  <tr key={s.competition_name} className="border-b border-stone-100 hover:bg-stone-50">
                    <td className="py-2.5 font-semibold text-stone-900">{s.competition_name}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.played}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.wins}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.draws}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.losses}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.goals_for}</td>
                    <td className="py-2.5 text-center text-stone-600">{s.goals_against}</td>
                    <td className={clsx("py-2.5 text-center", s.goal_diff > 0 ? "text-emerald-700" : s.goal_diff < 0 ? "text-red-600" : "text-stone-500")}>
                      {s.goal_diff > 0 ? `+${s.goal_diff}` : s.goal_diff}
                    </td>
                    <td className="py-2.5 text-center text-stone-600">{s.possession.toFixed(0)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {aba === "elenco" &&
        (carregandoElenco ? (
          <LoadingState />
        ) : !squad || squad.length === 0 ? (
          <EmptyState title="Elenco indisponível" />
        ) : (
          <div>{squad.map((p) => <PlayerListItem key={p.id} player={p} />)}</div>
        ))}

      {aba === "partidas" &&
        (carregandoPartidas ? (
          <LoadingState />
        ) : jogos.length === 0 ? (
          <EmptyState title="Nenhuma partida" />
        ) : (
          <div className="space-y-1">
            {jogos.map((m) => (
              <Link
                key={m.id}
                to={`/partidas/${m.id}`}
                className="flex items-center gap-2 border-b border-stone-100 py-2 text-sm hover:bg-stone-50"
              >
                <span className="flex flex-1 items-center justify-end gap-2 truncate text-right text-stone-700">
                  <span className="truncate">{m.home_team_name}</span>
                  <TeamLogo name={m.home_team_name} logoUrl={m.home_team_logo} size={16} />
                </span>
                <span className="w-14 shrink-0 text-center font-mono font-bold text-stone-900">
                  {m.status === "finished" || m.status === "live" ? `${m.home_score}-${m.away_score}` : "×"}
                </span>
                <span className="flex flex-1 items-center gap-2 truncate text-stone-700">
                  <TeamLogo name={m.away_team_name} logoUrl={m.away_team_logo} size={16} />
                  <span className="truncate">{m.away_team_name}</span>
                </span>
                <span className="w-14 shrink-0 text-right text-xs text-stone-400">{formatDataBR(m.date)}</span>
              </Link>
            ))}
          </div>
        ))}
    </div>
  );
}
