import { ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import { useState } from "react";

import { MARKET_CATEGORY_LABEL, type Market, type MarketCategory, type MatchPrediction } from "@/types/predictions";

function OutcomeRow({ outcome, favorito }: { outcome: Market["outcomes"][number]; favorito: boolean }) {
  const pct = outcome.probability * 100;
  return (
    <div className="py-1.5">
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className={favorito ? "font-bold text-stone-900" : "text-stone-600"}>{outcome.label}</span>
        <span className="flex items-center gap-2 font-mono text-stone-500">
          <span>{pct.toFixed(1)}%</span>
          <span className="text-stone-400">odd {outcome.fair_odd}</span>
        </span>
      </div>
      <div className="h-1 w-full overflow-hidden bg-stone-100">
        <div className={favorito ? "h-full bg-stone-900" : "h-full bg-stone-300"} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function MarketCard({ market }: { market: Market }) {
  const maiorProbabilidade = Math.max(...market.outcomes.map((o) => o.probability));
  return (
    <div className="border border-stone-200 p-3">
      <p className="mb-2 text-xs font-bold text-stone-900">{market.name}</p>
      <div className="divide-y divide-stone-50">
        {market.outcomes.map((o) => (
          <OutcomeRow key={o.label} outcome={o} favorito={o.probability === maiorProbabilidade} />
        ))}
      </div>
    </div>
  );
}

function CategoryGroup({ categoria, markets, defaultOpen }: { categoria: MarketCategory; markets: Market[]; defaultOpen: boolean }) {
  const [aberto, setAberto] = useState(defaultOpen);
  return (
    <div className="mb-3 border border-stone-200 bg-white">
      <button
        onClick={() => setAberto((v) => !v)}
        className="flex w-full items-center gap-2 px-4 py-3 text-left hover:bg-stone-50"
      >
        {aberto ? <ChevronDown size={15} className="text-stone-400" /> : <ChevronRight size={15} className="text-stone-400" />}
        <h4 className="font-serif font-bold text-stone-900">{MARKET_CATEGORY_LABEL[categoria]}</h4>
        <span className="ml-auto text-[10px] tracking-wider text-stone-400 uppercase">{markets.length} mercados</span>
      </button>
      {aberto && (
        <div className="grid gap-3 px-4 pb-4 sm:grid-cols-2">
          {markets.map((m) => (
            <MarketCard key={m.id} market={m} />
          ))}
        </div>
      )}
    </div>
  );
}

const ORDEM_CATEGORIAS: MarketCategory[] = ["resultado", "gols", "individuais", "handicap", "tempos", "especiais", "combinados"];

/** Aba "Previsões": mercados gerados pelo motor de previsão (`apps.predictions.engine`) a partir do histórico real dos dois times — probabilidade + odd justa de cada resultado possível, agrupados por categoria. Puramente estatístico (Poisson + força de time), não é garantia de resultado — aviso deixado explícito abaixo. */
export function MatchPredictionsPanel({ prediction }: { prediction: MatchPrediction }) {
  const porCategoria = new Map<MarketCategory, Market[]>();
  for (const m of prediction.markets) {
    if (!porCategoria.has(m.category)) porCategoria.set(m.category, []);
    porCategoria.get(m.category)!.push(m);
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-center gap-8 border border-stone-200 py-5">
        <div className="text-center">
          <p className="text-xs font-bold text-stone-900">{prediction.home_team}</p>
          <p className="font-mono text-2xl font-black text-stone-900">{prediction.lambda_home.toFixed(2)}</p>
          <p className="text-[10px] tracking-wider text-stone-400 uppercase">Gols Esperados</p>
        </div>
        <Sparkles className="h-5 w-5 text-stone-300" />
        <div className="text-center">
          <p className="text-xs font-bold text-stone-900">{prediction.away_team}</p>
          <p className="font-mono text-2xl font-black text-stone-900">{prediction.lambda_away.toFixed(2)}</p>
          <p className="text-[10px] tracking-wider text-stone-400 uppercase">Gols Esperados</p>
        </div>
      </div>

      <p className="mb-4 text-center text-xs text-stone-400">
        {prediction.matches_used.home > 0 || prediction.matches_used.away > 0
          ? `Baseado em ${prediction.matches_used.home} partidas de ${prediction.home_team} e ${prediction.matches_used.away} de ${prediction.away_team}. Leitura estatística (modelo de Poisson), não é garantia de resultado.`
          : "Probabilidades calculadas pela SportMonks. Leitura estatística, não é garantia de resultado."}
      </p>

      {ORDEM_CATEGORIAS.filter((c) => porCategoria.has(c)).map((categoria, i) => (
        <CategoryGroup key={categoria} categoria={categoria} markets={porCategoria.get(categoria)!} defaultOpen={i === 0} />
      ))}
    </div>
  );
}
