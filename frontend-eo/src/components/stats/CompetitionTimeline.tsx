import { useMemo, useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { aggregateStandingsFromMatches } from "@/lib/standings";
import type { MatchListItem } from "@/types/catalog";

const TEAM_COLORS = [
  "#dc2626", "#2563eb", "#16a34a", "#d97706", "#7c3aed",
  "#db2777", "#0891b2", "#65a30d", "#c2410c", "#4338ca",
  "#0f766e", "#b45309", "#9333ea", "#be123c", "#0369a1",
  "#166534", "#92400e", "#1d4ed8", "#6d28d9", "#be185d",
];

interface RoundSnapshot {
  round: number;
  positions: Record<string, number>;
}

function computeTimeline(matches: MatchListItem[], matchdays: number[]): RoundSnapshot[] {
  return matchdays.map((round) => {
    const ateAqui = matches.filter((m) => m.matchday <= round && m.status === "finished");
    const standings = aggregateStandingsFromMatches(ateAqui);
    const positions: Record<string, number> = {};
    standings.forEach((s, i) => {
      positions[s.team] = i + 1;
    });
    return { round, positions };
  });
}

/** Aba "Timeline": evolução da posição de cada time rodada a rodada — réplica de `PositionChart`/aba `timeline` de `CompetitionPage.tsx` do original, gráfico SVG desenhado à mão (sem lib de gráficos, mesma escolha do original). */
export function CompetitionTimeline({ matches, matchdays }: { matches: MatchListItem[]; matchdays: number[] }) {
  const allTeams = useMemo(
    () => [...new Set(matches.flatMap((m) => [m.home_team_name, m.away_team_name]))].sort(),
    [matches],
  );
  const [visibleTeams, setVisibleTeams] = useState<Set<string>>(() => new Set(allTeams));

  const timeline = useMemo(() => {
    const ultimaRodadaJogada = matches
      .filter((m) => m.status === "finished")
      .reduce((max, m) => Math.max(max, m.matchday), 0);
    const rodadasJogadas = matchdays.filter((r) => r <= ultimaRodadaJogada);
    return computeTimeline(matches, rodadasJogadas);
  }, [matches, matchdays]);

  const maxPosition = useMemo(() => {
    let max = 1;
    timeline.forEach((t) => Object.values(t.positions).forEach((p) => { if (p > max) max = p; }));
    return max;
  }, [timeline]);

  function toggleTeam(team: string) {
    setVisibleTeams((prev) => {
      const next = new Set(prev);
      if (next.has(team)) next.delete(team);
      else next.add(team);
      return next;
    });
  }

  if (timeline.length < 2) {
    return <EmptyState title="Timeline indisponível" description="São necessárias pelo menos 2 rodadas finalizadas para exibir a timeline." />;
  }

  return (
    <div>
      <div className="mb-4">
        <p className="mb-2 text-xs text-stone-500">Evolução da classificação por rodada. Clique nos times para mostrar/ocultar.</p>
        <div className="flex flex-wrap gap-1.5">
          <button
            onClick={() => setVisibleTeams(new Set(allTeams))}
            className="border border-stone-300 px-2 py-0.5 text-[10px] font-semibold text-stone-600 hover:bg-stone-100"
          >
            Todos
          </button>
          <button
            onClick={() => setVisibleTeams(new Set())}
            className="border border-stone-300 px-2 py-0.5 text-[10px] font-semibold text-stone-600 hover:bg-stone-100"
          >
            Limpar
          </button>
          {allTeams.map((team, ti) => {
            const color = TEAM_COLORS[ti % TEAM_COLORS.length];
            const ativo = visibleTeams.has(team);
            return (
              <button
                key={team}
                onClick={() => toggleTeam(team)}
                className="border px-2 py-0.5 text-[10px] font-semibold transition-all"
                style={ativo ? { backgroundColor: color, borderColor: color, color: "#fff" } : { borderColor: "#d6d3d1", color: "#78716c" }}
              >
                {team}
              </button>
            );
          })}
        </div>
      </div>
      <PositionChart timeline={timeline} allTeams={allTeams} visibleTeams={visibleTeams} numTeams={maxPosition} />
    </div>
  );
}

function PositionChart({
  timeline,
  allTeams,
  visibleTeams,
  numTeams,
}: {
  timeline: RoundSnapshot[];
  allTeams: string[];
  visibleTeams: Set<string>;
  numTeams: number;
}) {
  const W = 800;
  const H = 400;
  const PAD = { top: 20, right: 130, bottom: 36, left: 36 };
  const cW = W - PAD.left - PAD.right;
  const cH = H - PAD.top - PAD.bottom;
  const rounds = timeline.map((t) => t.round);
  const n = rounds.length;
  if (n < 2 || numTeams < 2) return null;

  const xS = (i: number) => (i / (n - 1)) * cW;
  const yS = (pos: number) => ((pos - 1) / (numTeams - 1)) * cH;

  const yLabels: number[] = [];
  for (let p = 1; p <= numTeams; p++) {
    if (p === 1 || p === numTeams || p % 5 === 0) yLabels.push(p);
  }
  const xLabels = rounds.filter((r, i) => i === 0 || i === n - 1 || r % 5 === 0);

  return (
    <div className="w-full overflow-x-auto border border-stone-200 bg-white p-4">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[320px]" style={{ height: "auto" }}>
        <g transform={`translate(${PAD.left},${PAD.top})`}>
          {Array.from({ length: numTeams }, (_, i) => i + 1).map((pos) => (
            <line key={pos} x1={0} y1={yS(pos)} x2={cW} y2={yS(pos)} stroke={pos === 1 ? "#d6d3d1" : "#f5f5f4"} strokeWidth={pos === 1 ? 1.5 : 1} />
          ))}
          {rounds.map((_, i) => (
            <line key={i} x1={xS(i)} y1={0} x2={xS(i)} y2={cH} stroke="#f5f5f4" strokeWidth="1" />
          ))}
          {allTeams.map((team, ti) => {
            if (!visibleTeams.has(team)) return null;
            const color = TEAM_COLORS[ti % TEAM_COLORS.length];
            const pts = timeline
              .map((t, i) => (team in t.positions ? `${xS(i).toFixed(1)},${yS(t.positions[team]).toFixed(1)}` : null))
              .filter(Boolean)
              .join(" ");
            if (!pts) return null;
            return <polyline key={team} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={pts} opacity="0.85" />;
          })}
          {allTeams.map((team, ti) => {
            if (!visibleTeams.has(team)) return null;
            let lastIdx = -1;
            let lastPos = -1;
            timeline.forEach((t, i) => {
              if (team in t.positions) {
                lastIdx = i;
                lastPos = t.positions[team];
              }
            });
            if (lastIdx === -1) return null;
            const color = TEAM_COLORS[ti % TEAM_COLORS.length];
            return (
              <text key={team} x={xS(lastIdx) + 7} y={yS(lastPos) + 4} fontSize="10" fontWeight="600" fill={color}>
                {lastPos}. {team.length > 12 ? `${team.slice(0, 11)}…` : team}
              </text>
            );
          })}
          {yLabels.map((pos) => (
            <text key={pos} x={-8} y={yS(pos) + 4} fontSize="10" fill="#78716c" textAnchor="end">
              {pos}º
            </text>
          ))}
          {xLabels.map((r) => {
            const i = rounds.indexOf(r);
            return (
              <text key={r} x={xS(i)} y={cH + 20} fontSize="10" fill="#78716c" textAnchor="middle">
                {r}
              </text>
            );
          })}
          <line x1={0} y1={0} x2={0} y2={cH} stroke="#d6d3d1" strokeWidth="1" />
          <line x1={0} y1={cH} x2={cW} y2={cH} stroke="#d6d3d1" strokeWidth="1" />
        </g>
      </svg>
      <p className="mt-2 text-center text-[10px] text-stone-400">Rodadas → | ↑ melhor posição no topo</p>
    </div>
  );
}
