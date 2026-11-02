import { Bar, BarChart as ReBarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export interface BarDataPoint {
  label: string;
  value: number;
}

const TICK_STYLE = { fontSize: 11, fill: "var(--color-stone-500)" };

/** Par de `LineChart` — hoje usado para taxa de acerto por mercado/faixa de odds na página de perfil. */
export function BarChart({
  data,
  height = 200,
  color = "var(--color-stone-900)",
  formatValue = (v: number) => String(v),
}: {
  data: BarDataPoint[];
  height?: number;
  color?: string;
  formatValue?: (v: number) => string;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ReBarChart data={data} margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
        <CartesianGrid vertical={false} stroke="var(--color-stone-200)" />
        <XAxis dataKey="label" tick={TICK_STYLE} tickLine={false} axisLine={false} />
        <YAxis tick={TICK_STYLE} tickLine={false} axisLine={false} tickFormatter={formatValue} width={44} />
        <Tooltip
          formatter={(value) => formatValue(Number(value))}
          cursor={{ fill: "var(--color-stone-100)" }}
          contentStyle={{ fontSize: 12, border: "1px solid var(--color-stone-200)", borderRadius: 0, backgroundColor: "var(--color-paper)", color: "var(--color-stone-900)" }}
        />
        <Bar dataKey="value" fill={color} radius={[2, 2, 0, 0]} />
      </ReBarChart>
    </ResponsiveContainer>
  );
}
