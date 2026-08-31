import { ChevronDown, ChevronUp, TrendingUp } from "lucide-react";
import { useState } from "react";

import type { BettingOpportunity } from "@/types/odds";

const STATUS_LABEL: Record<BettingOpportunity["status"], string> = {
  pending: "Pendente",
  active: "Ativa",
  won: "Acertou",
  lost: "Errou",
  void: "Anulada",
};

const STATUS_CLASSES: Record<BettingOpportunity["status"], string> = {
  pending: "bg-stone-100 text-stone-600",
  active: "bg-blue-100 text-blue-800",
  won: "bg-emerald-100 text-emerald-800",
  lost: "bg-red-100 text-red-800",
  void: "bg-amber-100 text-amber-800",
};

/** Um card de oportunidade de valor: par de times, aposta sugerida, grade de 5 métricas (odd/probabilidades/EV/% banca) e análise opcional, colapsável. Réplica de design do site anterior (mesma estrutura), sem copiar nenhum dado. */
export function OddsCard({ opportunity: opp }: { opportunity: BettingOpportunity }) {
  const [analiseAberta, setAnaliseAberta] = useState(false);

  const odds = Number(opp.odds);
  const probImplicita = Number(opp.implied_probability);
  const probEstimada = Number(opp.estimated_probability);
  const ev = Number(opp.ev);
  const bankrollPct = Number(opp.bankroll_pct);

  return (
    <div className="border border-stone-300 transition-colors hover:border-stone-500">
      <div className="p-4">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-[10px] font-semibold tracking-widest text-stone-400 uppercase">{opp.competition || "—"}</span>
          <span className={`px-2 py-0.5 text-[10px] font-bold tracking-wider uppercase ${STATUS_CLASSES[opp.status]}`}>
            {STATUS_LABEL[opp.status]}
          </span>
        </div>

        <h4 className="mb-0.5 font-serif text-base leading-snug font-bold text-stone-900">
          {opp.home_team} vs {opp.away_team}
        </h4>
        {opp.match_date && (
          <p className="mb-2 text-[11px] text-stone-400">
            {new Date(opp.match_date).toLocaleDateString("pt-BR", {
              weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
            })}
          </p>
        )}

        <div className="mb-3 flex items-center justify-between gap-2 border-b border-stone-100 pb-3">
          <p className="text-sm font-semibold text-stone-700">{opp.bet_label}</p>
          {opp.bookmaker && (
            <span className="shrink-0 border border-stone-200 bg-stone-50 px-1.5 py-0.5 text-[10px] font-bold tracking-wider text-stone-400 uppercase">
              {opp.bookmaker}
            </span>
          )}
        </div>

        <div className="mb-3 grid grid-cols-5 gap-1">
          {[
            { label: "Odd", value: odds.toFixed(2) },
            { label: "Prob. Imp.", value: `${probImplicita.toFixed(1)}%` },
            { label: "Prob. Est.", value: `${probEstimada.toFixed(1)}%` },
            { label: "EV", value: `${ev > 0 ? "+" : ""}${ev.toFixed(1)}%`, colorido: true },
            { label: "% Banca", value: `${bankrollPct.toFixed(1)}%` },
          ].map((item) => (
            <div key={item.label} className="border border-stone-100 p-1.5 text-center">
              <p className="mb-0.5 text-[9px] leading-tight tracking-wider text-stone-400 uppercase">{item.label}</p>
              <p className={`font-mono text-xs leading-tight font-bold ${item.colorido ? (ev >= 0 ? "text-emerald-700" : "text-red-700") : "text-stone-900"}`}>
                {item.value}
              </p>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1 text-emerald-700">
            <TrendingUp size={13} />
            <span className="text-xs font-semibold">Oportunidade de valor</span>
          </div>
          {opp.analysis_text && (
            <button
              onClick={() => setAnaliseAberta((v) => !v)}
              className="flex items-center gap-1 text-[11px] font-semibold text-stone-500 hover:text-stone-900"
            >
              {analiseAberta ? (
                <>
                  <ChevronUp size={12} /> Fechar análise
                </>
              ) : (
                <>
                  <ChevronDown size={12} /> Ver análise
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {analiseAberta && opp.analysis_text && (
        <div className="border-t border-stone-200 bg-stone-50 px-4 py-3">
          <p className="mb-1.5 text-[10px] font-bold tracking-wider text-stone-400 uppercase">Análise</p>
          <p className="text-sm leading-relaxed whitespace-pre-wrap text-stone-700">{opp.analysis_text}</p>
        </div>
      )}
    </div>
  );
}
