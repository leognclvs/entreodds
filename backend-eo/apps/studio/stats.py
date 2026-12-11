"""Estatística pura (sem dependências) usada pelas análises do Studio. Veja docs/CALCULOS.md, seção 9."""
import math

# t de Student, quantil 0,975 (bicaudal 95%), df = 1..30 (tabela padrão).
_T975 = (12.7062, 4.3027, 3.1824, 2.7764, 2.5706, 2.4469, 2.3646, 2.3060, 2.2622, 2.2281, 2.2010, 2.1788, 2.1604, 2.1448, 2.1314,
         2.1199, 2.1098, 2.1009, 2.0930, 2.0860, 2.0796, 2.0739, 2.0687, 2.0639, 2.0595, 2.0555, 2.0518, 2.0484, 2.0452, 2.0423)
_Z975 = 1.959963984540054


def t975(df):
    """Quantil 0,975 da t de Student: tabela até 30 graus de liberdade; acima, expansão de Cornish-Fisher (erro < 1e-4)."""
    if df < 1:
        raise ValueError('graus de liberdade inválidos')
    if df <= 30:
        return _T975[int(df) - 1]
    z = _Z975
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


class Welford:
    """Média e soma dos quadrados dos desvios em uma passada (n, média, M2)."""
    __slots__ = ('n', 'mean', 'm2')

    def __init__(self, n=0, mean=0.0, m2=0.0):
        self.n, self.mean, self.m2 = n, mean, m2

    def add(self, x):
        self.n += 1
        d = x - self.mean
        self.mean += d / self.n
        self.m2 += d * (x - self.mean)

    def sd(self):
        """Desvio-padrão amostral (n − 1); None com menos de 2 observações."""
        return math.sqrt(max(self.m2, 0.0) / (self.n - 1)) if self.n > 1 else None


def mean(values):
    return sum(values) / len(values)


def sample_sd(values):
    """Desvio-padrão amostral: √(Σ(x − μ)² / (N − 1)); None com menos de 2 valores."""
    if len(values) < 2:
        return None
    mu = mean(values)
    return math.sqrt(sum((x - mu) ** 2 for x in values) / (len(values) - 1))


def z_score(x, mu, sd):
    """(x − μ) / σ; None quando σ é 0 ou desconhecido."""
    return None if not sd else (x - mu) / sd


def percentile_mid_rank(x, values):
    """Percentil por posto médio: 100 · (#{v < x} + 0,5 · #{v = x}) / N. `values` inclui o próprio x."""
    eps = 1e-9
    less = sum(1 for v in values if v < x - eps)
    equal = sum(1 for v in values if abs(v - x) <= eps)
    return 100.0 * (less + 0.5 * equal) / len(values)


def ci95_mean(mu, sd, n):
    """Intervalo de 95% da média: μ ± t(0,975; n−1) · s/√n. None com n < 2 ou sd desconhecido."""
    if n < 2 or sd is None:
        return None
    half = t975(n - 1) * sd / math.sqrt(n)
    return mu - half, mu + half


# ── Correlação (docs/CALCULOS.md, 9.3) ─────────────────────────────────────────────────────────────────────────────
def pearson(xs, ys):
    """r de Pearson. None se uma das séries é constante (σ = 0) ou n < 2."""
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 1e-12 or syy <= 1e-12:
        return None
    r = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)
    return max(-1.0, min(1.0, r))


def mid_ranks(values):
    """Postos de 1 a n; empates recebem o posto médio."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(values[order[j + 1]] - values[order[i]]) <= 1e-9:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs, ys):
    """ρ de Spearman = Pearson dos postos médios."""
    return pearson(mid_ranks(xs), mid_ranks(ys))


def fisher_ci(r, n, spearman_se=False):
    """IC95% de Fisher: tanh(atanh(r) ± 1,96·EP), EP = 1/√(n−3) (Pearson) ou √(1,06/(n−3)) (Spearman). Vale com n ≥ 10.
    Com |r| = 1 o intervalo degenera em [r, r]."""
    if r is None or n < 4:
        return None
    if abs(r) >= 1 - 1e-12:
        return r, r
    se = math.sqrt((1.06 if spearman_se else 1.0) / (n - 3))
    z = math.atanh(r)
    return math.tanh(z - _Z975 * se), math.tanh(z + _Z975 * se)


def fit_line(xs, ys):
    """Reta de mínimos quadrados y = a + b·x. None se x é constante."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-12:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - b * mx, b
