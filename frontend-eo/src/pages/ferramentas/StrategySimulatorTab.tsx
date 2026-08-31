import { Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useCreateStrategySimulation, useDeleteStrategySimulation, useStrategySimulations } from "@/hooks/useTools";
import { simularEstrategia } from "@/lib/strategySimulation";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { SimulationResult, StrategyMethod, StrategySimulationFormInput } from "@/types/tools";

const METODOS: { id: StrategyMethod; label: string; ajuda: string }[] = [
  { id: "fixed", label: "Stake fixa", ajuda: "Valor em R$ apostado igual em toda aposta." },
  { id: "percentage", label: "Percentual da banca", ajuda: "% do saldo ATUAL, recalculado a cada aposta." },
  { id: "kelly", label: "Critério de Kelly", ajuda: "Fração do Kelly cheio a aplicar (1 = Kelly integral, 0.5 = meio-Kelly)." },
  { id: "martingale", label: "Martingale", ajuda: "Valor-base em R$; dobra após derrota, volta à base após vitória." },
];

function valorInicial(): StrategySimulationFormInput {
  return { name: "Simulação", method: "fixed", initial_bankroll: 1000, stake_value: 20, min_odds: 2, num_bets: 100, win_probability: 50 };
}

function GraficoBanca({ curva }: { curva: number[] }) {
  const max = Math.max(...curva, 1);
  const min = Math.min(...curva, 0);
  const range = max - min || 1;
  return (
    <div className="flex h-24 items-end gap-px overflow-hidden">
      {curva.map((v, i) => (
        <div
          key={i}
          className={`w-full ${v >= curva[0] ? "bg-emerald-500" : "bg-red-500"}`}
          style={{ height: `${Math.max(2, ((v - min) / range) * 100)}%` }}
        />
      ))}
    </div>
  );
}

function ResultadoSimulacao({ resultado, bancaInicial }: { resultado: SimulationResult; bancaInicial: number }) {
  return (
    <div className="border border-stone-200 p-4">
      <GraficoBanca curva={resultado.bankroll_curve} />
      <div className="mt-4 grid grid-cols-3 gap-3 text-center sm:grid-cols-6">
        {[
          ["Banca Final", `R$ ${resultado.final_bankroll.toFixed(0)}`],
          ["ROI", `${resultado.roi_pct >= 0 ? "+" : ""}${resultado.roi_pct.toFixed(1)}%`],
          ["Vitórias", resultado.wins],
          ["Derrotas", resultado.losses],
          ["Maior Queda", `${resultado.max_drawdown_pct.toFixed(0)}%`],
          ["Seq. Derrotas", resultado.longest_losing_streak],
        ].map(([label, valor]) => (
          <div key={label as string}>
            <p className="font-mono text-sm font-bold text-stone-900">{valor}</p>
            <p className="text-[9px] tracking-wider text-stone-400 uppercase">{label}</p>
          </div>
        ))}
      </div>
      {resultado.busted && <p className="mt-3 text-center text-xs font-semibold text-red-700">Banca quebrou antes do fim das apostas simuladas.</p>}
      <p className="mt-2 text-center text-[10px] text-stone-400">Banca inicial: R$ {bancaInicial.toFixed(0)}</p>
    </div>
  );
}

export function StrategySimulatorTab() {
  const { data: salvas, isLoading } = useStrategySimulations();
  const salvar = useCreateStrategySimulation();
  const excluir = useDeleteStrategySimulation();

  const [form, setForm] = useState<StrategySimulationFormInput>(valorInicial);
  const [resultado, setResultado] = useState<SimulationResult | null>(null);

  function atualizarCampo<K extends keyof StrategySimulationFormInput>(campo: K, valor: StrategySimulationFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
    setResultado(null);
  }

  function rodarSimulacao() {
    setResultado(
      simularEstrategia({
        method: form.method,
        initialBankroll: form.initial_bankroll,
        stakeValue: form.stake_value,
        minOdds: form.min_odds,
        numBets: form.num_bets,
        winProbability: form.win_probability / 100,
      }),
    );
  }

  function salvarResultado() {
    if (!resultado) return;
    salvar.mutate({
      ...form,
      win_probability: form.win_probability / 100,
      source: "win_probability",
      result_summary: resultado,
    });
  }

  return (
    <div className="space-y-6">
      <div className="border border-stone-200 bg-stone-50 p-3 text-xs text-stone-500">
        Simula uma sequência de apostas com a MESMA odd e a MESMA probabilidade de vitória informadas abaixo (Monte Carlo) — não é um
        backtest de partidas reais.
      </div>

      <div>
        <label className={classeLabel}>Nome</label>
        <input className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
      </div>

      <div>
        <label className={classeLabel}>Método de gestão de banca</label>
        <select className={classeInput} value={form.method} onChange={(e) => atualizarCampo("method", e.target.value as StrategyMethod)}>
          {METODOS.map((m) => (
            <option key={m.id} value={m.id}>{m.label}</option>
          ))}
        </select>
        <p className="mt-1 text-xs text-stone-400">{METODOS.find((m) => m.id === form.method)?.ajuda}</p>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <div>
          <label className={classeLabel}>Banca inicial (R$)</label>
          <input type="number" min={1} className={classeInput} value={form.initial_bankroll} onChange={(e) => atualizarCampo("initial_bankroll", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>{form.method === "kelly" ? "Fração de Kelly" : form.method === "percentage" ? "% da banca" : "Stake (R$)"}</label>
          <input type="number" step="0.01" min={0} className={classeInput} value={form.stake_value} onChange={(e) => atualizarCampo("stake_value", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Odd</label>
          <input type="number" step="0.01" min={1.01} className={classeInput} value={form.min_odds} onChange={(e) => atualizarCampo("min_odds", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Nº de apostas</label>
          <input type="number" min={1} max={1000} className={classeInput} value={form.num_bets} onChange={(e) => atualizarCampo("num_bets", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Prob. de vitória (%)</label>
          <input type="number" min={1} max={99} className={classeInput} value={form.win_probability} onChange={(e) => atualizarCampo("win_probability", Number(e.target.value))} />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button onClick={rodarSimulacao} className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700">
          Simular
        </button>
        {resultado && (
          <button
            onClick={salvarResultado}
            disabled={salvar.isPending}
            className="border border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:border-stone-900 disabled:opacity-50"
          >
            {salvar.isPending ? "Salvando..." : "Salvar Resultado"}
          </button>
        )}
      </div>

      {resultado && <ResultadoSimulacao resultado={resultado} bancaInicial={form.initial_bankroll} />}

      <div className="border-t border-stone-200 pt-6">
        <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">Simulações Salvas</h3>
        {isLoading ? (
          <LoadingState />
        ) : !salvas || salvas.length === 0 ? (
          <EmptyState title="Nenhuma simulação salva ainda" />
        ) : (
          <div className="space-y-2">
            {salvas.map((s) => (
              <div key={s.id} className="flex items-center justify-between border border-stone-200 p-3 text-sm">
                <div>
                  <p className="font-semibold text-stone-900">{s.name}</p>
                  <p className="text-xs text-stone-400">
                    {METODOS.find((m) => m.id === s.method)?.label} · {s.num_bets} apostas ·{" "}
                    <span className={Number(s.result_summary.roi_pct) >= 0 ? "text-emerald-700" : "text-red-700"}>
                      ROI {Number(s.result_summary.roi_pct) >= 0 ? "+" : ""}
                      {Number(s.result_summary.roi_pct).toFixed(1)}%
                    </span>
                  </p>
                </div>
                <button onClick={() => excluir.mutate(s.id)} className="text-stone-400 hover:text-red-600" title="Excluir">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
