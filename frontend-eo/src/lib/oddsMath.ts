/**
 * Espelha `apps.calculators.formulas` (`odd_para_probabilidade_implicita`,
 * `calcular_ev`, `calcular_fracao_kelly`) — mesmas fórmulas, em JS, só para
 * o formulário do painel administrativo recalcular os números ao digitar
 * (sem round-trip ao backend a cada tecla). O valor SALVO ainda é o que o
 * admin vê na tela — nenhum cálculo aqui é definitivo, é só uma sugestão
 * que a pessoa pode sobrescrever antes de enviar.
 *
 * Probabilidades aqui são sempre fração 0–1 (não 0–100) — convertidas para
 * porcentagem só na borda (`aoMudarOddOuProbEstimada`, no formulário).
 */

/** `probabilidade_implicita = 1 / odd`. */
function oddParaProbabilidadeImplicita(odd: number): number {
  return odd <= 1 ? 1 : 1 / odd;
}

/** `EV = p × (odd − 1) − (1 − p)`. */
function calcularEv(probabilidadeJusta: number, odd: number): number {
  return probabilidadeJusta * (odd - 1) - (1 - probabilidadeJusta);
}

/** `f* = (odd × p − 1) / (odd − 1)`, limitado a [0, 1] — aqui devolvida como METADE do Kelly cheio (prática comum para reduzir volatilidade, ver docstring de `calcular_fracao_kelly`). */
function meioKelly(probabilidadeJusta: number, odd: number): number {
  if (odd <= 1) return 0;
  const fracao = (odd * probabilidadeJusta - 1) / (odd - 1);
  return Math.max(0, Math.min(1, fracao)) * 0.5;
}

/**
 * Recalcula prob. implícita, EV e uma sugestão de % de banca (meio-Kelly) a
 * partir da odd oferecida e da probabilidade estimada pela análise — usado
 * pelo formulário sempre que um dos dois campos muda.
 */
export function recalcularMetricasDeOdd(odd: number, probabilidadeEstimadaPct: number) {
  const probEstimada = probabilidadeEstimadaPct / 100;
  const impliedProbability = oddParaProbabilidadeImplicita(odd) * 100;
  const ev = calcularEv(probEstimada, odd) * 100;
  const bankrollSugerido = meioKelly(probEstimada, odd) * 100;
  return { impliedProbability, ev, bankrollSugerido };
}
