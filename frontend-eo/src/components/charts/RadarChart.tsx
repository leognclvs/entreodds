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
        <PolarGrid stroke="#e7e5e4" />
        <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fill: "#57534e" }} />
        <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fontSize: 9, fill: "#a8a29e" }} />
        <Radar name={labelA} dataKey="a" stroke="#1c1917" fill="#1c1917" fillOpacity={0.25} />
        <Radar name={labelB} dataKey="b" stroke="#b45309" fill="#b45309" fillOpacity={0.25} />
        <Tooltip contentStyle={{ fontSize: 12, border: "1px solid #e7e5e4", borderRadius: 0 }} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
      </ReRadarChart>
    </ResponsiveContainer>
  );
}
