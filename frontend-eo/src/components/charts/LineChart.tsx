import {
  CartesianGrid,
  Line,
  LineChart as ReLineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface LineDataPoint {
  label: string;
  value: number;
}

const TICK_STYLE = { fontSize: 11, fill: "var(--color-stone-500)" };

/** Ponto único (`components/charts/`) reaproveitado por qualquer gráfico de linha do site — hoje só a evolução de lucro na página de perfil, mas deliberadamente genérico. */
export function LineChart({
  data,
  height = 200,
  color = "var(--color-stone-900)",
  referenceValue,
  formatValue = (v: number) => String(v),
}: {
  data: LineDataPoint[];
  height?: number;
  color?: string;
  referenceValue?: number;
  formatValue?: (v: number) => string;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ReLineChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 8 }}>
        <CartesianGrid vertical={false} stroke="var(--color-stone-200)" />
        <XAxis dataKey="label" tick={TICK_STYLE} tickLine={false} axisLine={false} />
        <YAxis tick={TICK_STYLE} tickLine={false} axisLine={false} tickFormatter={formatValue} width={44} />
        <Tooltip
          formatter={(value) => formatValue(Number(value))}
          contentStyle={{ fontSize: 12, border: "1px solid var(--color-stone-200)", borderRadius: 0, backgroundColor: "var(--color-paper)", color: "var(--color-stone-900)" }}
        />
        {referenceValue !== undefined && <ReferenceLine y={referenceValue} stroke="var(--color-stone-400)" strokeDasharray="4 2" />}
        <Line type="monotone" dataKey="value" stroke={color} strokeWidth={2} dot={{ fill: color, r: 3 }} activeDot={{ r: 5 }} />
      </ReLineChart>
    </ResponsiveContainer>
  );
}
