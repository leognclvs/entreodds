import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import type { TeamStanding } from "@/types/catalog";
import type { SeasonProbabilities } from "@/hooks/useSofascore";

/**
 * Tabela de classificação. Cada linha tem uma borda esquerda colorida
 * quando o time cai numa zona de classificação/rebaixamento
 * (`zone_color`/`zone_description`, calculados no backend a partir de
 * `CompetitionRule` — ver `apps.catalog.standings.assign_zones`) — mesmo
 * efeito visual de "colchete" do site original, só que sem precisar
 * segmentar visualmente blocos consecutivos: a borda colorida em cada linha
 * já comunica a mesma informação de forma mais simples de implementar e
 * igualmente legível.
 */
/**
 * `qualifyingCount`: usado só na Classificação por Grupo (aba
 * "Classificação" de competições `misto`/`copa` com fase de grupos), onde
 * não existe `CompetitionRule`/`zone_color` calculado (a coloração de
 * `assign_zones` roda só sobre a tabela GERAL de uma competição, não por
 * grupo) — destaca as primeiras N posições como fallback visual de "quem
 * classifica", réplica de `groupPositionColor` do original.
 */
export function StandingsTable({ standings, qualifyingCount, probabilities }: { standings: TeamStanding[]; qualifyingCount?: number; probabilities?: SeasonProbabilities }) {
  const logos = useTeamLogoMap();
  const zonas = Array.from(
    new Map(standings.filter((s) => s.zone_description).map((s) => [s.zone_description, s.zone_color])).entries(),
  );

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[600px] text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
              <th className="w-8 py-2 text-left">#</th>
              <th className="min-w-44 py-2 text-left">Time</th>
              {probabilities && <><th className="min-w-24 px-3 py-2 text-center" title="Jogos restantes e máximo de pontos que o time ainda pode conquistar">A disputar</th><th className="px-3 py-2 text-center" title="Pontos atuais mais três pontos por jogo restante">Máx. pts</th></>}
              {probabilities ? probabilities.columns?.map(column => <th key={column.id} className="min-w-28 px-3 py-2 text-center" title={`Posições: ${column.positions.join(", ")}`}><span className="inline-block border-b-2 pb-1" style={{ borderColor: column.color ?? undefined }}>{column.label}</span></th>) : <>
              <th className="w-10 py-2 text-center">J</th>
              <th className="w-10 py-2 text-center">V</th>
              <th className="w-10 py-2 text-center">E</th>
              <th className="w-10 py-2 text-center">D</th>
              <th className="w-10 py-2 text-center">GP</th>
              <th className="w-10 py-2 text-center">GC</th>
              <th className="w-10 py-2 text-center">SG</th>
              <th className="w-12 py-2 text-center">Pts</th>
              </>}
            </tr>
          </thead>
          <tbody>
            {standings.map((s, i) => {
              const liveColor = s.live?.result === "win" ? "text-emerald-700" : s.live?.result === "loss" ? "text-red-600" : "text-blue-700";
              const [lowerScore, higherScore] = s.live ? [Math.min(s.live.home_score, s.live.away_score), Math.max(s.live.home_score, s.live.away_score)] : [0, 0];
              const [goalsFor, goalsAgainst] = s.live?.result === "loss" ? [lowerScore, higherScore] : [higherScore, lowerScore];
              const liveTitle = s.live ? `Ao vivo: ${s.live.home_team_name} ${s.live.home_score}–${s.live.away_score} ${s.live.away_team_name} · ${s.live.clock ?? "Em andamento"}. Números provisórios.` : undefined;
              return (
              <tr
                key={s.team_id ?? s.team_name}
                className="border-b border-stone-100 hover:bg-stone-50"
              >
                <td className="py-2 pl-2 text-stone-500" style={
                  s.zone_color
                    ? { borderLeft: `3px solid ${s.zone_color}` }
                    : qualifyingCount && i < qualifyingCount
                      ? { borderLeft: "3px solid #10b981" }
                      : undefined
                } title={s.tied ? "Posição compartilhada conforme o regulamento" : s.zone_footnote ?? s.zone_description ?? undefined}>{s.position ?? i + 1}{s.playoff_required || s.zone_footnote ? "*" : ""}</td>
                <td className="py-2">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1">{s.team_id ? (
                    <Link to={`/times/${s.team_id}`} className="flex items-center gap-2 hover:underline">
                      <TeamLogo name={s.team_name} logoUrl={s.team_logo ?? logos.get(s.team_name)} size={20} />
                      <span className="font-semibold text-stone-900">{s.team_name}</span>
                    </Link>
                  ) : (
                    <span className="flex items-center gap-2">
                      <TeamLogo name={s.team_name} logoUrl={s.team_logo ?? logos.get(s.team_name)} size={20} />
                      <span className="font-semibold text-stone-900">{s.team_name}</span>
                    </span>
                  )}
                  {s.live && <Link to={`/partidas/${s.live.match_id}`} title={liveTitle} aria-label={liveTitle} className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-red-200 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-red-600"><span aria-hidden="true" className="live-clock-pulse h-1.5 w-1.5 rounded-full bg-red-500" />{goalsFor}–{goalsAgainst}<span className="ml-0.5">{s.live.clock ?? "Ao vivo"}</span></Link>}
                  </div>
                </td>
                {probabilities && (() => {
                  const team = probabilities.teams?.find(item => item.team_id === String(s.team_id));
                  return <><td className="px-3 py-2 text-center text-xs text-stone-500">{team?.games_remaining != null ? <><span className="block">{team.games_remaining} jogos</span><span className="block font-mono">{team.points_remaining} pts</span></> : "—"}</td><td className="px-3 py-2 text-center font-mono font-semibold text-stone-900" title={team?.points_current != null ? `${team.points_current} pontos atuais + ${team.points_remaining} pontos possíveis` : undefined}>{team?.points_maximum ?? "—"}</td></>;
                })()}
                {probabilities ? probabilities.columns?.map(column => {
                  const team = probabilities.teams?.find(team => team.team_id === String(s.team_id));
                  const p = team?.probabilities[column.id];
                  const proof = team?.certainties?.[column.id];
                  const label = proof ? `${100 * proof.value}%` : p == null ? "—" : p < .001 ? "<0,1%" : p > .999 ? ">99,9%" : `${(100 * p).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
                  return <td key={column.id} className="px-3 py-3 text-center font-mono font-semibold text-stone-900" title={proof ? `Matematicamente comprovado para a faixa atual. ${proof.reason}` : p == null ? "Sem dados" : `${(p * 100).toLocaleString("pt-BR", { maximumFractionDigits: 3 })}% nas simulações`}>{label}</td>;
                }) : <>
                <td className="text-center text-stone-600">{s.played}</td>
                <td title={liveTitle} className={`text-center ${s.live?.result === "win" ? `${liveColor} font-semibold live-clock-pulse` : "text-stone-600"}`}>{s.wins}</td>
                <td title={liveTitle} className={`text-center ${s.live?.result === "draw" ? `${liveColor} font-semibold live-clock-pulse` : "text-stone-600"}`}>{s.draws}</td>
                <td title={liveTitle} className={`text-center ${s.live?.result === "loss" ? `${liveColor} font-semibold live-clock-pulse` : "text-stone-600"}`}>{s.losses}</td>
                <td title={liveTitle} className="text-center text-stone-600">{s.goals_for}</td>
                <td title={liveTitle} className="text-center text-stone-600">{s.goals_against}</td>
                <td
                  className={
                    "text-center " +
                    (s.goal_diff > 0 ? "text-emerald-700" : s.goal_diff < 0 ? "text-red-600" : "text-stone-500")
                  }
                  title={liveTitle}
                >
                  {s.goal_diff > 0 ? `+${s.goal_diff}` : s.goal_diff}
                </td>
                <td title={[liveTitle, s.points_note].filter(Boolean).join(' · ') || undefined} className={`text-center font-mono font-bold ${s.live ? `${liveColor} live-clock-pulse` : "text-stone-900"}`}>{s.points}{s.points_note && <sup aria-label={s.points_note}>†</sup>}</td>
                </>}
              </tr>
            );})}
          </tbody>
        </table>
      </div>

      {standings[0]?.rules_notice && <p className="mt-3 text-xs leading-relaxed text-stone-500">{standings[0].rules_notice}</p>}
      {standings.filter(s => s.points_note).map(s => (
        <p key={`points-${s.team_id ?? s.team_name}`} className="mt-3 text-xs leading-relaxed text-stone-500">† {s.team_name}: {s.points_note}</p>
      ))}
      {Array.from(new Set(standings.map((s) => s.zone_footnote).filter(Boolean))).map((nota) => (
        <p key={nota} className="mt-3 text-xs leading-relaxed text-stone-500">{nota}</p>
      ))}
      {zonas.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
          {zonas.map(([descricao, cor]) => (
            <span key={descricao} className="flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5" style={{ backgroundColor: cor ?? undefined }} />
              {descricao}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
