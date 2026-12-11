"""
v0-corrigida: o motor atual (v0) com CORREÇÕES LIGÁVEIS UMA A UMA (ablação), para medir o ganho de cada uma.

Com todas as chaves desligadas, o resultado é IDÊNTICO ao motor v0 (`apps.predictions.engine`); isso é
verificado por `tests_etapa_b.py` e por `backtest_b.py` (compara com as previsões da etapa a).
O motor original NÃO é alterado: este módulo é uma implementação paralela, só para experimento.

Correções (ver `docs/CALCULOS.md`, seção v0-corrigida):
  B1  xG ausente vira None (não zero). Nos jogos sem xG o modelo cai para gols. Se o time não tem nenhum jogo
      com xG, o termo de xG é desligado e os demais pesos são renormalizados.
  B2a Multiplicador de eficiência neutro (1,0) quando `big_chances_scored` não existe (é 0 em todo o banco).
  B2b Forma (pontos por jogo) dividida pela média de pontos por jogo da liga (só jogos anteriores), em vez de ÷2.
      Assim um time médio vale 1,0.
  B3  Defesa com peso real: `defesa = w·média_dos_fatores + (1−w)·1`, com w escolhido ONLINE (só passado).
  B4  Mando equilibrado: λ_casa = ataque·fragilidade·μ_casa e λ_fora = ataque·fragilidade·μ_fora, onde μ são as
      médias de gols da liga como mandante e visitante (só jogos anteriores). Substitui `média/2 × 1,25` e
      normaliza o fator de contexto casa/fora pela média da liga naquele lado (sem dupla contagem).
  B5  Normaliza a matriz de placares (divide pela massa dentro de 0..10 gols).
Escala (testada à parte, não é correção estrutural): ver `backtest_b.py`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import v0_offline as v0
from apps.predictions import engine

MAX_GOLS = 10  # igual a engine.MAX_GOALS


@dataclass(frozen=True)
class Opcoes:
    b1: bool = False
    b2a: bool = False
    b2b: bool = False
    peso_defesa: float | None = None  # B3: None = valor do banco (0,05)
    b4: bool = False
    b5: bool = False


@dataclass
class Agg:
    """Resumo de um time (como `TeamAggregatedStats`, mais o que precisamos para B1)."""
    n: int = 0
    gf: float = 0.0
    ga: float = 0.0
    xg_raw: float = 0.0
    xga_raw: float = 0.0
    wxg_raw: float = 0.0
    wxga_raw: float = 0.0
    wsum_all: float = 0.0
    n_xg: int = 0
    xg_ok: float = 0.0
    xga_ok: float = 0.0
    wxg_ok: float = 0.0
    wxga_ok: float = 0.0
    wsum_ok: float = 0.0
    shots: float = 0.0
    poss: float = 0.0
    bc: float = 0.0
    bcs: float = 0.0
    big_saves: float = 0.0
    forma: list = field(default_factory=list)


def agregar(jogos_desc: list, nome: str, lados: dict, xg_ok_por_id: dict, d: float) -> Agg:
    """Mesma soma de `v0_offline.agregar_time`, guardando também as somas só dos jogos COM xG."""
    a = Agg(n=len(jogos_desc))
    for i, m in enumerate(jogos_desc):
        casa = m.home_name == nome
        g_t, g_a = (m.home_score, m.away_score) if casa else (m.away_score, m.home_score)
        x_t, x_a = (m.hxg, m.axg) if casa else (m.axg, m.hxg)
        peso = d ** i
        a.gf += g_t
        a.ga += g_a
        a.xg_raw += x_t
        a.xga_raw += x_a
        a.wxg_raw += x_t * peso
        a.wxga_raw += x_a * peso
        a.wsum_all += peso
        if xg_ok_por_id.get(m.id, True):
            a.n_xg += 1
            a.xg_ok += x_t
            a.xga_ok += x_a
            a.wxg_ok += x_t * peso
            a.wxga_ok += x_a * peso
            a.wsum_ok += peso
        a.shots += m.hshots if casa else m.ashots
        a.poss += m.hpossession if casa else m.apossession
        s = lados.get((m.id, "home" if casa else "away"))
        if s:
            a.bc += s["big_chances"]
            a.bcs += s["big_chances_scored"]
            a.big_saves += s["big_saves"]
        a.forma.append("W" if g_t > g_a else "L" if g_t < g_a else "D")
    a.forma = a.forma[:5]
    a.xg_raw = round(a.xg_raw, 2)
    a.xga_raw = round(a.xga_raw, 2)
    a.wxg_raw = round(a.wxg_raw, 2)
    a.wxga_raw = round(a.wxga_raw, 2)
    a.poss = round(a.poss / a.n, 1) if a.n else 0
    return a


@dataclass
class Liga:
    """Médias da liga calculadas SÓ com jogos anteriores (da mesma competição e temporada)."""
    gols: float          # gols por jogo (dois times), arredondado como no motor
    xg_v0: float         # xG por jogo como o v0 calcula (zeros contam)
    xg_ok: float | None  # xG por jogo só nos jogos com xG (None se não há nenhum)
    chutes: float
    mu_casa: float       # média de gols do mandante
    mu_fora: float
    xgmu_casa: float | None
    xgmu_fora: float | None
    ppg: float           # pontos por jogo por time


def medias_liga_v0c(ant: list, xg_ok_por_id: dict) -> Liga:
    base = v0.medias_liga(ant)
    n = len(ant)
    ok = [m for m in ant if xg_ok_por_id.get(m.id, True)]
    xg_ok = round(sum(m.hxg + m.axg for m in ok) / len(ok), 2) if ok else None
    mu_c = sum(m.home_score for m in ant) / n
    mu_f = sum(m.away_score for m in ant) / n
    decis = sum(1 for m in ant if m.home_score != m.away_score)
    empates = n - decis
    ppg = (3 * decis + 2 * empates) / (2 * n)
    return Liga(gols=base.goals_per_game, xg_v0=base.xg_per_game, xg_ok=xg_ok, chutes=base.shots_per_game,
                mu_casa=mu_c, mu_fora=mu_f,
                xgmu_casa=(sum(m.hxg for m in ok) / len(ok)) if ok else None,
                xgmu_fora=(sum(m.axg for m in ok) / len(ok)) if ok else None, ppg=ppg)


def _pontos_forma(forma: list) -> float:
    if not forma:
        return 1.0
    return sum({"W": 3, "D": 1, "L": 0}[r] for r in forma) / len(forma)


def forca(a: Agg, ctx: Agg, ctx_eh_geral: bool, lado: str, liga: Liga, o: Opcoes, cfg: engine.PredictionSettingsData) -> tuple[float, float]:
    """Ataque e defesa de um time. Espelha `engine.calculate_team_strength` com as correções ligáveis."""
    w = engine.normalize_weights(cfg)
    mp = a.n or 1
    cmp_ = ctx.n or 1
    sd = engine._safe_div
    lg_g = (liga.gols / 2) or 1.35
    lg_s = (liga.chutes / 2) or 12
    usar_xg = True
    if o.b1:
        usar_xg = liga.xg_ok is not None and a.n_xg > 0
        lg_x = (liga.xg_ok / 2) if liga.xg_ok else 1.35
    else:
        lg_x = (liga.xg_v0 / 2) or 1.35

    goals_f = sd(a.gf / mp, lg_g)
    shots_f = sd(a.shots / mp, lg_s)

    # xG ponderado por decaimento
    if o.b1:
        wxg_pg = (a.wxg_ok / a.wsum_ok) if a.wsum_ok else 0.0
    else:
        wxg_pg = (a.wxg_raw / (a.wsum_all or 1)) if a.n > 0 else a.xg_raw / mp
    wxg_f = sd(wxg_pg, lg_x)

    # fator de contexto casa/fora
    if o.b4 and not ctx_eh_geral:
        mu = liga.mu_casa if lado == "casa" else liga.mu_fora
        xmu = liga.xgmu_casa if lado == "casa" else liga.xgmu_fora
        partes = [sd(ctx.gf / cmp_, mu)]
        if (not o.b1 or (ctx.n_xg > 0 and usar_xg)) and xmu:
            xg_ctx = (ctx.xg_ok / ctx.n_xg) if o.b1 else (ctx.xg_raw / cmp_)
            partes.append(sd(xg_ctx, xmu))
        ctx_f = sum(partes) / len(partes)
    else:
        if o.b1:
            if ctx.n_xg > 0 and usar_xg:
                ctx_f = sd(((ctx.gf / cmp_) + (ctx.xg_ok / ctx.n_xg)) / 2, lg_g)
            else:
                ctx_f = sd(ctx.gf / cmp_, lg_g)
        else:
            ctx_f = sd(((ctx.gf / cmp_) + (ctx.xg_raw / cmp_)) / 2, lg_g)

    fp = _pontos_forma(a.forma)
    if o.b2b:
        forma_f = (fp if a.forma else liga.ppg) / liga.ppg
    else:
        forma_f = fp / 2.0
    poss_f = sd(a.poss, 50)

    pesos = {"xg": w.xg, "goals": w.goals, "shots": w.shots, "form": w.recent_form, "ctx": w.home_advantage, "poss": w.possession}
    if o.b1 and not usar_xg:
        pesos["xg"] = 0.0
        resto = sum(pesos.values()) or 1.0
        pesos = {k: v / resto for k, v in pesos.items()}
    soma = (pesos["xg"] * wxg_f + pesos["goals"] * goals_f + pesos["shots"] * shots_f
            + pesos["form"] * forma_f + pesos["ctx"] * ctx_f + pesos["poss"] * poss_f)

    bcpg = a.bc / mp
    conv = min((a.bcs / mp) / bcpg, 1.0) if bcpg > 0 else 0
    efic = (0.8 + conv * 0.5) if bcpg > 0 else 1.0
    if o.b2a and a.bcs == 0:
        efic = 1.0
    ataque = soma * efic

    # defesa
    EPS, TETO = 0.05, 3.0
    wdef = engine._clamp01((cfg.weight_defense if o.peso_defesa is None else o.peso_defesa * 100) / 100)
    if a.n == 0:
        defesa_base = 1.0
        fatores = [1.0]
        xga_pg = 0.0
    else:
        fatores = [min(sd(lg_g, max(a.ga / mp, EPS)), TETO)]
        if o.b1:
            if usar_xg and a.n_xg > 0:
                xga_pg = a.xga_ok / a.n_xg
                fatores.append(min(sd(lg_x, max(xga_pg, EPS)), TETO))
                fatores.append(min(sd(lg_x, max(a.wxga_ok / a.wsum_ok, EPS)), TETO))
            else:
                xga_pg = 0.0
        else:
            xga_pg = a.xga_raw / mp
            fatores.append(min(sd(lg_x, max(xga_pg, EPS)), TETO))
            fatores.append(min(sd(lg_x, max((a.wxga_raw / (a.wsum_all or 1)), EPS)), TETO))
        defesa_base = sum(fatores) / len(fatores)
    defesa = wdef * defesa_base + (1 - wdef) * 1.0
    bs_pg = a.big_saves / mp
    mod = (1.0 + (bs_pg / (xga_pg * 2)) * 0.1) if xga_pg > 0 else 1.0
    return ataque, defesa * mod


def lambdas(ataque_c: float, defesa_c: float, ataque_f: float, defesa_f: float, liga: Liga, o: Opcoes, cfg: engine.PredictionSettingsData) -> tuple[float, float]:
    """λ do mandante e do visitante (limitados a [0,2; 5,0], como o motor)."""
    sd = engine._safe_div
    frag_f = engine._clamp(sd(1, defesa_f or 1), 0.3, 3.0)
    frag_c = engine._clamp(sd(1, defesa_c or 1), 0.3, 3.0)
    if o.b4:
        lh = ataque_c * frag_f * liga.mu_casa
        la = ataque_f * frag_c * liga.mu_fora
    else:
        media = (liga.gols or 2.7) / 2
        lh = ataque_c * frag_f * media * cfg.home_advantage_factor
        la = ataque_f * frag_c * media
    return engine._clamp(lh, 0.2, 5.0), engine._clamp(la, 0.2, 5.0)


@dataclass
class Preparo:
    """Tudo que não depende das opções: agregados dos dois times e médias da liga (só passado)."""
    ag_c: Agg
    ag_f: Agg
    ctx_c: Agg
    ctx_f: Agg
    geral_c: bool
    geral_f: bool
    liga: Liga
    n_casa: int
    n_fora: int


def preparar(motor: "v0.MotorV0Offline", p, xg_ok_por_id: dict) -> Preparo | None:
    """Reúne o histórico anterior a `p`. None se algum time tem < 2 jogos (regra do v0)."""
    todas = motor.anteriores(p)
    casa = [m for m in todas if p.home_name in (m.home_name, m.away_name)]
    fora = [m for m in todas if p.away_name in (m.home_name, m.away_name)]
    if len(casa) < v0.MINIMO_PARTIDAS or len(fora) < v0.MINIMO_PARTIDAS:
        return None
    cm = [m for m in casa if m.home_name == p.home_name]
    fv = [m for m in fora if m.away_name == p.away_name]
    d = motor.config.decay_factor
    ag_c, ag_f = agregar(casa, p.home_name, motor.lados, xg_ok_por_id, d), agregar(fora, p.away_name, motor.lados, xg_ok_por_id, d)
    return Preparo(ag_c, ag_f, agregar(cm, p.home_name, motor.lados, xg_ok_por_id, d) if cm else ag_c,
                   agregar(fv, p.away_name, motor.lados, xg_ok_por_id, d) if fv else ag_f,
                   not cm, not fv, medias_liga_v0c(todas, xg_ok_por_id), len(casa), len(fora))


def lambdas_da_variante(pr: Preparo, o: Opcoes, cfg: engine.PredictionSettingsData) -> tuple[float, float]:
    """λ (casa, fora) da variante `o` para um jogo já preparado."""
    at_c, de_c = forca(pr.ag_c, pr.ctx_c, pr.geral_c, "casa", pr.liga, o, cfg)
    at_f, de_f = forca(pr.ag_f, pr.ctx_f, pr.geral_f, "fora", pr.liga, o, cfg)
    return lambdas(at_c, de_c, at_f, de_f, pr.liga, o, cfg)


# ───────────────────────── mercados vetorizados a partir dos λ ─────────────────────────

_LGAMMA = np.array([math.lgamma(k + 1) for k in range(MAX_GOLS + 1)])
_K = np.arange(MAX_GOLS + 1)


def matriz(lh: np.ndarray, la: np.ndarray, normalizar: bool = False) -> np.ndarray:
    """Tabela de placares (n × 11 × 11) de Poisson independentes, 0..10 gols. Com `normalizar`, soma 1 (B5)."""
    def pmf(lam):
        lam = np.asarray(lam, dtype=float)[:, None]
        return np.exp(-lam + _K[None, :] * np.log(lam) - _LGAMMA[None, :])
    m = pmf(lh)[:, :, None] * pmf(la)[:, None, :]
    if normalizar:
        m = m / m.sum(axis=(1, 2), keepdims=True)
    return m


_H, _A = np.meshgrid(_K, _K, indexing="ij")  # [h, a]


def mercados(m: np.ndarray) -> dict:
    """Probabilidades lidas da tabela de placares (mesmas contas do motor: soma de células)."""
    sai = {"1x2": np.stack([(m * (_H > _A)).sum((1, 2)), (m * (_H == _A)).sum((1, 2)), (m * (_H < _A)).sum((1, 2))], axis=1)}
    tot = _H + _A
    for L in (0.5, 1.5, 2.5, 3.5):
        sai[("total", L)] = (m * (tot > L)).sum((1, 2))
    sai[("btts", 0.0)] = (m * ((_H >= 1) & (_A >= 1))).sum((1, 2))
    for L in (0.5, 1.5, 2.5):
        sai[("casa", L)] = (m * (_H > L)).sum((1, 2))
        sai[("fora", L)] = (m * (_A > L)).sum((1, 2))
    return sai


def prob_placar(m: np.ndarray, h: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Probabilidade que a tabela deu ao placar que ocorreu (0 se passou de 10 gols)."""
    h = np.asarray(h)
    a = np.asarray(a)
    dentro = (h <= MAX_GOLS) & (a <= MAX_GOLS)
    p = np.zeros(len(h))
    idx = np.where(dentro)[0]
    p[idx] = m[idx, h[idx], a[idx]]
    return p
