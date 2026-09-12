import { Activity, BarChart3, Calendar, Shield, Trophy, Users } from "lucide-react";
import { useState } from "react";

import { AnalyticsFiltersBar } from "@/components/analytics/AnalyticsFiltersBar";
import { BarChart } from "@/components/charts/BarChart";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAnalyticsOverview } from "@/hooks/useAnalytics";
import type { AnalyticsFilters } from "@/types/analytics";

function Kpi({ icon: Icon, label, value }: { icon: typeof Users; label: string; value: string | number }) {
  return (
    <div className="border border-stone-200 bg-paper p-3">
      <p className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold tracking-wide text-stone-400 uppercase">
        <Icon className="h-3 w-3" /> {label}
      </p>
      <p className="font-serif text-xl font-bold text-stone-900">{value}</p>
    </div>
  );
}

export function OverviewTab() {
  const [filters, setFilters] = useState<AnalyticsFilters>({});
  const { data, isLoading } = useAnalyticsOverview(filters);

  return (
    <div>
      <AnalyticsFiltersBar filters={filters} onChange={setFilters} />

      {isLoading || !data ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            <Kpi icon={BarChart3} label="Partidas" value={data.kpis.total_matches} />
            <Kpi icon={Trophy} label="Competições" value={data.kpis.competitions} />
            <Kpi icon={Calendar} label="Temporadas" value={data.kpis.seasons} />
            <Kpi icon={Shield} label="Times" value={data.kpis.teams} />
            <Kpi icon={Users} label="Jogadores" value={data.kpis.players} />
            <Kpi icon={Activity} label="Eventos" value={data.kpis.events} />
            <Kpi icon={Activity} label="Stats de jogador" value={data.kpis.player_stats} />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Partidas por competição</h3>
              <BarChart data={data.matches_by_competition.slice(0, 10)} height={200} />
            </div>
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Partidas por temporada</h3>
              <BarChart data={data.matches_by_season.slice(0, 10)} height={200} />
            </div>
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Médias por partida</h3>
              <BarChart data={data.averages} height={220} />
            </div>
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Gols por faixa de minuto</h3>
              <BarChart data={data.goals_by_minute_bucket} height={220} />
            </div>
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Distribuição de placares (top 12)</h3>
              <BarChart data={data.score_distribution} height={220} />
            </div>
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">% Over por linha de gols</h3>
              <BarChart data={data.over_percentages} height={220} formatValue={(v) => `${v}%`} />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-2">
            <div className="border border-stone-200 bg-paper p-4 text-center">
              <p className="text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Ambos marcam</p>
              <p className="font-serif text-3xl font-bold text-stone-900">{data.btts_percent}%</p>
            </div>
            <div className="border border-stone-200 bg-paper p-4 text-center">
              <p className="text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Algum lado sem sofrer gol</p>
              <p className="font-serif text-3xl font-bold text-stone-900">{data.clean_sheets_percent}%</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
