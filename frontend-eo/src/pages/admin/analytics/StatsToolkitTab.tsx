import { useState } from "react";

import {
  useAnova,
  useChiSquare,
  useConfidenceInterval,
  useCorrelation,
  useMetricFields,
  useMonteCarlo,
  useTTest,
} from "@/hooks/useAnalytics";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

const CALCULADORAS = ["correlacao", "intervalo", "t-test", "qui-quadrado", "anova", "monte-carlo"] as const;
type Calculadora = (typeof CALCULADORAS)[number];
const LABELS: Record<Calculadora, string> = {
  correlacao: "Correlação e regressão", intervalo: "Intervalo de confiança", "t-test": "Teste t (2 grupos)",
  "qui-quadrado": "Qui-quadrado", anova: "ANOVA", "monte-carlo": "Monte Carlo",
};

function MetricSelect({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  const { data: fields } = useMetricFields();
  return (
    <div>
      <label className={classeLabel}>{label}</label>
      <select className={classeInput} value={value} onChange={(e) => onChange(e.target.value)}>
        {(fields ?? []).map((f) => (
          <option key={f.key} value={f.key}>{f.label}</option>
        ))}
      </select>
    </div>
  );
}

function ResultBox({ children }: { children: React.ReactNode }) {
  return <div className="mt-4 border border-stone-200 bg-stone-50 p-4 text-sm">{children}</div>;
}

function CorrelationCalc() {
  const [mx, setMx] = useState("shots_total");
  const [my, setMy] = useState("goals_total");
  const mut = useCorrelation();
  return (
    <div>
      <div className="grid grid-cols-2 gap-3">
        <MetricSelect label="Métrica X" value={mx} onChange={setMx} />
        <MetricSelect label="Métrica Y" value={my} onChange={setMy} />
      </div>
      <button onClick={() => mut.mutate({ filters: {}, metric_x: mx, metric_y: my })} className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700">
        Calcular
      </button>
      {mut.data && (
        <ResultBox>
          <p>n = {mut.data.n}</p>
          <p>Pearson (r) = <strong>{mut.data.pearson.toFixed(3)}</strong></p>
          <p>Spearman (ρ) = <strong>{mut.data.spearman.toFixed(3)}</strong></p>
          <p>Regressão: y = {mut.data.regression.slope.toFixed(3)}x + {mut.data.regression.intercept.toFixed(3)} (R² = {mut.data.regression.r2.toFixed(3)})</p>
        </ResultBox>
      )}
    </div>
  );
}

function ConfidenceIntervalCalc() {
  const [metric, setMetric] = useState("goals_total");
  const [confidence, setConfidence] = useState(0.95);
  const [method, setMethod] = useState<"normal" | "bootstrap">("normal");
  const mut = useConfidenceInterval();
  return (
    <div>
      <div className="grid grid-cols-3 gap-3">
        <MetricSelect label="Métrica" value={metric} onChange={setMetric} />
        <div>
          <label className={classeLabel}>Confiança</label>
          <select className={classeInput} value={confidence} onChange={(e) => setConfidence(Number(e.target.value))}>
            <option value={0.9}>90%</option>
            <option value={0.95}>95%</option>
            <option value={0.99}>99%</option>
          </select>
        </div>
        <div>
          <label className={classeLabel}>Método</label>
          <select className={classeInput} value={method} onChange={(e) => setMethod(e.target.value as "normal" | "bootstrap")}>
            <option value="normal">Normal</option>
            <option value="bootstrap">Bootstrap</option>
          </select>
        </div>
      </div>
      <button onClick={() => mut.mutate({ filters: {}, metric_key: metric, confidence, method })} className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700">
        Calcular
      </button>
      {mut.data && (
        <ResultBox>
          <p>n = {mut.data.n}, média = {mut.data.mean.toFixed(3)}</p>
          <p>IC {(confidence * 100).toFixed(0)}%: [{mut.data.lower.toFixed(3)}, {mut.data.upper.toFixed(3)}] (margem ±{mut.data.margin_of_error.toFixed(3)})</p>
        </ResultBox>
      )}
    </div>
  );
}

function TTestCalc() {
  const [metric, setMetric] = useState("goals_total");
  const [competitionA, setCompetitionA] = useState("");
  const [competitionB, setCompetitionB] = useState("");
  const mut = useTTest();
  return (
    <div>
      <div className="grid grid-cols-3 gap-3">
        <MetricSelect label="Métrica" value={metric} onChange={setMetric} />
        <div>
          <label className={classeLabel}>Competição A (grupo 1)</label>
          <input className={classeInput} value={competitionA} onChange={(e) => setCompetitionA(e.target.value)} placeholder="Nome exato" />
        </div>
        <div>
          <label className={classeLabel}>Competição B (grupo 2)</label>
          <input className={classeInput} value={competitionB} onChange={(e) => setCompetitionB(e.target.value)} placeholder="Nome exato" />
        </div>
      </div>
      <button
        onClick={() => mut.mutate({ metric_key: metric, filters_a: { competition: competitionA }, filters_b: { competition: competitionB } })}
        className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700"
      >
        Calcular
      </button>
      {mut.data && (
        <ResultBox>
          <p>n₁={mut.data.n_a}, n₂={mut.data.n_b} — diferença de médias = {mut.data.mean_diff.toFixed(3)}</p>
          <p>t = {mut.data.t.toFixed(3)}, df ≈ {mut.data.df.toFixed(1)}, p-valor (aproximado) ≈ {mut.data.p_value_approx.toFixed(4)}</p>
        </ResultBox>
      )}
    </div>
  );
}

function ChiSquareCalc() {
  const [observed, setObserved] = useState("10,15,8,12");
  const mut = useChiSquare();
  return (
    <div>
      <label className={classeLabel}>Frequências observadas (separadas por vírgula)</label>
      <input className={classeInput} value={observed} onChange={(e) => setObserved(e.target.value)} />
      <button
        onClick={() => mut.mutate({ observed: observed.split(",").map((v) => Number(v.trim())).filter((v) => !Number.isNaN(v)) })}
        className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700"
      >
        Calcular
      </button>
      {mut.data && (
        <ResultBox>
          <p>χ² = {mut.data.chi_square.toFixed(3)}, df = {mut.data.df}</p>
          <p className="mt-1 text-xs text-stone-400">Compare com uma tabela de qui-quadrado para o p-valor — este endpoint devolve a estatística crua de propósito.</p>
        </ResultBox>
      )}
    </div>
  );
}

function AnovaCalc() {
  const [metric, setMetric] = useState("goals_total");
  const [competitions, setCompetitions] = useState("");
  const mut = useAnova();
  return (
    <div>
      <div className="grid grid-cols-2 gap-3">
        <MetricSelect label="Métrica" value={metric} onChange={setMetric} />
        <div>
          <label className={classeLabel}>Competições a comparar (separadas por vírgula)</label>
          <input className={classeInput} value={competitions} onChange={(e) => setCompetitions(e.target.value)} placeholder="Comp A, Comp B, Comp C" />
        </div>
      </div>
      <button
        onClick={() => mut.mutate({
          metric_key: metric,
          groups: competitions.split(",").map((c) => c.trim()).filter(Boolean).map((c) => ({ label: c, filters: { competition: c } })),
        })}
        className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700"
      >
        Calcular
      </button>
      {mut.data && (
        <ResultBox>
          <p>Grupos: {mut.data.groups.map((g) => `${g.label} (n=${g.n})`).join(", ")}</p>
          <p>F = {mut.data.f_statistic.toFixed(3)}, df entre = {mut.data.df_between}, df dentro = {mut.data.df_within}</p>
        </ResultBox>
      )}
    </div>
  );
}

function MonteCarloCalc() {
  const [avgHome, setAvgHome] = useState(1.5);
  const [avgAway, setAvgAway] = useState(1.1);
  const mut = useMonteCarlo();
  return (
    <div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className={classeLabel}>Média de gols — mandante</label>
          <input type="number" step="0.1" className={classeInput} value={avgHome} onChange={(e) => setAvgHome(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Média de gols — visitante</label>
          <input type="number" step="0.1" className={classeInput} value={avgAway} onChange={(e) => setAvgAway(Number(e.target.value))} />
        </div>
      </div>
      <button onClick={() => mut.mutate({ avg_home_goals: avgHome, avg_away_goals: avgAway })} className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold uppercase text-paper hover:bg-stone-700">
        Simular (10.000 iterações)
      </button>
      {mut.data && (
        <ResultBox>
          <p>Casa {mut.data.home_win_pct.toFixed(1)}% · Empate {mut.data.draw_pct.toFixed(1)}% · Fora {mut.data.away_win_pct.toFixed(1)}%</p>
          <p>Média de gols totais: {mut.data.avg_total_goals.toFixed(2)} · Over 2.5: {mut.data.over25_pct.toFixed(1)}% · Ambos marcam: {mut.data.btts_pct.toFixed(1)}%</p>
        </ResultBox>
      )}
    </div>
  );
}

const COMPONENTS: Record<Calculadora, React.ComponentType> = {
  correlacao: CorrelationCalc, intervalo: ConfidenceIntervalCalc, "t-test": TTestCalc,
  "qui-quadrado": ChiSquareCalc, anova: AnovaCalc, "monte-carlo": MonteCarloCalc,
};

export function StatsToolkitTab() {
  const [ativa, setAtiva] = useState<Calculadora>("correlacao");
  const Componente = COMPONENTS[ativa];

  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-1 border-b border-stone-200">
        {CALCULADORAS.map((c) => (
          <button
            key={c}
            onClick={() => setAtiva(c)}
            className={`px-3 py-2 text-xs font-semibold uppercase ${ativa === c ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700"}`}
          >
            {LABELS[c]}
          </button>
        ))}
      </div>
      <div className="border border-stone-200 bg-paper p-4">
        <Componente />
      </div>
    </div>
  );
}
