import type { SimulationResult, StrategyMethod } from "@/types/tools";

/**
 * Motor do Simulador de Estratégias — roda inteiramente no CLIENTE (o
 * backend só guarda o `result_summary` já pronto, ver docstring de
 * `apps.calculators.models.StrategySimulation`). Só cobre `source:
 * "win_probability"` (uma probabilidade de vitória fixa, informada à mão):
 * `source: "real_matches"` exigiria cruzar odds históricas reais com
 * resultados reais de partidas — sem essa base de dados montada ainda,
 * fica como extensão futura.
 *
 * Cada aposta usa a MESMA odd (`minOdds`) e a MESMA probabilidade de
 * vitória (`winProbability`) — é uma simulação de Monte Carlo de "o que
 * aconteceria se eu apostasse repetidamente nessas condições", não um
 * backtest de apostas específicas.
 *
 * Interpretação de `stakeValue` conforme `method` (documentada aqui porque
 * o backend só diz "depende do método" no help_text):
 * - `fixed`: valor em moeda, apostado igual em toda aposta (limitado ao
 *   saldo disponível).
 * - `percentage`: % do saldo ATUAL (recalculado a cada aposta).
 * - `kelly`: fração do Kelly INTEGRAL a aplicar (1.0 = Kelly cheio, 0.5 =
 *   meio-Kelly) — não é moeda nem %.
 * - `martingale`: valor-base em moeda; dobra após cada derrota, volta à
 *   base após uma vitória (Martingale clássico).
 */
export function simularEstrategia(params: {
  method: StrategyMethod;
  initialBankroll: number;
  stakeValue: number;
  minOdds: number;
  numBets: number;
  winProbability: number;
}): SimulationResult {
  const { method, initialBankroll, stakeValue, minOdds, numBets, winProbability } = params;

  let bankroll = initialBankroll;
  let pico = initialBankroll;
  let maiorQueda = 0;
  let sequenciaDerrotas = 0;
  let maiorSequenciaDerrotas = 0;
  let vitorias = 0;
  let derrotas = 0;
  let stakeMartingale = stakeValue;
  const curva: number[] = [initialBankroll];
  let quebrou = false;

  const fracaoKelly = Math.max(0, Math.min(1, (minOdds * winProbability - 1) / (minOdds - 1))) * stakeValue;

  for (let i = 0; i < numBets; i++) {
    if (bankroll <= 0) {
      quebrou = true;
      break;
    }

    let stake: number;
    if (method === "fixed") stake = stakeValue;
    else if (method === "percentage") stake = bankroll * (stakeValue / 100);
    else if (method === "kelly") stake = bankroll * fracaoKelly;
    else stake = stakeMartingale; // martingale

    stake = Math.min(stake, bankroll);
    if (stake <= 0) {
      quebrou = true;
      break;
    }

    const ganhou = Math.random() < winProbability;
    if (ganhou) {
      bankroll += stake * (minOdds - 1);
      vitorias++;
      sequenciaDerrotas = 0;
      if (method === "martingale") stakeMartingale = stakeValue;
    } else {
      bankroll -= stake;
      derrotas++;
      sequenciaDerrotas++;
      maiorSequenciaDerrotas = Math.max(maiorSequenciaDerrotas, sequenciaDerrotas);
      if (method === "martingale") stakeMartingale *= 2;
    }

    curva.push(bankroll);
    pico = Math.max(pico, bankroll);
    if (pico > 0) maiorQueda = Math.max(maiorQueda, ((pico - bankroll) / pico) * 100);
  }

  return {
    final_bankroll: Math.round(bankroll * 100) / 100,
    roi_pct: Math.round(((bankroll - initialBankroll) / initialBankroll) * 10000) / 100,
    wins: vitorias,
    losses: derrotas,
    max_drawdown_pct: Math.round(maiorQueda * 100) / 100,
    longest_losing_streak: maiorSequenciaDerrotas,
    bankroll_curve: curva,
    busted: quebrou,
  };
}
