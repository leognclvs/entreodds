"""
Protocolo walk-forward da v1: refit DIÁRIO (nos dias com jogos) e seleção de hiperparâmetros por VALIDAÇÃO TEMPORAL ANINHADA.

Para prever os jogos do dia R, o modelo é ajustado só com jogos de início anterior a R − 3 h (resultados já conhecidos).
Blocos externos (avaliação de desenvolvimento) e janelas internas de seleção:
    O1 = [2025-08-01, 2026-02-01)   hiperparâmetros escolhidos em [2025-02-01, 2025-08-01)
    O2 = [2026-02-01, 2026-07-01)   hiperparâmetros escolhidos em O1
    O3 = [2026-07-01, 2026-10-05)   hiperparâmetros escolhidos em O2
Assim os hiperparâmetros de cada bloco usam SÓ dados anteriores ao bloco, e nada olha o conjunto lacrado (>= 2026-10-05).
Critério de escolha: log loss do PLACAR EXATO (probabilidade que o modelo dá ao placar que ocorreu), média nos jogos da janela.
"""
from __future__ import annotations

import itertools
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metricas as M  # noqa: E402
import v1_modelo as m1  # noqa: E402

ATRASO_TREINO_DIAS = 3 / 24  # só entram no treino jogos iniciados >= 3 h antes do início do dia R (resultado já conhecido)

BLOCOS = {
    "O1": ("2025-08-01", "2026-02-01", ("2025-02-01", "2025-08-01")),
    "O2": ("2026-02-01", "2026-07-01", ("2025-08-01", "2026-02-01")),
    "O3": ("2026-07-01", "2026-10-05", ("2026-02-01", "2026-07-01")),
}

#: Grade de hiperparâmetros (288 pontos). Degraus largos escolhidos por mim; não são "ótimos conhecidos".
#: A PRIMEIRA grade (72 pontos: λγ 3/10/30, λω 30/300/1e5, α 1/0,5) escolheu valores NA BORDA (λγ=3, λω=30, α=0,5), sinal de grade
#: estreita; ela foi ampliada usando só dados de desenvolvimento (a primeira rodada está em resultados/etapa_v1/grade_inicial_estreita/).
#: λγ: força; λω: abertura (1e5 = total praticamente fixo no nível da liga); meia-vida em dias; α: mistura com xG (1 = só gols; 0 = só xG quando existe);
#: κ: peso da temporada anterior (1 = só decaimento; 0,4 = pesa 40%).
GRADE = [dict(lam_gamma=g, lam_omega=o, meia_vida=h, alfa_xg=a, kappa=k)
         for g, o, h, a, k in itertools.product((0.7, 1.5, 3.0, 6.0), (10.0, 30.0, 300.0, 1e5), (180.0, 540.0, 1500.0), (0.5, 0.25, 0.0), (1.0, 0.4))]


def dia(t: float) -> float:
    return float(np.floor(t))


def indices_janela(d: m1.DadosV1, ini: str, fim: str) -> np.ndarray:
    epoch = np.datetime64("1970-01-01")
    a = (np.datetime64(ini) - epoch) / np.timedelta64(1, "D")
    b = (np.datetime64(fim) - epoch) / np.timedelta64(1, "D")
    return np.where((d.t >= a) & (d.t < b))[0]


def rodar_janela(d: m1.DadosV1, hp: m1.HP, idx: np.ndarray, max_iter: int = 40) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """λ (casa, fora) e nº mínimo de jogos de treino dos dois times, para as partidas `idx`, com refit diário."""
    lh = np.full(len(idx), np.nan)
    la = np.full(len(idx), np.nan)
    ng = np.zeros(len(idx), int)
    dias = np.floor(d.t[idx])
    x = None
    for R in np.unique(dias):
        n_tr = int(np.searchsorted(d.t, R - ATRASO_TREINO_DIAS, side="left"))
        if n_tr < 50:
            continue
        x = m1.ajustar(d, hp, n_tr, R, x0=x, max_iter=max_iter if x is not None else 80)
        sel = np.where(dias == R)[0]
        a, b = m1.prever_lambdas(d, hp, x, idx[sel])
        lh[sel], la[sel] = a, b
        ng[sel] = m1.contagem_jogos(d, n_tr, idx[sel])
    return lh, la, ng


def perda_placar(lh: np.ndarray, la: np.ndarray, gh: np.ndarray, ga: np.ndarray) -> np.ndarray:
    m = m1.distribuicao_placar(np.nan_to_num(lh, nan=1.3), np.nan_to_num(la, nan=1.1))
    h, a = gh.astype(int), ga.astype(int)
    ok = (h <= 10) & (a <= 10)
    p = np.zeros(len(h))
    i = np.where(ok)[0]
    p[i] = m[i, h[i], a[i]]
    return M.logloss_prob_alvo(p)


def escolher_hp(d: m1.DadosV1, ini: str, fim: str, grade=GRADE, base: m1.HP = m1.HP(), verbose=True) -> tuple[dict, list]:
    """Avalia cada ponto da grade na janela [ini, fim) (walk-forward, só passado) e devolve o melhor e todos os scores."""
    idx = indices_janela(d, ini, fim)
    scores = []
    t0 = time.time()
    for k, g in enumerate(grade):
        hp = replace(base, **g)
        lh, la, _ = rodar_janela(d, hp, idx, max_iter=25)
        ok = ~np.isnan(lh)
        scores.append((float(perda_placar(lh[ok], la[ok], d.gh[idx][ok], d.ga[idx][ok]).mean()), g))
        if verbose and (k + 1) % 12 == 0:
            print(f"    grade {k+1}/{len(grade)} [{time.time()-t0:.0f}s]", flush=True)
    melhor = min(scores, key=lambda s: s[0])
    return melhor[1], scores


def rodar_janela_simples(d: m1.DadosV1, hp: m1.HP, idx: np.ndarray, descanso: bool = False, max_iter: int = 40, centrado: bool = False,
                        mando_copas: bool = False) -> dict:
    """
    VERSÃO SIMPLES congelada (R3): mando global; ligas com rating por time DENTRO da competição; copas e mistos com rating
    compartilhado entre competições. Dois ajustes por dia (um de cada tipo de chave), cada partida usa o do seu tipo.
    Devolve λ (casa, fora), ρ de Dixon-Coles (estimado no ajuste das ligas), nº de jogos de cada time e o coeficiente de descanso β.
    """
    hp_sep = replace(hp, compartilhado=False, lam_eta=1e7, usa_descanso=descanso, descanso_centrado=centrado)
    # mando_copas=True (variante exploratória): copas e mistos usam mando POR COMPETIÇÃO (λη do bloco); ligas seguem com mando global
    hp_shr = replace(hp, compartilhado=True, lam_eta=(hp.lam_eta if mando_copas else 1e7), usa_descanso=descanso, descanso_centrado=centrado)
    n = len(idx)
    out = {"lh": np.full(n, np.nan), "la": np.full(n, np.nan), "rho": np.full(n, np.nan), "beta": np.full(n, np.nan),
           "n_casa": np.zeros(n, int), "n_fora": np.zeros(n, int)}
    dias = np.floor(d.t[idx])
    usa_shr = d.tipo[idx] != "liga"
    xs = xh = None
    for R in np.unique(dias):
        n_tr = int(np.searchsorted(d.t, R - ATRASO_TREINO_DIAS, side="left"))
        if n_tr < 50:
            continue
        mi = max_iter if xs is not None else 80
        xs = m1.ajustar(d, hp_sep, n_tr, R, x0=xs, max_iter=mi)
        xh = m1.ajustar(d, hp_shr, n_tr, R, x0=xh, max_iter=mi)
        sel = np.where(dias == R)[0]
        a_s, b_s = m1.prever_lambdas(d, hp_sep, xs, idx[sel])
        a_h, b_h = m1.prever_lambdas(d, hp_shr, xh, idx[sel])
        u = usa_shr[sel]
        out["lh"][sel], out["la"][sel] = np.where(u, a_h, a_s), np.where(u, b_h, b_s)
        out["rho"][sel] = m1.estimar_rho(d, hp_sep, xs, n_tr, R)
        out["beta"][sel] = xs[-1]
        out["n_casa"][sel], out["n_fora"][sel] = m1.contagem_por_time(d, n_tr, idx[sel])
    return out
