"""
Etapa (d) — modelos de contagem para escanteios e cartões amarelos (DESENVOLVIMENTO, sem confirmação).

Tudo é walk-forward SEM vazamento: o modelo usado para prever um jogo é ajustado só com jogos de data
estritamente anterior à data de reajuste D (reajuste semanal; todo jogo em [D, D+7) usa o ajuste de D).

Família de modelos (regressão de contagem com ridge, mesma ideia da v1 mas por CONTAGEM de cada lado):
    log λ_casa = μ0 + ν_c + (h0 + η_c) + a_atacante + d_defensor + r_arbitro
    log λ_fora = μ0 + ν_c            + a_atacante + d_defensor + r_arbitro
  ν_c/η_c: nível e mando da competição (encolhidos para o global); a: tendência PRÓPRIA do time (quantos
  escanteios/cartões ele produz); d: tendência do OPONENTE (quantos faz o rival produzir); r: árbitro (cartões).
  Observações ponderadas por 0,5^(dias/meia-vida). Cada parâmetro opcional só existe se a variante o usa
  (nunca "travado" por penalidade gigante — lição da etapa (c)).
Distribuição: Binomial Negativa (média m, tamanho k: var = m + m²/k); k por momentos nos dados de treino
  (k = ∞ => Poisson). O total é NB(λ_casa + λ_fora, k_total).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from v1_modelo import lbfgs  # noqa: E402  (L-BFGS próprio, sem scipy)

DIA_S = 86400.0
EPS = 1e-12
K_POISSON = np.inf
#: limites de k (tamanho da NB): 1/k <= 0,005 => Poisson; 1/k máximo 2 (muito sobredisperso).
INV_K_MIN, INV_K_MAX = 0.005, 2.0


# ───────────────────────── dados ─────────────────────────

@dataclass
class ArrD:
    """Jogos ELEGÍVEIS (ordenados por data) em arrays; índices globais de competição, time e árbitro."""
    jogos: list
    day: np.ndarray        # dias desde 1970-01-01 (float)
    comp: np.ndarray
    mand: np.ndarray
    vis: np.ndarray
    ref: np.ndarray        # índice do árbitro; n_ref = desconhecido
    yh: np.ndarray
    ya: np.ndarray
    n_comp: int
    n_team: int
    n_ref: int
    n_prev_c: np.ndarray   # jogos anteriores (com dado) do mandante, em qualquer competição
    n_prev_f: np.ndarray
    tipo: np.ndarray = field(default_factory=lambda: np.array([]))


def montar(jogos: list, mercado: str, tipos: dict[str, str] | None = None) -> ArrD:
    jogos = sorted(jogos, key=lambda j: (j.data, j.id))
    cmap, tmap, rmap = {}, {}, {}
    for j in jogos:
        cmap.setdefault(j.comp_id, len(cmap))
        tmap.setdefault(j.mandante, len(tmap))
        tmap.setdefault(j.visitante, len(tmap))
        if j.arbitro:
            rmap.setdefault(j.arbitro.lower(), len(rmap))
    n = len(jogos)
    ref = np.array([rmap.get(j.arbitro.lower(), len(rmap)) if j.arbitro else len(rmap) for j in jogos], dtype=np.int64)
    if mercado == "escanteios":
        yh = np.array([j.esc_c for j in jogos], dtype=float)
        ya = np.array([j.esc_f for j in jogos], dtype=float)
    else:
        yh = np.array([j.am_c for j in jogos], dtype=float)
        ya = np.array([j.am_f for j in jogos], dtype=float)
    cont: dict[int, int] = {}
    npc, npf = np.zeros(n, dtype=np.int64), np.zeros(n, dtype=np.int64)
    for i, j in enumerate(jogos):
        a, b = tmap[j.mandante], tmap[j.visitante]
        npc[i], npf[i] = cont.get(a, 0), cont.get(b, 0)
        cont[a], cont[b] = cont.get(a, 0) + 1, cont.get(b, 0) + 1
    tipo = np.array([(tipos or {}).get(j.comp, "?") for j in jogos])
    return ArrD(
        jogos=jogos,
        day=np.array([j.data.astimezone(timezone.utc).timestamp() / DIA_S for j in jogos]),
        comp=np.array([cmap[j.comp_id] for j in jogos], dtype=np.int64),
        mand=np.array([tmap[j.mandante] for j in jogos], dtype=np.int64),
        vis=np.array([tmap[j.visitante] for j in jogos], dtype=np.int64),
        ref=ref, yh=yh, ya=ya, n_comp=len(cmap), n_team=len(tmap), n_ref=len(rmap),
        n_prev_c=npc, n_prev_f=npf, tipo=tipo,
    )


# ───────────────────────── distribuição ─────────────────────────

def pmf_nb(m: np.ndarray, k, ymax: int) -> np.ndarray:
    """Matriz (n × ymax+1) da pmf de uma NB com média m e tamanho k (k = inf => Poisson), por recorrência em log."""
    m = np.maximum(np.asarray(m, dtype=float), 1e-9)
    k = np.broadcast_to(np.asarray(k, dtype=float), m.shape)
    y = np.arange(ymax, dtype=float)
    poisson = ~np.isfinite(k)
    kk = np.where(poisson, 1.0, k)
    logp0 = np.where(poisson, -m, kk * np.log(kk / (kk + m)))
    passo = np.where(poisson[:, None], np.log(m[:, None] / (y[None, :] + 1.0)),
                     np.log((y[None, :] + kk[:, None]) / (y[None, :] + 1.0)) + np.log(m / (kk + m))[:, None])
    logp = np.concatenate([logp0[:, None], logp0[:, None] + np.cumsum(passo, axis=1)], axis=1)
    return np.exp(logp)


def prob_over(pmf: np.ndarray, linha: float) -> np.ndarray:
    """P(N > linha) para linha do tipo x,5. Usa a cauda 1 - cdf para não depender do truncamento."""
    corte = int(np.floor(linha)) + 1
    return np.clip(1.0 - pmf[:, :corte].sum(axis=1), 0.0, 1.0)


def estimar_inv_k(y: np.ndarray, m: np.ndarray, w: np.ndarray) -> float:
    """Dispersão por momentos: 1/k = Σ w((y−m)²−m) / Σ w m². Limitada a [INV_K_MIN, INV_K_MAX]."""
    den = float(np.sum(w * m * m))
    if den <= 0:
        return INV_K_MIN
    return float(np.clip(np.sum(w * ((y - m) ** 2 - m)) / den, INV_K_MIN, INV_K_MAX))


def k_de(inv_k: float):
    return K_POISSON if inv_k <= INV_K_MIN else 1.0 / inv_k


# ───────────────────────── ajuste ─────────────────────────

@dataclass(frozen=True)
class VariantD:
    nome: str
    time_for: bool = False    # a: tendência própria do time
    time_contra: bool = False  # d: tendência do oponente
    arbitro: bool = False     # r


VARIANTES = {
    "L0_liga": VariantD("L0_liga"),
    "L1_time": VariantD("L1_time", time_for=True),
    "L2_time_rival": VariantD("L2_time_rival", time_for=True, time_contra=True),
    "L3_time_rival_arbitro": VariantD("L3_time_rival_arbitro", time_for=True, time_contra=True, arbitro=True),
}


@dataclass(frozen=True)
class HPD:
    meia_vida: float = 540.0
    lam_time: float = 8.0
    lam_arb: float = 20.0
    lam_comp: float = 5.0


def _tamanhos(A: ArrD, v: VariantD) -> dict:
    t = {"mu0": 1, "h0": 1, "nu": A.n_comp, "eta": A.n_comp}
    if v.time_for:
        t["a"] = A.n_team
    if v.time_contra:
        t["d"] = A.n_team
    if v.arbitro:
        t["r"] = A.n_ref
    return t


def _fatiar(x: np.ndarray, tam: dict) -> dict:
    out, i = {}, 0
    for k, n in tam.items():
        out[k] = x[i:i + n]
        i += n
    return out


def _eta_linhas(p: dict, A: ArrD, ix: np.ndarray):
    """Preditores lineares (casa, fora) para os jogos `ix`."""
    c = A.comp[ix]
    base = p["mu0"][0] + p["nu"][c]
    eh = base + p["h0"][0] + p["eta"][c]
    ea = base.copy()
    if "a" in p:
        eh = eh + p["a"][A.mand[ix]]
        ea = ea + p["a"][A.vis[ix]]
    if "d" in p:
        eh = eh + p["d"][A.vis[ix]]
        ea = ea + p["d"][A.mand[ix]]
    if "r" in p:
        r = np.append(p["r"], 0.0)[A.ref[ix]]
        eh, ea = eh + r, ea + r
    return eh, ea


def construir_fg(A: ArrD, v: VariantD, hp: HPD, n_tr: int, D: float):
    """Devolve (fg, tam, w): função objetivo/gradiente do ajuste com os n_tr primeiros jogos e reajuste em D (dias)."""
    tam = _tamanhos(A, v)
    ix = np.arange(n_tr)
    w = 0.5 ** ((D - A.day[ix]) / hp.meia_vida)
    yh, ya = A.yh[ix], A.ya[ix]
    c, mnd, vis = A.comp[ix], A.mand[ix], A.vis[ix]
    refe = A.ref[ix]

    def fg(x):
        p = _fatiar(x, tam)
        eh, ea = _eta_linhas(p, A, ix)
        eh, ea = np.clip(eh, -12, 12), np.clip(ea, -12, 12)
        mh, ma = np.exp(eh), np.exp(ea)
        f = float(np.sum(w * (mh - yh * eh)) + np.sum(w * (ma - ya * ea)))
        rh, ra = w * (mh - yh), w * (ma - ya)
        g = {"mu0": np.array([rh.sum() + ra.sum()]), "h0": np.array([rh.sum()])}
        g["nu"] = np.bincount(c, rh + ra, minlength=A.n_comp)
        g["eta"] = np.bincount(c, rh, minlength=A.n_comp)
        f += 0.5 * hp.lam_comp * (np.sum(p["nu"] ** 2) + np.sum(p["eta"] ** 2))
        g["nu"] = g["nu"] + hp.lam_comp * p["nu"]
        g["eta"] = g["eta"] + hp.lam_comp * p["eta"]
        if "a" in p:
            g["a"] = np.bincount(mnd, rh, minlength=A.n_team) + np.bincount(vis, ra, minlength=A.n_team) + hp.lam_time * p["a"]
            f += 0.5 * hp.lam_time * np.sum(p["a"] ** 2)
        if "d" in p:
            g["d"] = np.bincount(vis, rh, minlength=A.n_team) + np.bincount(mnd, ra, minlength=A.n_team) + hp.lam_time * p["d"]
            f += 0.5 * hp.lam_time * np.sum(p["d"] ** 2)
        if "r" in p:
            gr = np.bincount(refe, rh + ra, minlength=A.n_ref + 1)[:A.n_ref]
            g["r"] = gr + hp.lam_arb * p["r"]
            f += 0.5 * hp.lam_arb * np.sum(p["r"] ** 2)
        return f, np.concatenate([g[k] for k in tam])

    return fg, tam, w


def ajustar(A: ArrD, v: VariantD, hp: HPD, n_tr: int, D: float, x0: np.ndarray | None = None, max_iter: int = 50):
    """Ajusta com os n_tr primeiros jogos. Devolve (x, parâmetros por nome, 1/k_total, 1/k_time)."""
    fg, tam, w = construir_fg(A, v, hp, n_tr, D)
    if x0 is None:
        x0 = np.zeros(sum(tam.values()))
        media = (np.sum(w * (A.yh[:n_tr] + A.ya[:n_tr])) / (2 * max(np.sum(w), 1e-9)))
        x0[0] = np.log(max(media, 0.1))
    x = lbfgs(fg, x0, max_iter=max_iter, gtol=1e-3)
    p = _fatiar(x, tam)
    ix = np.arange(n_tr)
    eh, ea = _eta_linhas(p, A, ix)
    mh, ma = np.exp(eh), np.exp(ea)
    inv_k_tot = estimar_inv_k(A.yh[ix] + A.ya[ix], mh + ma, w)
    y_t = np.concatenate([A.yh[ix], A.ya[ix]])
    inv_k_time = estimar_inv_k(y_t, np.concatenate([mh, ma]), np.concatenate([w, w]))
    return x, p, inv_k_tot, inv_k_time


def prever_medias(A: ArrD, p: dict, ix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    eh, ea = _eta_linhas(p, A, ix)
    return np.exp(eh), np.exp(ea)


def datas_de_reajuste(t0: float, t1: float, passo: float = 7.0) -> np.ndarray:
    return np.arange(t0, t1, passo)


def walk_forward(A: ArrD, v: VariantD, hp: HPD, t0: float, t1: float, passo: float = 7.0) -> dict:
    """
    Previsões para os jogos com t0 <= dia < t1. Reajuste a cada `passo` dias em D; o ajuste de D usa SÓ jogos com dia < D
    e é usado nos jogos em [D, D+passo). Devolve arrays alinhados a `ix` (índices em A).
    """
    saida = {"ix": [], "m_h": [], "m_a": [], "inv_k_tot": [], "inv_k_time": []}
    x0 = None
    for D in datas_de_reajuste(t0, t1, passo):
        n_tr = int(np.searchsorted(A.day, D, side="left"))   # jogos com dia < D
        ix = np.nonzero((A.day >= D) & (A.day < min(D + passo, t1)))[0]
        if len(ix) == 0 or n_tr < 50:
            continue
        x, p, ikt, ikm = ajustar(A, v, hp, n_tr, D, x0=x0)
        x0 = x
        mh, ma = prever_medias(A, p, ix)
        saida["ix"].append(ix)
        saida["m_h"].append(mh)
        saida["m_a"].append(ma)
        saida["inv_k_tot"].append(np.full(len(ix), ikt))
        saida["inv_k_time"].append(np.full(len(ix), ikm))
    return {k: np.concatenate(v_) if v_ else np.array([]) for k, v_ in saida.items()}


# ───────────────────────── baselines ─────────────────────────

def walk_forward_liga(A: ArrD, t0: float, t1: float, passo: float = 7.0, meia_vida: float | None = None,
                      pseudo: float = 10.0) -> dict:
    """
    Baseline "média da liga": média de escanteios/cartões do mandante e do visitante na competição, encolhida para a média
    global com `pseudo` jogos; dispersão por momentos. Sem times, sem árbitro. `meia_vida=None` => janela expansível.
    Devolve os mesmos campos de `walk_forward` (usa NB; o Poisson é a mesma média com k = inf).
    """
    saida = {"ix": [], "m_h": [], "m_a": [], "inv_k_tot": [], "inv_k_time": []}
    for D in datas_de_reajuste(t0, t1, passo):
        n_tr = int(np.searchsorted(A.day, D, side="left"))
        ix = np.nonzero((A.day >= D) & (A.day < min(D + passo, t1)))[0]
        if len(ix) == 0 or n_tr < 50:
            continue
        w = np.ones(n_tr) if meia_vida is None else 0.5 ** ((D - A.day[:n_tr]) / meia_vida)
        c = A.comp[:n_tr]
        gh, ga = np.sum(w * A.yh[:n_tr]) / np.sum(w), np.sum(w * A.ya[:n_tr]) / np.sum(w)
        sw = np.bincount(c, w, minlength=A.n_comp)
        mh_c = (np.bincount(c, w * A.yh[:n_tr], minlength=A.n_comp) + pseudo * gh) / (sw + pseudo)
        ma_c = (np.bincount(c, w * A.ya[:n_tr], minlength=A.n_comp) + pseudo * ga) / (sw + pseudo)
        mh_tr, ma_tr = mh_c[c], ma_c[c]
        ikt = estimar_inv_k(A.yh[:n_tr] + A.ya[:n_tr], mh_tr + ma_tr, w)
        ikm = estimar_inv_k(np.concatenate([A.yh[:n_tr], A.ya[:n_tr]]), np.concatenate([mh_tr, ma_tr]), np.concatenate([w, w]))
        saida["ix"].append(ix)
        saida["m_h"].append(mh_c[A.comp[ix]])
        saida["m_a"].append(ma_c[A.comp[ix]])
        saida["inv_k_tot"].append(np.full(len(ix), ikt))
        saida["inv_k_time"].append(np.full(len(ix), ikm))
    return {k: np.concatenate(v_) if v_ else np.array([]) for k, v_ in saida.items()}


def walk_forward_frequencia(A: ArrD, t0: float, t1: float, ymax_tot: int, ymax_time: int, passo: float = 7.0,
                            pseudo: float = 10.0) -> dict:
    """
    Baseline de FREQUÊNCIA empírica: pmf do total (e de cada lado) na competição, encolhida para a pmf global (suavizada
    com 0,5 por célula) com `pseudo` jogos. Devolve pmfs prontas (n × ymax+1).
    """
    saida = {"ix": [], "pmf_tot": [], "pmf_h": [], "pmf_a": []}
    tot = (A.yh + A.ya).astype(int)
    for D in datas_de_reajuste(t0, t1, passo):
        n_tr = int(np.searchsorted(A.day, D, side="left"))
        ix = np.nonzero((A.day >= D) & (A.day < min(D + passo, t1)))[0]
        if len(ix) == 0 or n_tr < 50:
            continue
        c = A.comp[:n_tr]
        blocos = {}
        for nome, y, ymax in (("tot", tot[:n_tr], ymax_tot), ("h", A.yh[:n_tr].astype(int), ymax_time), ("a", A.ya[:n_tr].astype(int), ymax_time)):
            y = np.minimum(y, ymax)
            glob = np.bincount(y, minlength=ymax + 1) + 0.5
            glob = glob / glob.sum()
            cnt = np.zeros((A.n_comp, ymax + 1))
            np.add.at(cnt, (c, y), 1.0)
            n_c = cnt.sum(axis=1, keepdims=True)
            pm = (cnt + pseudo * glob[None, :]) / (n_c + pseudo)
            blocos[nome] = pm[A.comp[ix]]
        saida["ix"].append(ix)
        saida["pmf_tot"].append(blocos["tot"])
        saida["pmf_h"].append(blocos["h"])
        saida["pmf_a"].append(blocos["a"])
    return {k: np.concatenate(v_) if v_ else np.array([]) for k, v_ in saida.items()}


# ───────────────────────── pmfs a partir das médias ─────────────────────────

def pmfs_de(res: dict, ymax_tot: int, ymax_time: int, poisson: bool = False) -> dict:
    """pmf do total e de cada lado a partir de (m_h, m_a, 1/k). Com poisson=True ignora a dispersão."""
    kt = K_POISSON if poisson else np.array([k_de(i) for i in res["inv_k_tot"]])
    km = K_POISSON if poisson else np.array([k_de(i) for i in res["inv_k_time"]])
    return {"pmf_tot": pmf_nb(res["m_h"] + res["m_a"], kt, ymax_tot),
            "pmf_h": pmf_nb(res["m_h"], km, ymax_time),
            "pmf_a": pmf_nb(res["m_a"], km, ymax_time)}
