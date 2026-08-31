import { Check, TrendingDown, TrendingUp, Minus, X } from "lucide-react";

import type { TeamInsight } from "@/types/catalog";

const TENDENCIA: Record<TeamInsight["tendencia"], { label: string; icon: typeof TrendingUp; className: string }> = {
  subindo: { label: "Em alta", icon: TrendingUp, className: "text-emerald-700 bg-emerald-50" },
  estavel: { label: "Estável", icon: Minus, className: "text-stone-600 bg-stone-100" },
  caindo: { label: "Em baixa", icon: TrendingDown, className: "text-red-700 bg-red-50" },
};

/**
 * "Análise Automática" — leitura heurística determinística do desempenho
 * do time (ver `apps.catalog.standings.generate_team_insight`). NÃO é uma
 * previsão do motor de IA (`apps.predictions`), é só uma leitura de
 * limiares sobre os números da tabela — por isso o rótulo deixa isso
 * explícito, para não confundir o usuário com o motor de previsão de
 * verdade.
 */
export function TeamInsightCard({ insight }: { insight: TeamInsight }) {
  const tendencia = TENDENCIA[insight.tendencia];
  const TendenciaIcon = tendencia.icon;

  return (
    <div className="border border-stone-200 bg-stone-50 p-5">
      <div className="mb-3 flex items-center justify-between">
        <h4 className="font-serif text-lg font-bold text-stone-900">Análise Automática</h4>
        <span className={`flex items-center gap-1 px-2 py-0.5 text-xs font-semibold ${tendencia.className}`}>
          <TendenciaIcon className="h-3.5 w-3.5" />
          {tendencia.label}
        </span>
      </div>

      <p className="text-sm text-stone-600">{insight.resumo}</p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <p className="mb-2 text-xs font-semibold tracking-wider text-stone-500 uppercase">Pontos Fortes</p>
          {insight.pontos_fortes.length === 0 && <p className="text-xs text-stone-400">Nada de destaque ainda.</p>}
          <ul className="space-y-1">
            {insight.pontos_fortes.map((p) => (
              <li key={p} className="flex items-start gap-1.5 text-sm text-stone-700">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                {p}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="mb-2 text-xs font-semibold tracking-wider text-stone-500 uppercase">Fragilidades</p>
          {insight.fragilidades.length === 0 && <p className="text-xs text-stone-400">Nenhuma fragilidade evidente.</p>}
          <ul className="space-y-1">
            {insight.fragilidades.map((f) => (
              <li key={f} className="flex items-start gap-1.5 text-sm text-stone-700">
                <X className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-500" />
                {f}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <p className="mt-4 text-xs text-stone-400">
        Gerado automaticamente em {new Date(insight.gerado_em).toLocaleDateString("pt-BR")} — leitura estatística, não é uma previsão do motor de IA.
      </p>
    </div>
  );
}
