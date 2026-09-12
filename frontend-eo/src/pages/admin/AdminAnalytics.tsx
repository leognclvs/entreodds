import { clsx } from "clsx";
import { useState } from "react";

import { BacktestTab } from "@/pages/admin/analytics/BacktestTab";
import { ComparatorTab } from "@/pages/admin/analytics/ComparatorTab";
import { OverviewTab } from "@/pages/admin/analytics/OverviewTab";
import { PatternsTab } from "@/pages/admin/analytics/PatternsTab";
import { QueryBuilderTab } from "@/pages/admin/analytics/QueryBuilderTab";
import { StatsToolkitTab } from "@/pages/admin/analytics/StatsToolkitTab";

type Aba = "visao-geral" | "consultas" | "comparador" | "padroes" | "estatistica" | "backtest";

const ABAS: { id: Aba; label: string }[] = [
  { id: "visao-geral", label: "Visão Geral" },
  { id: "consultas", label: "Construtor de Consultas" },
  { id: "comparador", label: "Comparador" },
  { id: "padroes", label: "Padrões" },
  { id: "estatistica", label: "Ferramentas Estatísticas" },
  { id: "backtest", label: "Backtest" },
];

/**
 * Central de Análises — BI interno sobre `apps.catalog.Match`/`MatchEvent`/
 * `PlayerMatchStat` (tradução de `src/services/analytics*.ts` e
 * `backtestService.ts` do projeto original). Cada aba é um módulo
 * independente do backend (`apps.analytics.{dataset,overview,patterns,
 * comparator,stats_engine}`, `apps.calculators.services.run_backtest`) —
 * ver a auditoria de portação para o que ficou de fora desta rodada (a
 * Central de Inteligência por partida — CLV/EV ao vivo — que depende de um
 * módulo de rastreamento de odds ainda não construído).
 */
export default function AdminAnalytics() {
  const [aba, setAba] = useState<Aba>("visao-geral");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Central de Análises</h2>
        <p className="text-sm text-stone-500">BI interno: KPIs, consultas, comparações, padrões e ferramentas estatísticas sobre o catálogo.</p>
      </div>

      <div className="mb-6 flex flex-wrap gap-1 border-b border-stone-200">
        {ABAS.map((item) => (
          <button
            key={item.id}
            onClick={() => setAba(item.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {aba === "visao-geral" && <OverviewTab />}
      {aba === "consultas" && <QueryBuilderTab />}
      {aba === "comparador" && <ComparatorTab />}
      {aba === "padroes" && <PatternsTab />}
      {aba === "estatistica" && <StatsToolkitTab />}
      {aba === "backtest" && <BacktestTab />}
    </div>
  );
}
