"""
Recalibração de probabilidades por mercado (etapa c), sempre ONLINE e só com o passado.

Métodos (decisão R2 do usuário: poucos parâmetros; isotônica só com amostra grande):
  * Platt   (2 parâmetros):  p' = σ(a·logit(p) + b)
  * Beta    (3 parâmetros):  p' = σ(a·ln p − b·ln(1 − p) + c)     (Kull et al., 2017)
  * Isotônica (sem forma fixa, ajusta uma escada crescente por PAV): só usada com >= N_MIN_ISO previsões no treino.
Todos ajustados por regressão logística (Newton/IRLS) com um ridge mínimo para estabilidade.

Aplicação online (`aplicar_online`): as previsões ficam em ordem de data; a cada `REFIT_DIAS` dias o calibrador é reajustado
com as previsões FORA DA AMOSTRA já feitas cujo resultado é conhecido (data <= data do jogo − 1 dia). Se o treino for menor
que o mínimo do método, o calibrador fica "inativo" e a probabilidade passa sem alteração (identidade).
O calibrador é único para todas as competições (a amostra por competição seria pequena demais).
"""
from __future__ import annotations

import numpy as np

EPS = 1e-4  # probabilidades são limitadas a [EPS, 1−EPS] dentro dos logs (evita ±infinito)
#: Mínimo de previsões de treino por método. Platt/Beta: valores razoáveis para 2–3 parâmetros (chute, não otimizado).
#: Isotônica: 1.500, definido pelo usuário (R2).
N_MIN = {"platt": 300, "beta": 500, "iso": 1500}
REFIT_DIAS = 7
ATRASO = np.timedelta64(1, "D")


def _logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def _sig(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def _logistica(X: np.ndarray, y: np.ndarray, l2: float = 1e-3, iters: int = 40) -> np.ndarray:
    """Regressão logística por Newton (IRLS) com ridge `l2` em todos os coeficientes."""
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = _sig(X @ w)
        g = X.T @ (p - y) + l2 * w
        H = (X.T * (p * (1 - p))) @ X + l2 * np.eye(len(w))
        passo = np.linalg.solve(H, g)
        w -= passo
        if np.max(np.abs(passo)) < 1e-8:
            break
    return w


def _x_platt(p):
    return np.column_stack([_logit(p), np.ones(len(p))])


def _x_beta(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.column_stack([np.log(p), -np.log(1 - p), np.ones(len(p))])


def _pav(y: np.ndarray) -> np.ndarray:
    """Regressão isotônica (algoritmo PAV): devolve a sequência não decrescente que melhor ajusta y (já ordenado por p)."""
    n = len(y)
    val, peso, fim = [], [], []
    for i in range(n):
        val.append(float(y[i]))
        peso.append(1.0)
        fim.append(i)
        while len(val) > 1 and val[-2] > val[-1]:
            v = (val[-2] * peso[-2] + val[-1] * peso[-1]) / (peso[-2] + peso[-1])
            pe = peso[-2] + peso[-1]
            val[-2:], peso[-2:], fim[-2:] = [v], [pe], [fim[-1]]
    saida = np.empty(n)
    ini = 0
    for v, f in zip(val, fim):
        saida[ini:f + 1] = v
        ini = f + 1
    return saida


def ajustar(metodo: str, p: np.ndarray, y: np.ndarray):
    if metodo == "platt":
        return _logistica(_x_platt(p), y)
    if metodo == "beta":
        return _logistica(_x_beta(p), y)
    if metodo == "iso":
        o = np.argsort(p, kind="stable")
        return np.asarray(p)[o], _pav(np.asarray(y, float)[o])
    raise ValueError(metodo)


def aplicar(metodo: str, par, p: np.ndarray) -> np.ndarray:
    if metodo == "platt":
        return np.clip(_sig(_x_platt(p) @ par), EPS, 1 - EPS)
    if metodo == "beta":
        return np.clip(_sig(_x_beta(p) @ par), EPS, 1 - EPS)
    xs, ys = par
    pos = np.clip(np.searchsorted(xs, p, side="right") - 1, 0, len(xs) - 1)
    return np.clip(ys[pos], EPS, 1 - EPS)


def aplicar_online(datas: np.ndarray, p: np.ndarray, y: np.ndarray, metodo: str) -> tuple[np.ndarray, np.ndarray]:
    """
    Recalibra `p` em ordem de data usando só previsões passadas com resultado conhecido.
    datas: datetime64 ordenado crescente; p: probabilidades; y: desfechos 0/1.
    Devolve (p_calibrado, ativo) onde `ativo` marca as linhas em que o calibrador existia (treino >= mínimo).
    """
    n = len(p)
    out = p.copy()
    ativo = np.zeros(n, bool)
    if n == 0:
        return out, ativo
    marcos = np.arange(datas[0], datas[-1] + np.timedelta64(REFIT_DIAS, "D"), np.timedelta64(REFIT_DIAS, "D"))
    for k, m in enumerate(marcos):
        seg = np.where((datas >= m) & (datas < m + np.timedelta64(REFIT_DIAS, "D")))[0]
        if len(seg) == 0:
            continue
        treino = np.where(datas <= m - ATRASO)[0]
        if len(treino) < N_MIN[metodo]:
            continue
        par = ajustar(metodo, p[treino], y[treino])
        out[seg] = aplicar(metodo, par, p[seg])
        ativo[seg] = True
    return out, ativo


def recalibrar_1x2_online(datas: np.ndarray, P: np.ndarray, y1: np.ndarray, metodo: str) -> tuple[np.ndarray, np.ndarray]:
    """1X2: recalibra cada resultado "um contra o resto" e renormaliza para somar 1."""
    novo = np.zeros_like(P)
    ativo = np.zeros(len(P), bool)
    for k in range(3):
        novo[:, k], a = aplicar_online(datas, P[:, k], (y1 == k).astype(float), metodo)
        ativo |= a
    s = novo.sum(axis=1, keepdims=True)
    return np.where(s > 0, novo / s, P), ativo
