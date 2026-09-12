import { useState } from "react";

import { LineChart } from "@/components/charts/LineChart";
import { EmptyState } from "@/components/ui/EmptyState";
import { useBacktest } from "@/hooks/useAnalytics";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { BacktestStakeMode } from "@/types/analytics";

const STAKE_MODES: { value: BacktestStakeMode; label: string }[] = [
  { value: "fixa", label: "Stake fixa" },
  { value: "kelly", label: "Kelly integral" },
  { value: "kelly_meio", label: "Meio Kelly" },
  { value: "kelly_quarto", label: "Quarto de Kelly" },
];

/**
 * Reprocessa as apostas do Simulador (`SimulatedBet`) já resolvidas com um
 * método de stake diferente — "e se eu tivesse apostado assim desde o
 * início" (ver `apps.calculators.services.run_backtest`). Nunca altera as
 * apostas salvas.
 */
export function BacktestTab() {
  const [initialBankroll, setInitialBankroll] = useState(1000);
  const [stakeMode, setStakeMode] = useState<BacktestStakeMode>("fixa");
  const [fixedStakeUnits, setFixedStakeUnits] = useState(10);
  const backtest = useBacktest();

  function handleRun() {
    backtest.mutate({ initial_bankroll: initialBankroll, stake_mode: stakeMode, fixed_stake_units: fixedStakeUnits });
  }

  const d = backtest.data;

  return (
    <div>
      <div className="mb-4 grid grid-cols-1 gap-3 border border-stone-200 bg-stone-50 p-4 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Banca inicial</label>
          <input type="number" min={1} className={classeInput} value={initialBankroll} onChange={(e) => setInitialBankroll(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Método de stake</label>
          <select className={classeInput} value={stakeMode} onChange={(e) => setStakeMode(e.target.value as BacktestStakeMode)}>
            {STAKE_MODES.map((m) => (
              <option key={m.value} value={m.value}>{m.label}</option>
            ))}
          </select>
        </div>
        {stakeMode === "fixa" && (
          <div>
            <label className={classeLabel}>Unidades por aposta</label>
            <input type="number" min={0.01} step="0.01" className={classeInput} value={fixedStakeUnits} onChange={(e) => setFixedStakeUnits(Number(e.target.value))} />
          </div>
        )}
        <div className="flex items-end">
          <button onClick={handleRun} disabled={backtest.isPending} className="w-full bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
            {backtest.isPending ? "Rodando..." : "Rodar backtest"}
          </button>
        </div>
      </div>

      {!d && !backtest.isPending && <EmptyState title="Configure os parâmetros e rode o backtest" description="Usa as apostas já resolvidas no Simulador de Estratégias." />}

      {d && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatBox label="Banca final" value={d.final_bankroll.toFixed(2)} />
            <StatBox label="Lucro total" value={d.total_profit.toFixed(2)} positive={d.total_profit >= 0} />
            <StatBox label="ROI" value={`${(d.roi * 100).toFixed(1)}%`} positive={d.roi >= 0} />
            <StatBox label="Máximo drawdown" value={`${(d.max_drawdown * 100).toFixed(1)}%`} />
            <StatBox label="Maior sequência de vitórias" value={String(d.longest_win_streak)} />
            <StatBox label="Maior sequência de derrotas" value={String(d.longest_loss_streak)} />
            <StatBox label="Apostas incluídas" value={String(d.bets_included)} />
            <StatBox label="Apostas excluídas" value={String(d.bets_excluded)} />
          </div>

          {d.points.length > 0 ? (
            <div className="border border-stone-200 bg-paper p-4">
              <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Evolução da banca</h3>
              <LineChart data={d.points.map((p) => ({ label: `#${p.index}`, value: p.bankroll }))} height={260} referenceValue={initialBankroll} />
            </div>
          ) : (
            <EmptyState title="Nenhuma aposta resolvida para reprocessar" description="Crie e resolva apostas no Simulador de Estratégias primeiro." />
          )}
        </div>
      )}
    </div>
  );
}

function StatBox({ label, value, positive }: { label: string; value: string; positive?: boolean }) {
  const cor = positive === undefined ? "text-stone-900" : positive ? "text-emerald-700" : "text-red-600";
  return (
    <div className="border border-stone-200 bg-paper p-3">
      <p className="mb-1 text-[10px] font-semibold tracking-wide text-stone-400 uppercase">{label}</p>
      <p className={`font-serif text-lg font-bold ${cor}`}>{value}</p>
    </div>
  );
}
