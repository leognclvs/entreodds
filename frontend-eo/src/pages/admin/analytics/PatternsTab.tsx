import { useState } from "react";

import { AnalyticsFiltersBar } from "@/components/analytics/AnalyticsFiltersBar";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAnalyticsPatterns } from "@/hooks/useAnalytics";
import type { AnalyticsFilters } from "@/types/analytics";

export function PatternsTab() {
  const [filters, setFilters] = useState<AnalyticsFilters>({});
  const { data, isLoading } = useAnalyticsPatterns(filters);

  return (
    <div>
      <AnalyticsFiltersBar filters={filters} onChange={setFilters} />

      {isLoading || !data ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {data.map((pattern) => (
            <div key={pattern.key} className="border border-stone-200 bg-paper p-4">
              <h3 className="font-serif text-base font-bold text-stone-900">{pattern.title}</h3>
              <p className="mb-3 text-xs text-stone-500">{pattern.description}</p>
              {pattern.rows.length === 0 ? (
                <EmptyState title="Sem amostra suficiente no filtro atual" />
              ) : (
                <ol className="space-y-1.5">
                  {pattern.rows.map((row, i) => (
                    <li key={i} className="flex items-center justify-between gap-3 border-b border-stone-100 py-1.5 text-sm last:border-0">
                      <span className="flex items-baseline gap-2 truncate">
                        <span className="font-mono text-xs text-stone-400">{i + 1}.</span>
                        <span className="truncate font-medium text-stone-800">{row.label}</span>
                      </span>
                      <span className="flex-shrink-0 text-right">
                        <span className="font-bold text-stone-900">{row.value}</span>
                        {row.sub && <span className="ml-1.5 text-[10px] text-stone-400">{row.sub}</span>}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
