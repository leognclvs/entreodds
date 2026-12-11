"""
Métricas de qualidade de previsões probabilísticas (Brier, log loss, RPS), calibração e incerteza.

Tudo aqui é matemática pura sobre arrays numpy (sem banco, sem Django), para ser fácil de testar.
Convenção: MENOR é melhor em Brier, log loss e RPS.

Glossário rápido (a explicação completa para leigos fica em docs/BACKTEST.md):
  * Brier  — erro quadrático médio da probabilidade. Em 1X2 soma-se o erro das 3 classes.
  * Log loss — penaliza muito prever "quase impossível" algo que acontece. = -ln(p dada ao que ocorreu).
  * RPS (ranked probability score) — como o Brier, mas respeita a ORDEM Casa < Empate < Fora:
    errar por "casa" quando deu "fora" dói mais que errar por "empate".
  * Calibração — entre os jogos em que se previu ~70%, o evento deveria ocorrer em ~70%.
"""
from __future__ import annotations

import math
import zlib

import numpy as np

#: Piso das probabilidades dentro do log (evita -ln(0) = infinito). 1e-12 é um valor "técnico":
#: só afeta previsões praticamente impossíveis (ex.: placar exato com mais de 10 gols).
EPS_LOG = 1e-12

#: Resamples do bootstrap. 2000 é o padrão usual para IC de 95% (erro de MC do limite ~ 1% do IC).
N_BOOTSTRAP = 2000

#: Semente-base; cada grupo deriva a sua (semente + crc32 do nome), para o resultado de um grupo
#: não depender da ordem em que os outros grupos foram processados.
SEMENTE_BASE = 20261124


# ───────────────────────── perdas por partida ─────────────────────────

def brier_1x2(prob: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Brier por partida em 1X2. `prob` (n×3: casa, empate, fora), `y` em {0,1,2}. Intervalo [0, 2]."""
    alvo = np.zeros_like(prob)
    alvo[np.arange(len(y)), y] = 1.0
    return ((prob - alvo) ** 2).sum(axis=1)


def logloss_1x2(prob: np.ndarray, y: np.ndarray) -> np.ndarray:
    """-ln(probabilidade dada ao resultado que ocorreu)."""
    return -np.log(np.clip(prob[np.arange(len(y)), y], EPS_LOG, 1.0))


def rps_1x2(prob: np.ndarray, y: np.ndarray) -> np.ndarray:
    """
    RPS para 3 classes ordenadas: ((F1 - O1)^2 + (F2 - O2)^2) / 2, onde F e O são as acumuladas
    prevista e observada (Casa; Casa+Empate). Intervalo [0, 1].
    """
    f1 = prob[:, 0]
    f2 = prob[:, 0] + prob[:, 1]
    o1 = (y == 0).astype(float)
    o2 = (y <= 1).astype(float)
    return ((f1 - o1) ** 2 + (f2 - o2) ** 2) / 2.0


def acerto_1x2(prob: np.ndarray, y: np.ndarray) -> np.ndarray:
    """1 se o resultado de maior probabilidade ocorreu (empate de probabilidade: vale o 1º índice)."""
    return (prob.argmax(axis=1) == y).astype(float)


def brier_bin(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return (p - y) ** 2


def logloss_bin(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.clip(p, EPS_LOG, 1 - EPS_LOG)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def acerto_bin(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """1 se o lado com mais de 50% de chance foi o que ocorreu (p exatamente 0,5 conta como 'não')."""
    return ((p > 0.5).astype(float) == y).astype(float)


def logloss_prob_alvo(p_alvo: np.ndarray) -> np.ndarray:
    """Log loss quando já temos a probabilidade atribuída ao que ocorreu (placar exato)."""
    return -np.log(np.clip(p_alvo, EPS_LOG, 1.0))


# ───────────────────────── incerteza ─────────────────────────

def wilson(sucessos: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """
    Intervalo de Wilson para uma proporção (melhor que o 'normal' quando n é pequeno ou p perto de 0/1).
        centro = (p + z²/2n) / (1 + z²/n),   meia-largura = z·sqrt(p(1-p)/n + z²/4n²) / (1 + z²/n)
    Devolve (nan, nan) se n = 0.
    """
    if n <= 0:
        return (float("nan"), float("nan"))
    p = sucessos / n
    z2 = z * z
    denom = 1 + z2 / n
    centro = (p + z2 / (2 * n)) / denom
    meia = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom
    return (max(0.0, centro - meia), min(1.0, centro + meia))


def rng_do_grupo(nome: str) -> np.random.Generator:
    """Gerador determinístico por grupo (reprodutível, independente da ordem de execução)."""
    return np.random.default_rng(SEMENTE_BASE + zlib.crc32(nome.encode("utf-8")))


def indices_bootstrap(n: int, rng: np.random.Generator, b: int = N_BOOTSTRAP) -> np.ndarray:
    """Matriz (b × n) de índices sorteados com reposição (reamostragem de PARTIDAS)."""
    return rng.integers(0, n, size=(b, n), dtype=np.int32)


def medias_bootstrap(vetor: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """b médias do `vetor` reamostrado pelos índices `idx` (mesmos índices => comparações PAREADAS)."""
    return vetor[idx].mean(axis=1)


def resumo_ic(vetor: np.ndarray, idx: np.ndarray, nivel: float = 0.95) -> dict:
    """Média e intervalo percentil do bootstrap para um vetor de perdas por partida."""
    medias = medias_bootstrap(vetor, idx)
    alfa = (1 - nivel) / 2
    return {"media": float(vetor.mean()), "ic_baixo": float(np.quantile(medias, alfa)), "ic_alto": float(np.quantile(medias, 1 - alfa))}


def resumo_diferenca(vetor_a: np.ndarray, vetor_b: np.ndarray, idx: np.ndarray, nivel: float = 0.95) -> dict:
    """
    Diferença PAREADA média (a - b) com IC de bootstrap. Como menor é melhor, valor NEGATIVO com IC
    inteiro abaixo de zero => 'a' é melhor que 'b' com evidência; IC que contém 0 => sem evidência.
    """
    return resumo_ic(vetor_a - vetor_b, idx, nivel)


# ───────────────────────── calibração ─────────────────────────

def curva_calibracao(p: np.ndarray, y: np.ndarray, n_faixas: int = 10) -> list[dict]:
    """
    Agrupa as previsões em faixas de probabilidade (0-10%, 10-20%, ...) e compara a probabilidade
    média prevista com a frequência observada. Faixa com poucos casos tem IC de Wilson largo.
    """
    bordas = np.linspace(0.0, 1.0, n_faixas + 1)
    # np.digitize com a última borda inclusiva: p == 1.0 cai na última faixa
    faixa = np.clip(np.digitize(p, bordas[1:-1], right=False), 0, n_faixas - 1)
    saida = []
    for f in range(n_faixas):
        mascara = faixa == f
        n = int(mascara.sum())
        if n == 0:
            saida.append({"faixa": f, "de": bordas[f], "ate": bordas[f + 1], "n": 0, "prob_media": float("nan"),
                          "freq_observada": float("nan"), "wilson_baixo": float("nan"), "wilson_alto": float("nan")})
            continue
        obs = float(y[mascara].sum())
        lo, hi = wilson(obs, n)
        saida.append({"faixa": f, "de": bordas[f], "ate": bordas[f + 1], "n": n, "prob_media": float(p[mascara].mean()),
                      "freq_observada": obs / n, "wilson_baixo": lo, "wilson_alto": hi})
    return saida


def erro_calibracao_esperado(p: np.ndarray, y: np.ndarray, n_faixas: int = 10) -> float:
    """ECE = soma sobre as faixas de (n_faixa/n) * |frequência observada - probabilidade média|."""
    if len(p) == 0:
        return float("nan")
    return float(sum(f["n"] / len(p) * abs(f["freq_observada"] - f["prob_media"]) for f in curva_calibracao(p, y, n_faixas) if f["n"] > 0))


# ───────────────────────── publicação por tamanho de amostra ─────────────────────────

#: Regra de publicação (escolha desta etapa, sujeita à sua aprovação; ver RELATORIO_ETAPA_A.md):
#:   n >= 300 -> "publicável"; 100 <= n < 300 -> "indicativo"; n < 100 -> "amostra insuficiente".
#: Motivo: com n = 100 a meia-largura de IC 95% para uma taxa perto de 50% é ~ ±10 p.p.; com 300, ~ ±5,7 p.p.
N_PUBLICAVEL = 300
N_INDICATIVO = 100


def classe_amostra(n: int) -> str:
    if n >= N_PUBLICAVEL:
        return "publicavel"
    if n >= N_INDICATIVO:
        return "indicativo"
    return "amostra_insuficiente"
