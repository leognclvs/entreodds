import { useAnalyticsFilterOptions } from "@/hooks/useAnalytics";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { AnalyticsFilters } from "@/types/analytics";

/**
 * Filtros do Construtor de Consultas — cobre os campos de uso mais comum
 * (competição, time, árbitro, período, últimos N jogos) do conjunto maior
 * suportado pelo backend (`apps.analytics.dataset.build_filtered_queryset`,
 * que também aceita temporada/rodada/grupo/adversário/estádio/cidade/
 * técnico/faixas de odds — de propósito deixados fora da UI por ora, pra
 * não virar um formulário de 20 campos).
 */
export function AnalyticsFiltersBar({ filters, onChange }: { filters: AnalyticsFilters; onChange: (f: AnalyticsFilters) => void }) {
  const { data: options } = useAnalyticsFilterOptions();

  function set<K extends keyof AnalyticsFilters>(key: K, value: AnalyticsFilters[K]) {
    onChange({ ...filters, [key]: value || undefined });
  }

  return (
    <div className="mb-4 flex flex-wrap items-end gap-3 border border-stone-200 bg-stone-50 p-3">
      <div>
        <label className={classeLabel}>Competição</label>
        <select className={classeInput} value={filters.competition ?? ""} onChange={(e) => set("competition", e.target.value)}>
          <option value="">Todas</option>
          {(options?.competitions ?? []).map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>
      <div>
        <label className={classeLabel}>Time</label>
        <select className={classeInput} value={filters.team ?? ""} onChange={(e) => set("team", e.target.value)}>
          <option value="">Todos</option>
          {(options?.teams ?? []).map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>
      <div>
        <label className={classeLabel}>Árbitro</label>
        <select className={classeInput} value={filters.referee_name ?? ""} onChange={(e) => set("referee_name", e.target.value)}>
          <option value="">Todos</option>
          {(options?.referees ?? []).map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
      </div>
      <div>
        <label className={classeLabel}>De</label>
        <input type="date" className={classeInput} value={filters.date_start?.slice(0, 10) ?? ""} onChange={(e) => set("date_start", e.target.value)} />
      </div>
      <div>
        <label className={classeLabel}>Até</label>
        <input type="date" className={classeInput} value={filters.date_end?.slice(0, 10) ?? ""} onChange={(e) => set("date_end", e.target.value)} />
      </div>
      <div className="w-28">
        <label className={classeLabel}>Últimos N jogos</label>
        <input
          type="number" min={1} className={classeInput} value={filters.last_n_games ?? ""}
          onChange={(e) => set("last_n_games", e.target.value ? Number(e.target.value) : undefined)}
        />
      </div>
      {Object.keys(filters).length > 0 && (
        <button onClick={() => onChange({})} className="px-3 py-2 text-xs font-semibold text-stone-500 underline underline-offset-2 hover:text-stone-800">
          Limpar filtros
        </button>
      )}
    </div>
  );
}
