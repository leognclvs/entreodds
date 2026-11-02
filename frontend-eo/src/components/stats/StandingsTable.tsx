import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import type { TeamStanding } from "@/types/catalog";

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
export function StandingsTable({ standings, qualifyingCount }: { standings: TeamStanding[]; qualifyingCount?: number }) {
  const logos = useTeamLogoMap();
  const zonas = Array.from(
    new Map(standings.filter((s) => s.zone_description).map((s) => [s.zone_description, s.zone_color])).entries(),
  );

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
              <th className="w-8 py-2 text-left">#</th>
              <th className="py-2 text-left">Time</th>
              <th className="w-10 py-2 text-center">J</th>
              <th className="w-10 py-2 text-center">V</th>
              <th className="w-10 py-2 text-center">E</th>
              <th className="w-10 py-2 text-center">D</th>
              <th className="w-10 py-2 text-center">GP</th>
              <th className="w-10 py-2 text-center">GC</th>
              <th className="w-10 py-2 text-center">SG</th>
              <th className="w-12 py-2 text-center">Pts</th>
            </tr>
          </thead>
          <tbody>
            {standings.map((s, i) => (
              <tr
                key={s.team_id ?? s.team_name}
                className="border-b border-stone-100 hover:bg-stone-50"
                style={
                  s.zone_color
                    ? { borderLeft: `3px solid ${s.zone_color}` }
                    : qualifyingCount && i < qualifyingCount
                      ? { borderLeft: "3px solid #10b981" }
                      : undefined
                }
              >
                <td className="py-2 pl-2 text-stone-500" title={s.tied ? "Posição compartilhada conforme o regulamento" : undefined}>{s.position ?? i + 1}{s.playoff_required ? "*" : ""}</td>
                <td className="py-2">
                  {s.team_id ? (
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
                </td>
                <td className="text-center text-stone-600">{s.played}</td>
                <td className="text-center text-stone-600">{s.wins}</td>
                <td className="text-center text-stone-600">{s.draws}</td>
                <td className="text-center text-stone-600">{s.losses}</td>
                <td className="text-center text-stone-600">{s.goals_for}</td>
                <td className="text-center text-stone-600">{s.goals_against}</td>
                <td
                  className={
                    "text-center " +
                    (s.goal_diff > 0 ? "text-emerald-700" : s.goal_diff < 0 ? "text-red-600" : "text-stone-500")
                  }
                >
                  {s.goal_diff > 0 ? `+${s.goal_diff}` : s.goal_diff}
                </td>
                <td className="text-center font-mono font-bold text-stone-900">{s.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {standings[0]?.rules_notice && <p className="mt-3 text-xs leading-relaxed text-stone-500">{standings[0].rules_notice}</p>}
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
