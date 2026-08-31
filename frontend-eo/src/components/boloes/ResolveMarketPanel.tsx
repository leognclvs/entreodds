import { useState } from "react";

import { useResolveBolaoMarket } from "@/hooks/useBoloes";
import type { BolaoMatch } from "@/types/boloes";

/**
 * Painel staff (dentro de `BolaoPage.tsx`, mesmo padrão de `PullMatchesPanel`)
 * pra resolver os mercados de UMA partida do bolão de uma vez — staff
 * escolhe o mercado e o resultado real (ou anula), e TODOS os palpites
 * pendentes daquele mercado são resolvidos numa tacada só (ver
 * `apps.boloes.services.resolve_bolao_market`). Sem isso, a única forma de
 * resolver seria um por um via `BolaoPredictionViewSet.resolver`, impraticável
 * com muitos participantes.
 */
export function ResolveMarketPanel({ match }: { match: BolaoMatch }) {
  const resolver = useResolveBolaoMarket(match.bolao);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const mercados = new Map<string, { market_name: string; outcomes: string[] }>();
  for (const odd of match.odds) {
    if (!mercados.has(odd.market_id_legado)) mercados.set(odd.market_id_legado, { market_name: odd.market_name, outcomes: [] });
    mercados.get(odd.market_id_legado)!.outcomes.push(odd.outcome_label);
  }

  async function resolverMercado(marketId: string, outcomeLabel: string | null) {
    setMensagem(null);
    const resultado = await resolver.mutateAsync({ matchId: match.id, marketId, winningOutcomeLabel: outcomeLabel });
    setMensagem(
      outcomeLabel
        ? `${resultado.resolvidos} palpite(s) resolvido(s) — vencedor: "${outcomeLabel}".`
        : `${resultado.resolvidos} palpite(s) anulado(s) (fichas devolvidas).`,
    );
  }

  if (mercados.size === 0) return null;

  return (
    <div className="mt-3 border border-amber-200 bg-amber-50/50 p-3">
      <p className="mb-2 text-[10px] font-bold tracking-wider text-amber-700 uppercase">Resolver mercados (staff)</p>
      <div className="space-y-2">
        {Array.from(mercados.entries()).map(([marketId, { market_name, outcomes }]) => (
          <div key={marketId} className="flex flex-wrap items-center gap-2">
            <span className="w-40 shrink-0 text-xs font-semibold text-stone-700">{market_name}</span>
            {outcomes.map((outcome) => (
              <button
                key={outcome}
                onClick={() => resolverMercado(marketId, outcome)}
                disabled={resolver.isPending}
                className="border border-stone-300 bg-white px-2 py-1 text-[11px] font-semibold text-stone-700 hover:border-emerald-500 hover:text-emerald-700 disabled:opacity-50"
              >
                {outcome}
              </button>
            ))}
            <button
              onClick={() => resolverMercado(marketId, null)}
              disabled={resolver.isPending}
              className="border border-stone-300 bg-white px-2 py-1 text-[11px] font-semibold text-stone-500 hover:border-red-400 hover:text-red-600 disabled:opacity-50"
            >
              Anular
            </button>
          </div>
        ))}
      </div>
      {mensagem && <p className="mt-2 text-xs text-emerald-700">{mensagem}</p>}
    </div>
  );
}
