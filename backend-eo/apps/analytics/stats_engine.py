"""
Motor de estatística PURO (nenhuma query, só matemática sobre listas de
números) — tradução direta e fiel de `src/services/analyticsStats.ts` do
projeto original. Usado pela Central de Análises (Construtor de Consultas e
aba de Ferramentas Estatísticas).

Decisões de fidelidade deliberadas, preservadas do original mesmo sendo
estatisticamente "não-padrão" (documentado lá, replicado aqui de propósito
— mudar mudaria os números que o admin já está acostumado a ver):

- Variância/desvio padrão são POPULACIONAIS (divisor N, não N-1) — inclusive
  dentro do IC de média e do teste t. `statistics.pvariance` do Python já é
  exatamente isso.
- Teste t de Welch aproxima o p-valor via distribuição NORMAL (não a
  distribuição t de Student real) — o comentário original chama isso
  explicitamente de aproximado.
- Qui-quadrado e ANOVA devolvem a estatística crua + graus de liberdade,
  SEM p-valor — comparação com tabela fica a cargo de quem lê.
- Regressão logística foi deixada de fora no original; não existe aqui.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _variance(values: list[float]) -> float:
    if not values:
        return 0.0
    m = _mean(values)
    return sum((v - m) ** 2 for v in values) / len(values)


def _std_dev(values: list[float]) -> float:
    return math.sqrt(_variance(values))


def pearson_correlation(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    x, y = xs[:n], ys[:n]
    mx, my = _mean(x), _mean(y)
    num = dx = dy = 0.0
    for i in range(n):
        a, b = x[i] - mx, y[i] - my
        num += a * b
        dx += a * a
        dy += b * b
    denom = math.sqrt(dx * dy)
    return 0.0 if denom == 0 else num / denom


def _rank(values: list[float]) -> list[float]:
    """Rank médio (1-based) com empates resolvidos pela média das posições empatadas — mesmo tratamento do Spearman original."""
    ordenado = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(ordenado):
        j = i
        while j + 1 < len(ordenado) and values[ordenado[j + 1]] == values[ordenado[i]]:
            j += 1
        rank_medio = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[ordenado[k]] = rank_medio
        i = j + 1
    return ranks


def spearman_correlation(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    return pearson_correlation(_rank(xs[:n]), _rank(ys[:n]))


@dataclass
class LinearRegressionResult:
    slope: float
    intercept: float
    r2: float


def linear_regression(xs: list[float], ys: list[float]) -> LinearRegressionResult:
    n = min(len(xs), len(ys))
    if n < 2:
        return LinearRegressionResult(0.0, 0.0, 0.0)
    x, y = xs[:n], ys[:n]
    mx, my = _mean(x), _mean(y)
    num = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    den = sum((v - mx) ** 2 for v in x)
    slope = 0.0 if den == 0 else num / den
    intercept = my - slope * mx
    r2 = pearson_correlation(x, y) ** 2
    return LinearRegressionResult(slope, intercept, r2)


def moving_average(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    for i in range(len(values)):
        if i < window - 1:
            out.append(None)
        else:
            out.append(_mean(values[i - window + 1 : i + 1]))
    return out


def two_tailed_p_value_from_z(z: float) -> float:
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


_Z_BY_CONFIDENCE = {0.9: 1.645, 0.95: 1.96, 0.99: 2.576}


@dataclass
class ConfidenceInterval:
    mean: float
    margin_of_error: float
    lower: float
    upper: float


def confidence_interval_mean(values: list[float], confidence: float = 0.95) -> ConfidenceInterval:
    n = len(values)
    m = _mean(values)
    if n == 0:
        return ConfidenceInterval(0.0, 0.0, 0.0, 0.0)
    se = _std_dev(values) / math.sqrt(n)
    margem = _Z_BY_CONFIDENCE.get(confidence, 1.96) * se
    return ConfidenceInterval(m, margem, m - margem, m + margem)


def bootstrap_mean_ci(values: list[float], iterations: int = 2000, confidence: float = 0.95) -> ConfidenceInterval:
    if not values:
        return ConfidenceInterval(0.0, 0.0, 0.0, 0.0)
    n = len(values)
    medias = []
    for _ in range(iterations):
        amostra = [values[random.randrange(n)] for _ in range(n)]
        medias.append(_mean(amostra))
    medias.sort()
    alpha = (1 - confidence) / 2
    lower_idx = max(0, math.floor(alpha * iterations))
    upper_idx = min(iterations - 1, math.ceil((1 - alpha) * iterations) - 1)
    m = _mean(values)
    return ConfidenceInterval(
        mean=m,
        margin_of_error=(medias[upper_idx] - medias[lower_idx]) / 2,
        lower=medias[lower_idx],
        upper=medias[upper_idx],
    )


@dataclass
class TTestResult:
    t: float
    df: float
    mean_diff: float
    p_value_approx: float


def t_test_two_sample(a: list[float], b: list[float]) -> TTestResult:
    """Welch's t-test com variância POPULACIONAL (não amostral) — desvio deliberado do padrão, replicado do original."""
    if len(a) < 2 or len(b) < 2:
        return TTestResult(0.0, 0.0, 0.0, 1.0)
    ma, mb = _mean(a), _mean(b)
    va, vb = _variance(a), _variance(b)
    na, nb = len(a), len(b)
    se_sq = va / na + vb / nb
    se = math.sqrt(se_sq)
    t = 0.0 if se == 0 else (ma - mb) / se
    if se_sq == 0:
        df = na + nb - 2
    else:
        df = se_sq**2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    return TTestResult(t=t, df=df, mean_diff=ma - mb, p_value_approx=two_tailed_p_value_from_z(t))


@dataclass
class ChiSquareResult:
    chi_square: float
    df: int


def chi_square_goodness_of_fit(observed: list[float], expected: list[float] | None = None) -> ChiSquareResult:
    total = sum(observed)
    exp = expected if expected is not None else [total / len(observed)] * len(observed)
    qui = sum((observed[i] - exp[i]) ** 2 / exp[i] for i in range(len(observed)) if exp[i] > 0)
    return ChiSquareResult(chi_square=qui, df=max(0, len(observed) - 1))


@dataclass
class AnovaResult:
    f_statistic: float
    df_between: int
    df_within: int


def one_way_anova(groups: list[list[float]]) -> AnovaResult:
    nao_vazios = [g for g in groups if g]
    todos = [v for g in nao_vazios for v in g]
    if len(nao_vazios) < 2 or not todos:
        return AnovaResult(0.0, 0, 0)
    media_geral = _mean(todos)
    k = len(nao_vazios)
    n_total = len(todos)
    ss_between = ss_within = 0.0
    for g in nao_vazios:
        gm = _mean(g)
        ss_between += len(g) * (gm - media_geral) ** 2
        ss_within += sum((v - gm) ** 2 for v in g)
    df_between = k - 1
    df_within = n_total - k
    ms_between = ss_between / df_between if df_between > 0 else 0.0
    ms_within = ss_within / df_within if df_within > 0 else 0.0
    f_stat = 0.0 if ms_within == 0 else ms_between / ms_within
    return AnovaResult(f_statistic=f_stat, df_between=df_between, df_within=df_within)


def _poisson_sample(lambda_: float) -> int:
    """Algoritmo de Knuth para amostrar de uma Poisson(λ) via uniformes."""
    l = math.exp(-lambda_)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= random.random()
        if p <= l:
            break
    return k - 1


@dataclass
class MonteCarloResult:
    home_win_pct: float
    draw_pct: float
    away_win_pct: float
    avg_total_goals: float
    over25_pct: float
    btts_pct: float


def run_monte_carlo_from_averages(avg_home_goals: float, avg_away_goals: float, iterations: int = 10000) -> MonteCarloResult:
    lambda_home = max(0.05, avg_home_goals)
    lambda_away = max(0.05, avg_away_goals)
    home_wins = draws = away_wins = over25 = btts = 0
    total_goals = 0
    for _ in range(iterations):
        h = _poisson_sample(lambda_home)
        a = _poisson_sample(lambda_away)
        if h > a:
            home_wins += 1
        elif h == a:
            draws += 1
        else:
            away_wins += 1
        total_goals += h + a
        if h + a > 2.5:
            over25 += 1
        if h > 0 and a > 0:
            btts += 1
    return MonteCarloResult(
        home_win_pct=home_wins / iterations * 100,
        draw_pct=draws / iterations * 100,
        away_win_pct=away_wins / iterations * 100,
        avg_total_goals=total_goals / iterations,
        over25_pct=over25 / iterations * 100,
        btts_pct=btts / iterations * 100,
    )


# ─── Estatística descritiva (de analyticsService.ts, mas mora aqui por ser pura) ──


def _percentile(sorted_values: list[float], p: float) -> float:
    n = len(sorted_values)
    if n == 0:
        return 0.0
    if n == 1:
        return sorted_values[0]
    idx = (p / 100) * (n - 1)
    lower = math.floor(idx)
    upper = math.ceil(idx)
    if lower == upper:
        return sorted_values[int(idx)]
    fraction = idx - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction


@dataclass
class DescriptiveStats:
    count: int
    sum: float
    mean: float
    median: float
    mode: float | None
    min: float
    max: float
    variance: float
    std_dev: float
    coefficient_of_variation: float | None
    p25: float
    p75: float
    p90: float


def compute_descriptive_stats(values: list[float]) -> DescriptiveStats:
    if not values:
        return DescriptiveStats(0, 0, 0, 0, None, 0, 0, 0, 0, None, 0, 0, 0)
    ordenado = sorted(values)
    contagem: dict[float, int] = {}
    for v in values:
        contagem[v] = contagem.get(v, 0) + 1
    moda_valor, moda_contagem = max(contagem.items(), key=lambda kv: kv[1])
    m = _mean(values)
    var = _variance(values)
    sd = math.sqrt(var)
    return DescriptiveStats(
        count=len(values),
        sum=sum(values),
        mean=m,
        median=_percentile(ordenado, 50),
        mode=moda_valor if moda_contagem > 1 else None,
        min=ordenado[0],
        max=ordenado[-1],
        variance=var,
        std_dev=sd,
        coefficient_of_variation=(sd / abs(m)) if m != 0 else None,
        p25=_percentile(ordenado, 25),
        p75=_percentile(ordenado, 75),
        p90=_percentile(ordenado, 90),
    )
