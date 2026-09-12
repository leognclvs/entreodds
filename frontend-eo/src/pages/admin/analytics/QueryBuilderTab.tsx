import { useMemo, useState } from "react";

import { AnalyticsFiltersBar } from "@/components/analytics/AnalyticsFiltersBar";
import { BarChart } from "@/components/charts/BarChart";
import { EmptyState } from "@/components/ui/EmptyState";
import { useAnalyticsQuery, useMetricFields } from "@/hooks/useAnalytics";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { AnalyticsFilters, VisualizationType } from "@/types/analytics";

const GROUP_DIMENSIONS: { value: string; label: string }[] = [
  { value: "none", label: "Sem agrupamento" },
  { value: "competition", label: "Competição" },
  { value: "season", label: "Temporada" },
  { value: "referee", label: "Árbitro" },
  { value: "venue", label: "Estádio" },
  { value: "city", label: "Cidade" },
  { value: "homeCoach", label: "Técnico (casa)" },
  { value: "awayCoach", label: "Técnico (fora)" },
];

const VISUALIZATIONS: { value: VisualizationType; label: string }[] = [
  { value: "bar", label: "Barras (agregado)" },
  { value: "histogram", label: "Histograma" },
  { value: "boxplot", label: "Boxplot" },
  { value: "pivot", label: "Tabela dinâmica" },
];

export function QueryBuilderTab() {
  const [filters, setFilters] = useState<AnalyticsFilters>({});
  const [metricKey, setMetricKey] = useState("goals_total");
  const [groupDimension, setGroupDimension] = useState("competition");
  const [visualization, setVisualization] = useState<VisualizationType>("bar");
  const [pivotRow, setPivotRow] = useState("competition");
  const [pivotCol, setPivotCol] = useState("season");

  const { data: metricFields } = useMetricFields();
  const query = useAnalyticsQuery();

  const categorias = useMemo(() => {
    const porCategoria = new Map<string, typeof metricFields>();
    for (const f of metricFields ?? []) {
      if (!porCategoria.has(f.category)) porCategoria.set(f.category, []);
      porCategoria.get(f.category)!.push(f);
    }
    return porCategoria;
  }, [metricFields]);

  function handleRun() {
    query.mutate({
      filters, metric_key: metricKey, group_dimension: visualization === "pivot" ? "none" : groupDimension,
      visualization, pivot_row_dimension: pivotRow, pivot_col_dimension: pivotCol,
    });
  }

  const resultado = query.data;

  return (
    <div>
      <AnalyticsFiltersBar filters={filters} onChange={setFilters} />

      <div className="mb-4 grid grid-cols-1 gap-3 border border-stone-200 bg-paper p-4 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Métrica</label>
          <select className={classeInput} value={metricKey} onChange={(e) => setMetricKey(e.target.value)}>
            {[...categorias.entries()].map(([categoria, campos]) => (
              <optgroup key={categoria} label={categoria}>
                {campos!.map((f) => (
                  <option key={f.key} value={f.key}>{f.label}</option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Visualização</label>
          <select className={classeInput} value={visualization} onChange={(e) => setVisualization(e.target.value as VisualizationType)}>
            {VISUALIZATIONS.map((v) => (
              <option key={v.value} value={v.value}>{v.label}</option>
            ))}
          </select>
        </div>
        {visualization !== "pivot" ? (
          <div>
            <label className={classeLabel}>Agrupar por</label>
            <select className={classeInput} value={groupDimension} onChange={(e) => setGroupDimension(e.target.value)}>
              {GROUP_DIMENSIONS.map((d) => (
                <option key={d.value} value={d.value}>{d.label}</option>
              ))}
            </select>
          </div>
        ) : (
          <>
            <div>
              <label className={classeLabel}>Linhas</label>
              <select className={classeInput} value={pivotRow} onChange={(e) => setPivotRow(e.target.value)}>
                {GROUP_DIMENSIONS.filter((d) => d.value !== "none").map((d) => (
                  <option key={d.value} value={d.value}>{d.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={classeLabel}>Colunas</label>
              <select className={classeInput} value={pivotCol} onChange={(e) => setPivotCol(e.target.value)}>
                {GROUP_DIMENSIONS.filter((d) => d.value !== "none").map((d) => (
                  <option key={d.value} value={d.value}>{d.label}</option>
                ))}
              </select>
            </div>
          </>
        )}
        <div className="flex items-end">
          <button onClick={handleRun} disabled={query.isPending} className="w-full bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
            {query.isPending ? "Consultando..." : "Rodar consulta"}
          </button>
        </div>
      </div>

      {resultado && (
        <div className="space-y-4">
          <p className="text-xs text-stone-400">{resultado.result_count} partida(s) no filtro atual.</p>

          {visualization === "bar" && (
            <div className="border border-stone-200 bg-paper p-4">
              <BarChart data={resultado.grouped.map((g) => ({ label: g.group, value: g.stats.mean }))} height={260} />
            </div>
          )}

          {visualization === "histogram" && resultado.histogram && (
            <div className="border border-stone-200 bg-paper p-4">
              <BarChart data={resultado.histogram.map((h) => ({ label: h.label, value: h.value }))} height={260} />
            </div>
          )}

          {visualization === "boxplot" && resultado.box_plot && (
            <div className="overflow-x-auto border border-stone-200 bg-paper p-4">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                    <th className="py-2 text-left">Grupo</th>
                    <th className="py-2 text-center">Mín</th>
                    <th className="py-2 text-center">Q1</th>
                    <th className="py-2 text-center">Mediana</th>
                    <th className="py-2 text-center">Q3</th>
                    <th className="py-2 text-center">Máx</th>
                    <th className="py-2 text-center">N</th>
                  </tr>
                </thead>
                <tbody>
                  {resultado.box_plot.map((b) => (
                    <tr key={b.group} className="border-b border-stone-100">
                      <td className="py-2 font-medium text-stone-800">{b.group}</td>
                      <td className="py-2 text-center font-mono">{b.min.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono">{b.q1.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono font-bold">{b.median.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono">{b.q3.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono">{b.max.toFixed(2)}</td>
                      <td className="py-2 text-center text-stone-400">{b.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {visualization === "pivot" && resultado.pivot && (
            <div className="overflow-x-auto border border-stone-200 bg-paper p-4">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                    <th className="py-2 pr-3 text-left">—</th>
                    {resultado.pivot.columns.map((c) => (
                      <th key={c} className="px-2 py-2 text-center">{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {resultado.pivot.rows.map((r, ri) => (
                    <tr key={r} className="border-b border-stone-100">
                      <td className="py-2 pr-3 font-medium text-stone-800">{r}</td>
                      {resultado.pivot!.columns.map((_c, ci) => {
                        const v = resultado.pivot!.cells[ri][ci];
                        return (
                          <td key={ci} className="px-2 py-2 text-center font-mono text-stone-600">
                            {v === null ? "—" : v.toFixed(2)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {visualization !== "pivot" && (
            <div className="overflow-x-auto border border-stone-200 bg-paper p-4">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                    <th className="py-2 text-left">Grupo</th>
                    <th className="py-2 text-center">N</th>
                    <th className="py-2 text-center">Média</th>
                    <th className="py-2 text-center">Mediana</th>
                    <th className="py-2 text-center">Desvio padrão</th>
                    <th className="py-2 text-center">Min–Máx</th>
                  </tr>
                </thead>
                <tbody>
                  {resultado.grouped.map((g) => (
                    <tr key={g.group} className="border-b border-stone-100">
                      <td className="py-2 font-medium text-stone-800">{g.group}</td>
                      <td className="py-2 text-center text-stone-400">{g.stats.count}</td>
                      <td className="py-2 text-center font-mono font-bold">{g.stats.mean.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono">{g.stats.median.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono">{g.stats.std_dev.toFixed(2)}</td>
                      <td className="py-2 text-center font-mono text-stone-500">{g.stats.min.toFixed(1)}–{g.stats.max.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {!resultado && !query.isPending && <EmptyState title="Configure a consulta e clique em Rodar" />}
    </div>
  );
}
