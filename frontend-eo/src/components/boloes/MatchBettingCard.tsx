import { useState } from "react";

import type { BolaoMatch, BolaoPrediction } from "@/types/boloes";

interface Props {
  match: BolaoMatch;
  meusPalpites: BolaoPrediction[];
  fichasDisponiveis: number;
  podeApostar: boolean;
  aoApostar: (marketId: string, outcomeLabel: string, fichas: number) => void;
  apostando: boolean;
}

/** Um card de partida do bolão: probabilidades agrupadas por mercado, com formulário de aposta por mercado (uma aposta por mercado, já feita = mostra o palpite em vez do formulário). */
export function MatchBettingCard({ match, meusPalpites, fichasDisponiveis, podeApostar, aoApostar, apostando }: Props) {
  const [mercadoSelecionado, setMercadoSelecionado] = useState<{ marketId: string; outcome: string } | null>(null);
  const [fichas, setFichas] = useState(50);

  const mercados = new Map<string, { nome: string; outcomes: typeof match.odds }>();
  for (const odd of match.odds) {
    if (!mercados.has(odd.market_id_legado)) mercados.set(odd.market_id_legado, { nome: odd.market_name, outcomes: [] });
    mercados.get(odd.market_id_legado)!.outcomes.push(odd);
  }

  function jaApostei(marketId: string) {
    return meusPalpites.find((p) => p.market_id_legado === marketId);
  }

  function confirmar() {
    if (!mercadoSelecionado) return;
    aoApostar(mercadoSelecionado.marketId, mercadoSelecionado.outcome, fichas);
    setMercadoSelecionado(null);
  }

  return (
    <div className="border border-stone-200 p-4">
      <div className="mb-3 flex items-center justify-between text-sm">
        <span className="font-semibold text-stone-900">
          {match.home_team} <span className="text-stone-400">x</span> {match.away_team}
        </span>
        <span className="text-xs text-stone-400">{new Date(match.match_date).toLocaleString("pt-BR")}</span>
      </div>

      <div className="space-y-3">
        {[...mercados.entries()].map(([marketId, { nome, outcomes }]) => {
          const palpite = jaApostei(marketId);
          return (
            <div key={marketId}>
              <p className="mb-1.5 text-[10px] font-bold tracking-widest text-stone-400 uppercase">{nome}</p>
              {palpite ? (
                <div className="flex items-center justify-between border border-stone-100 bg-stone-50 px-3 py-2 text-xs">
                  <span className="text-stone-600">
                    Você apostou <strong className="text-stone-900">{palpite.fichas_wager} fichas</strong> em{" "}
                    <strong className="text-stone-900">{palpite.outcome_label}</strong>
                  </span>
                  <span className="font-mono text-stone-400">chance {(100 / Number(palpite.odds_at_time)).toFixed(0)}%</span>
                </div>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {outcomes.map((o) => (
                    <button
                      key={o.id}
                      disabled={!podeApostar}
                      onClick={() => setMercadoSelecionado({ marketId, outcome: o.outcome_label })}
                      className={`border px-2.5 py-1.5 text-xs disabled:cursor-not-allowed disabled:opacity-40 ${
                        mercadoSelecionado?.marketId === marketId && mercadoSelecionado.outcome === o.outcome_label
                          ? "border-stone-900 bg-stone-900 text-paper"
                          : "border-stone-300 text-stone-700 hover:border-stone-900"
                      }`}
                    >
                      {o.outcome_label} <span className="font-mono">{(100 / Number(o.odds)).toFixed(0)}%</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {mercadoSelecionado && (
        <div className="mt-3 flex items-center gap-2 border-t border-stone-200 pt-3">
          <input
            type="number"
            min={1}
            max={fichasDisponiveis}
            value={fichas}
            onChange={(e) => setFichas(Number(e.target.value))}
            className="w-24 border border-stone-300 bg-paper px-2 py-1.5 text-sm focus:border-stone-900 focus:outline-none"
          />
          <span className="text-xs text-stone-400">fichas (saldo: {fichasDisponiveis})</span>
          <button
            onClick={confirmar}
            disabled={apostando || fichas < 1 || fichas > fichasDisponiveis}
            className="ml-auto bg-stone-900 px-3 py-1.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {apostando ? "Enviando..." : "Confirmar Palpite"}
          </button>
        </div>
      )}
    </div>
  );
}
