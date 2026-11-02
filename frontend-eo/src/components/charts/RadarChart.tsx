import {
  Legend,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart as ReRadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import type { RadarPoint } from "@/types/analytics";

/** Radar comparativo de duas entidades (times/técnicos/jogadores) — eixos já normalizados 0-100 pelo backend (ver `apps.analytics.comparator`). */
export function RadarChart({ data, labelA, labelB, height = 280 }: { data: RadarPoint[]; labelA: string; labelB: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ReRadarChart data={data} outerRadius="70%">
        <PolarGrid stroke="var(--color-stone-200)" />
        <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fill: "var(--color-stone-600)" }} />
        <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fontSize: 9, fill: "var(--color-stone-400)" }} />
        <Radar name={labelA} dataKey="a" stroke="var(--color-stone-900)" fill="var(--color-stone-900)" fillOpacity={0.25} />
        <Radar name={labelB} dataKey="b" stroke="#b45309" fill="#b45309" fillOpacity={0.25} />
        <Tooltip contentStyle={{ fontSize: 12, border: "1px solid var(--color-stone-200)", borderRadius: 0, backgroundColor: "var(--color-paper)", color: "var(--color-stone-900)" }} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
      </ReRadarChart>
    </ResponsiveContainer>
  );
}
