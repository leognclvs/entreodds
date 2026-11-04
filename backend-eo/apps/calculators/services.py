"""
Camada de serviço do app `calculators`: regras de negócio em torno de
`PublicPrediction`, réplica das funções SQL `place_public_prediction` e
`resolve_public_prediction` do projeto original.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.product_features import legacy_games_only

from .formulas import calcular_fracao_kelly
from .models import PublicPrediction, ResultadoAposta, SimulatedBet
from .signals import public_prediction_placed, public_prediction_resolved


@transaction.atomic
@legacy_games_only
def place_public_prediction(
    *, user, sm_fixture_id: str, home_team_name: str, away_team_name: str, match_date: datetime,
    competition: str, market_id_legado: str, outcome_label: str,
    odds: Decimal, fair_odds: Decimal | None = None, stake_units: Decimal = Decimal("1"),
) -> PublicPrediction:
    """
    Cria um palpite público a partir de uma seleção mostrada na aba
    Previsões da página de uma partida do catálogo, aplicando as
    mesmas validações do RPC original:

    - a partida precisa ainda não ter começado (`match_date` no futuro) —
      não faz sentido "palpitar" sobre um jogo que já está rolando ou já
      acabou;
    - a odd precisa ser >= 1.01 (odd exatamente 1.00 não tem risco nem
      retorno, não é uma aposta de verdade);
    - `stake_units` precisa estar entre 1 e 10 (a escala de confiança usada
      pelo ranking, não dinheiro real).

    Ao final, dispara o sinal `public_prediction_placed` — outros apps
    (`apps.social`, para dar XP ao usuário) reagem a esse sinal sem que este
    módulo precise saber que eles existem (ver docstring de `signals.py`).
    """
    if match_date <= timezone.now():
        raise ValidationError("Só é possível palpitar em partidas que ainda não começaram.")
    if odds < Decimal("1.01"):
        raise ValidationError("A odd mínima para um palpite público é 1.01.")
    if not (Decimal("1") <= stake_units <= Decimal("10")):
        raise ValidationError("stake_units precisa estar entre 1 e 10.")

    prediction = PublicPrediction.objects.create(
        user=user,
        sm_fixture_id=sm_fixture_id,
        home_team_name=home_team_name,
        away_team_name=away_team_name,
        match_date=match_date,
        market_id_legado=market_id_legado,
        outcome_label=outcome_label,
        odds=odds,
        fair_odds=fair_odds,
        stake_units=stake_units,
        competition=competition,
    )

    public_prediction_placed.send(sender=PublicPrediction, prediction=prediction)
    return prediction


@transaction.atomic
@legacy_games_only
def resolve_public_prediction(*, prediction: PublicPrediction, status: str) -> PublicPrediction:
    """
    Resolve um palpite público (marca como ganho/perdido/anulado) e calcula
    o lucro em unidades.

    Fórmula do lucro (mesma lógica de qualquer aposta de odd decimal — ver
    `apps.calculators.formulas.calcular_ev` para o raciocínio completo):

    - `ganhou`:  profit_units = stake_units × (odds − 1)
    - `perdeu`:  profit_units = −stake_units
    - `anulada`: profit_units = 0  (stake devolvida, nem ganha nem perde)

    Réplica de `resolve_public_prediction()`: no original, só admin/sistema
    podiam chamar essa função (nunca o próprio usuário — evita o óbvio
    conflito de interesse de "marcar o próprio palpite como ganho"). A view
    que expõe este serviço (ver `views.py`) reforça isso exigindo
    `IsStaffOnly`.
    """
    if status not in (ResultadoAposta.GANHOU, ResultadoAposta.PERDEU, ResultadoAposta.ANULADA):
        raise ValidationError("status precisa ser 'ganhou', 'perdeu' ou 'anulada'.")

    if status == ResultadoAposta.GANHOU:
        profit_units = prediction.stake_units * (prediction.odds - 1)
    elif status == ResultadoAposta.PERDEU:
        profit_units = -prediction.stake_units
    else:
        profit_units = Decimal("0")

    prediction.status = status
    prediction.profit_units = profit_units
    prediction.resolved_at = timezone.now()
    prediction.save(update_fields=["status", "profit_units", "resolved_at"])

    public_prediction_resolved.send(sender=PublicPrediction, prediction=prediction)
    return prediction


# ═══════════════════════════════════════════════════════════════════════════
# Backtest — tradução de `src/services/backtestService.ts`. Reprocessa
# apostas JÁ simuladas e resolvidas (`SimulatedBet`) aplicando um método de
# stake diferente do que foi usado na criação de cada uma, respondendo
# "e se eu tivesse apostado assim desde o início" — não cria/consulta
# nenhuma tabela nova.
# ═══════════════════════════════════════════════════════════════════════════

_KELLY_FACTOR_BY_MODE = {"kelly": Decimal("1"), "kelly_meio": Decimal("0.5"), "kelly_quarto": Decimal("0.25")}


@dataclass
class BacktestPoint:
    index: int
    label: str
    stake: Decimal
    profit: Decimal
    bankroll: Decimal


@dataclass
class BacktestResult:
    points: list[BacktestPoint]
    final_bankroll: Decimal
    total_profit: Decimal
    total_staked: Decimal
    roi: Decimal
    yield_pct: Decimal
    max_drawdown: Decimal
    longest_win_streak: int
    longest_loss_streak: int
    bets_included: int
    bets_excluded: int


@legacy_games_only
def run_backtest(
    bets: Iterable[SimulatedBet], *, initial_bankroll: Decimal, stake_mode: str, fixed_stake_units: Decimal,
) -> BacktestResult:
    """
    `stake_mode`: `'fixa'` (sempre `fixed_stake_units`) ou
    `'kelly'`/`'kelly_meio'`/`'kelly_quarto'` (fração de Kelly do bankroll
    CORRENTE — recalculada a cada aposta, não do bankroll inicial). Apostas
    sem `combined_probability` (não dá pra calcular Kelly) ou com stake
    resultante <= 0 são contabilizadas em `bets_excluded`, não entram na
    curva.
    """
    resolvidas = sorted((b for b in bets if b.result != ResultadoAposta.PENDENTE), key=lambda b: b.created_at)

    bankroll = initial_bankroll
    peak = bankroll
    max_drawdown = Decimal(0)
    total_staked = total_profit = Decimal(0)
    win_streak = loss_streak = longest_win_streak = longest_loss_streak = 0
    bets_excluded = 0
    points: list[BacktestPoint] = []

    for bet in resolvidas:
        if stake_mode == "fixa":
            stake = fixed_stake_units
        else:
            if bet.combined_probability is None:
                bets_excluded += 1
                continue
            kelly = calcular_fracao_kelly(float(bet.combined_probability), float(bet.combined_odds))
            stake = kelly * _KELLY_FACTOR_BY_MODE.get(stake_mode, Decimal(0)) * bankroll
            if stake <= 0:
                bets_excluded += 1
                continue

        if bet.result == ResultadoAposta.GANHOU:
            profit = stake * bet.combined_odds - stake
        elif bet.result == ResultadoAposta.PERDEU:
            profit = -stake
        else:  # anulada — stake entra em total_staked, mas sem lucro/prejuízo
            profit = Decimal(0)

        bankroll += profit
        total_staked += stake
        total_profit += profit

        if profit > 0:
            win_streak += 1
            loss_streak = 0
            longest_win_streak = max(longest_win_streak, win_streak)
        elif profit < 0:
            loss_streak += 1
            win_streak = 0
            longest_loss_streak = max(longest_loss_streak, loss_streak)

        peak = max(peak, bankroll)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - bankroll) / peak)

        points.append(BacktestPoint(
            index=len(points) + 1, label=bet.label or f"Aposta #{len(points) + 1}",
            stake=stake, profit=profit, bankroll=bankroll,
        ))

    roi = (total_profit / total_staked) if total_staked > 0 else Decimal(0)

    return BacktestResult(
        points=points, final_bankroll=bankroll, total_profit=total_profit, total_staked=total_staked,
        roi=roi, yield_pct=roi, max_drawdown=max_drawdown,
        longest_win_streak=longest_win_streak, longest_loss_streak=longest_loss_streak,
        bets_included=len(points), bets_excluded=bets_excluded,
    )
