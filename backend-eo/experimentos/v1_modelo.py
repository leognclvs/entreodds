"""
v1: modelo de Poisson com ataque e defesa por time, estimado por máxima verossimilhança PENALIZADA, walk-forward.

Modelo (para a partida com mandante i, visitante j, competição c). Reparametrização em "força" γ e "abertura" ω:
    log λ_casa = μ0 + ν_c + h0 + η_c + (γ_i − γ_j)/2 + (ω_i + ω_j)/2
    log λ_fora = μ0 + ν_c            − (γ_i − γ_j)/2 + (ω_i + ω_j)/2
  * μ0 + ν_c: NÍVEL DE GOLS da competição (ν_c encolhido para 0 = média global). É a "ancoragem do total ao nível da liga".
  * h0 + η_c: mando global + ajuste por competição (η_c encolhido para 0).
  * γ_i: FORÇA do time (quanto vence): só diferenças de γ mexem na divisão do placar → decidem o 1X2.
  * ω_i: ABERTURA do time (quanto o jogo dele tem gols para os dois lados): só a SOMA de ω mexe no total de gols.
    Com penalidade ridge muito maior em ω que em γ, o total fica ancorado ao nível da competição e o desvio de
    cada time é pequeno (encolhido). Equivale a ataque α=(γ+ω)/2 e defesa β=(γ−ω)/2 com log λ_casa = ... + α_i − β_j.
Verossimilhança: Σ w_m [ y_h·η_h − e^{η_h} + y_a·η_a − e^{η_a} ] (Poisson; vale também para "contagem" não inteira, ex.: mistura gols/xG).
  y = α_xg · gols + (1 − α_xg) · xG, quando há xG; xG AUSENTE (None) nunca vira zero: o jogo usa só os gols.
Pesos: w_m = 0,5^((R − t_m)/meia_vida) · (κ se o jogo é de temporada anterior à atual da sua competição).
  → decaimento temporal e "prior da temporada anterior" (κ < 1: temporada anterior pesa menos).
Penalidade: ½ [ λ_ν Σν² + λ_η Ση² + λ_γ Σγ² + λ_ω Σω² ]  (shrinkage hierárquico para a média da liga: 0 = liga média).
Rating compartilhado: a chave do time é única entre competições (compartilhado=True) ou (time, competição) (False).

Extensão para Dixon-Coles (etapa c): `ModeloFinal.distribuicao_placar` é o ÚNICO ponto que converte (λ_casa, λ_fora) em
probabilidades de placar; trocar por uma versão com correção de placares baixos não exige mexer no ajuste nem no backtest.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

import v0c  # matriz() e mercados() vetorizados

ETA_MIN, ETA_MAX = -12.0, 6.0  # limites do log λ (λ de ~6e-6 a ~400): evita overflow na busca; o λ final é limitado depois
LAMBDA_MIN, LAMBDA_MAX = 0.05, 8.0  # λ final: faixa realista de gols esperados por time em um jogo


@dataclass(frozen=True)
class HP:
    """Hiperparâmetros da v1. Os valores padrão são só ponto de partida; a escolha real é feita por validação temporal aninhada."""
    lam_gamma: float = 10.0      # ridge da força γ (maior = mais encolhimento para a liga média)
    lam_omega: float = 300.0     # ridge da abertura ω (muito maior = total ancorado ao nível da liga)
    lam_eta: float = 20.0        # ridge do ajuste de mando por competição
    lam_nu: float = 2.0          # ridge do nível de gols por competição (fraco: o nível da liga deve ser livre)
    meia_vida: float | None = 365.0  # dias; None = sem decaimento
    kappa: float = 1.0           # peso extra das temporadas anteriores (1 = só decaimento; 0 = ignora temporadas anteriores)
    alfa_xg: float = 1.0         # 1 = só gols; <1 mistura com xG quando existe
    compartilhado: bool = True   # rating único por time entre competições
    usa_descanso: bool = False   # etapa (c): efeito dos dias de descanso (coeficiente β), desligado por padrão
    lam_beta: float = 5.0        # ridge do coeficiente de descanso (fixo, não otimizado)
    descanso_centrado: bool = False  # diagnóstico: usa o descanso RELATIVO ao hábito do próprio time (tira o efeito "time forte joga mais")


@dataclass(frozen=True)
class ConfigV1:
    """
    Chaves de configuração da v1 (decisão R3 do usuário: versão SIMPLES congelada; as completas podem ser reativadas).
      mando:    "global"        -> sem ajuste por competição (versão simples)  | "por_competicao" -> η_c livre (encolhido)
      rating:   "simples"       -> ligas: rating por time DENTRO da competição; copas e mistos: rating compartilhado entre competições
                "compartilhado" -> um rating por time em TODAS as competições (v1 completa)
                "separado"      -> rating por (time, competição) em tudo
      dc:       Dixon-Coles (correção de placares baixos) ligado/desligado (etapa c)
      recal:    None | "platt" | "beta" | "iso" (recalibração por mercado, etapa c)
      descanso: efeito dos dias de descanso (etapa c)
    """
    mando: str = "global"
    rating: str = "simples"
    dc: bool = False
    recal: str | None = None
    descanso: bool = False


@dataclass
class DadosV1:
    """Arrays de TODAS as partidas de desenvolvimento, ordenados por data (nenhum jogo lacrado)."""
    t: np.ndarray            # dias desde 1970 (float)
    comp: np.ndarray         # índice da competição
    hk: np.ndarray           # chave do time mandante (compartilhado)
    ak: np.ndarray
    hk_c: np.ndarray         # chave (time, competição), para compartilhado=False
    ak_c: np.ndarray
    gh: np.ndarray
    ga: np.ndarray
    xh: np.ndarray           # xG (NaN quando ausente)
    xa: np.ndarray
    season_start: np.ndarray  # dia de início da temporada do jogo (dentro da competição)
    n_comp: int
    n_team: int
    n_team_c: int
    ids: list = field(default_factory=list)
    desc: np.ndarray | None = None   # (descanso_casa − descanso_fora) / 7, cada descanso limitado a [0, 7] dias
    desc_c: np.ndarray | None = None  # igual, mas cada descanso menos a MÉDIA histórica de descanso do próprio time (só passado)
    tipo: np.ndarray | None = None   # tipo da competição ("liga", "misto", "copa")


def construir_dados(partidas: list, ids_times: dict, xg_ok: dict, tipos: dict | None = None) -> DadosV1:
    """Monta os arrays a partir das partidas (já em ordem de data). Jogos sem nome de time ficam fora (fora do escopo)."""
    ps = [p for p in partidas if p.home_name and p.away_name]
    epoch = np.datetime64("1970-01-01T00:00:00")
    t = np.array([(np.datetime64(p.date.replace(tzinfo=None)) - epoch) / np.timedelta64(1, "D") for p in ps])
    comps, teams, teams_c = {}, {}, {}
    key = lambda i, n: i if i else f"nome:{n}"
    hk, ak, hkc, akc, cc = [], [], [], [], []
    for p in ps:
        c = comps.setdefault(p.competition_id, len(comps))
        a, b = key(*ids_times.get(p.id, ("", ""))[:1], p.home_name), key(*ids_times.get(p.id, ("", ""))[1:2], p.away_name)
        hk.append(teams.setdefault(a, len(teams)))
        ak.append(teams.setdefault(b, len(teams)))
        hkc.append(teams_c.setdefault((a, c), len(teams_c)))
        akc.append(teams_c.setdefault((b, c), len(teams_c)))
        cc.append(c)
    # início de cada (competição, temporada) = menor data
    inicio = {}
    for p, ti in zip(ps, t):
        k = (p.competition_id, p.season_id)
        inicio[k] = min(inicio.get(k, ti), ti)
    ss = np.array([inicio[(p.competition_id, p.season_id)] for p in ps])
    nan = float("nan")
    xh = np.array([p.hxg if xg_ok.get(p.id, True) else nan for p in ps])
    xa = np.array([p.axg if xg_ok.get(p.id, True) else nan for p in ps])
    # Dias de descanso: dias desde o jogo anterior do time (QUALQUER competição presente no banco; só datas, nunca resultados),
    # limitados a 7. Sem jogo anterior no banco, assume 7 (descansado). Limitação: jogos de competições fora do banco não contam.
    ultimo = {}
    soma_desc, n_desc = {}, {}
    desc = np.zeros(len(ps))
    desc_c = np.zeros(len(ps))
    for m_, (a_, b_, ti) in enumerate(zip(hk, ak, t)):
        rh = min(ti - ultimo[a_], 7.0) if a_ in ultimo else 7.0
        ra = min(ti - ultimo[b_], 7.0) if b_ in ultimo else 7.0
        desc[m_] = (rh - ra) / 7.0
        mh = soma_desc[a_] / n_desc[a_] if n_desc.get(a_) else rh   # média histórica do time (só jogos anteriores)
        ma = soma_desc[b_] / n_desc[b_] if n_desc.get(b_) else ra
        desc_c[m_] = ((rh - mh) - (ra - ma)) / 7.0
        for k_, r_ in ((a_, rh), (b_, ra)):
            if k_ in ultimo:                      # só conta descansos observados (não o valor assumido de 7)
                soma_desc[k_] = soma_desc.get(k_, 0.0) + r_
                n_desc[k_] = n_desc.get(k_, 0) + 1
        ultimo[a_], ultimo[b_] = ti, ti
    tipo_arr = np.array([(tipos or {}).get(p.competition_name, "liga") for p in ps], dtype=object)
    return DadosV1(t=t, comp=np.array(cc), hk=np.array(hk), ak=np.array(ak), hk_c=np.array(hkc), ak_c=np.array(akc),
                   gh=np.array([p.home_score for p in ps], float), ga=np.array([p.away_score for p in ps], float),
                   xh=xh, xa=xa, season_start=ss, n_comp=len(comps), n_team=len(teams), n_team_c=len(teams_c), ids=[p.id for p in ps], desc=desc, desc_c=desc_c, tipo=tipo_arr)


# ───────────────────────── otimizador L-BFGS (sem scipy) ─────────────────────────

def lbfgs(fg, x0: np.ndarray, max_iter: int = 80, m: int = 8, gtol: float = 1e-4) -> np.ndarray:
    """Minimiza f(x) (suave e convexa aqui) com L-BFGS e busca linear de Armijo. `fg(x)` devolve (f, gradiente)."""
    x = x0.copy()
    f, g = fg(x)
    S, Y = [], []
    for _ in range(max_iter):
        if np.max(np.abs(g)) < gtol:
            break
        q = g.copy()
        alfas = []
        for s, y in zip(reversed(S), reversed(Y)):
            rho = 1.0 / (y @ s)
            a = rho * (s @ q)
            q -= a * y
            alfas.append((rho, a, s, y))
        gamma = (S[-1] @ Y[-1]) / (Y[-1] @ Y[-1]) if S else 1.0 / max(1.0, float(np.linalg.norm(g)))
        r = gamma * q
        for rho, a, s, y in reversed(alfas):
            r += s * (a - rho * (y @ r))
        d = -r
        gd = g @ d
        if gd >= 0:  # direção ruim: recomeça com gradiente
            d, gd, S, Y = -g, -(g @ g), [], []
        passo = 1.0
        while True:
            xn = x + passo * d
            fn, gn = fg(xn)
            if np.isfinite(fn) and fn <= f + 1e-4 * passo * gd:
                break
            passo *= 0.5
            if passo < 1e-12:
                return x
        s, y = xn - x, gn - g
        if s @ y > 1e-12:
            S.append(s)
            Y.append(y)
            if len(S) > m:
                S.pop(0)
                Y.pop(0)
        x, f, g = xn, fn, gn
    return x


# ───────────────────────── ajuste e previsão ─────────────────────────

def _tamanhos(d: DadosV1, hp: HP) -> tuple[int, int]:
    return d.n_comp, (d.n_team if hp.compartilhado else d.n_team_c)


def _chaves(d: DadosV1, hp: HP, sl: slice):
    return (d.hk[sl], d.ak[sl]) if hp.compartilhado else (d.hk_c[sl], d.ak_c[sl])


def n_parametros(d: DadosV1, hp: HP) -> int:
    C, K = _tamanhos(d, hp)
    return 2 + 2 * C + 2 * K + 1   # + coeficiente de descanso β (fica em 0 se o descanso está desligado)


def _desempacotar(x: np.ndarray, C: int, K: int):
    return x[0], x[1], x[2:2 + C], x[2 + C:2 + 2 * C], x[2 + 2 * C:2 + 2 * C + K], x[2 + 2 * C + K:2 + 2 * C + 2 * K]


def pesos_e_alvos(d: DadosV1, hp: HP, n_tr: int, R: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pesos (decaimento × temporada anterior) e gols efetivos (mistura com xG quando existe) dos n_tr primeiros jogos."""
    sl = slice(0, n_tr)
    w = np.ones(n_tr)
    if hp.meia_vida:
        w *= 0.5 ** ((R - d.t[sl]) / hp.meia_vida)
    if hp.kappa != 1.0:
        atual = np.full(d.n_comp, -np.inf)
        np.maximum.at(atual, d.comp[sl], d.season_start[sl])  # temporada mais recente de cada competição até R
        w *= np.where(d.season_start[sl] < atual[d.comp[sl]], hp.kappa, 1.0)
    yh, ya = d.gh[sl].copy(), d.ga[sl].copy()
    if hp.alfa_xg < 1.0:
        tem = ~np.isnan(d.xh[sl])                      # xG ausente NUNCA vira zero: o jogo fica só com os gols
        yh[tem] = hp.alfa_xg * yh[tem] + (1 - hp.alfa_xg) * d.xh[sl][tem]
        ya[tem] = hp.alfa_xg * ya[tem] + (1 - hp.alfa_xg) * d.xa[sl][tem]
    return w, yh, ya


def construir_fg(d: DadosV1, hp: HP, n_tr: int, R: float):
    """Devolve (fg, x_inicial): fg(x) = (objetivo penalizado, gradiente) com os n_tr primeiros jogos (todos anteriores a R)."""
    C, K = _tamanhos(d, hp)
    sl = slice(0, n_tr)
    ik, jk = _chaves(d, hp, sl)
    c = d.comp[sl]
    w, yh, ya = pesos_e_alvos(d, hp, n_tr, R)
    fonte = d.desc_c if (hp.descanso_centrado and d.desc_c is not None) else d.desc
    # Sem descanso, a covariável é ZERO: β só recebe a penalidade (fica em 0) e não influencia o ajuste. NÃO usar penalidade
    # gigante para "travar" β: isso deixa o problema mal condicionado e prejudica a convergência do L-BFGS inteiro
    # (defeito encontrado na etapa c; ver docs/DECISOES.md).
    dd = fonte[sl] if (fonte is not None and hp.usa_descanso) else np.zeros(n_tr)
    lam_b = hp.lam_beta

    def fg(x):
        mu0, h0, nu, et, gam, om = _desempacotar(x, C, K)
        beta = x[-1]
        s = 0.5 * (gam[ik] - gam[jk]) + beta * dd
        o = 0.5 * (om[ik] + om[jk])
        base = mu0 + nu[c] + o
        eh = np.clip(base + h0 + et[c] + s, ETA_MIN, ETA_MAX)
        ea = np.clip(base - s, ETA_MIN, ETA_MAX)
        lh, la = np.exp(eh), np.exp(ea)
        ll = np.sum(w * (yh * eh - lh + ya * ea - la))
        pen = 0.5 * (hp.lam_nu * nu @ nu + hp.lam_eta * et @ et + hp.lam_gamma * gam @ gam + hp.lam_omega * om @ om + lam_b * beta * beta)
        rh, ra = w * (yh - lh), w * (ya - la)
        g = np.zeros_like(x)
        g[0] = rh.sum() + ra.sum()
        g[1] = rh.sum()
        g[2:2 + C] = np.bincount(c, rh + ra, C)
        g[2 + C:2 + 2 * C] = np.bincount(c, rh, C)
        dg = 0.5 * (rh - ra)
        g[2 + 2 * C:2 + 2 * C + K] = np.bincount(ik, dg, K) - np.bincount(jk, dg, K)
        do = 0.5 * (rh + ra)
        g[2 + 2 * C + K:2 + 2 * C + 2 * K] = np.bincount(ik, do, K) + np.bincount(jk, do, K)
        g[-1] = np.sum(dd * (rh - ra))
        g = -g
        g[2:2 + C] += hp.lam_nu * nu
        g[2 + C:2 + 2 * C] += hp.lam_eta * et
        g[2 + 2 * C:2 + 2 * C + K] += hp.lam_gamma * gam
        g[2 + 2 * C + K:2 + 2 * C + 2 * K] += hp.lam_omega * om
        g[-1] += lam_b * beta
        return -ll + pen, g

    x_ini = np.zeros(n_parametros(d, hp))
    x_ini[0] = math.log(max(1e-3, float(np.average((yh + ya) / 2, weights=w))))  # começa no nível médio de gols
    return fg, x_ini


def ajustar(d: DadosV1, hp: HP, n_tr: int, R: float, x0: np.ndarray | None = None, max_iter: int = 60) -> np.ndarray:
    """Estima θ com os n_tr primeiros jogos (todos anteriores a R). Warm start com `x0` quando dado."""
    fg, x_ini = construir_fg(d, hp, n_tr, R)
    return lbfgs(fg, x_ini if x0 is None else x0, max_iter=max_iter)


def prever_lambdas(d: DadosV1, hp: HP, x: np.ndarray, idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """λ_casa e λ_fora das partidas `idx` com o vetor de parâmetros `x`. Times nunca vistos têm γ = ω = 0 (liga média)."""
    C, K = _tamanhos(d, hp)
    mu0, h0, nu, et, gam, om = _desempacotar(x, C, K)
    ik, jk = (d.hk[idx], d.ak[idx]) if hp.compartilhado else (d.hk_c[idx], d.ak_c[idx])
    fonte = d.desc_c if (hp.descanso_centrado and d.desc_c is not None) else d.desc
    s = 0.5 * (gam[ik] - gam[jk]) + (x[-1] * fonte[idx] if (fonte is not None and hp.usa_descanso) else 0.0)
    o = 0.5 * (om[ik] + om[jk])
    base = mu0 + nu[d.comp[idx]] + o
    lh = np.exp(np.clip(base + h0 + et[d.comp[idx]] + s, ETA_MIN, ETA_MAX))
    la = np.exp(np.clip(base - s, ETA_MIN, ETA_MAX))
    return np.clip(lh, LAMBDA_MIN, LAMBDA_MAX), np.clip(la, LAMBDA_MIN, LAMBDA_MAX)


def distribuicao_placar(lh: np.ndarray, la: np.ndarray, rho: np.ndarray | float | None = None) -> np.ndarray:
    """
    ÚNICO ponto que converte λ em probabilidades de placar (n × 11 × 11, 0..10 gols, normalizada).
    rho=None: Poisson independente. Com `rho` (ρ de Dixon-Coles): multiplica os 4 placares baixos por τ e renormaliza:
        τ(0,0) = 1 − λ_c·λ_f·ρ ;  τ(0,1) = 1 + λ_c·ρ ;  τ(1,0) = 1 + λ_f·ρ ;  τ(1,1) = 1 − ρ ;  τ = 1 nos demais.
    ρ < 0 aumenta 0×0 e 1×1 e diminui 1×0 e 0×1 (mais empates baixos); ρ > 0 faz o inverso.
    """
    m = v0c.matriz(lh, la, normalizar=False)
    if rho is not None:
        r = np.broadcast_to(np.asarray(rho, dtype=float), np.shape(lh))
        tau = np.ones_like(m)
        tau[:, 0, 0] = 1.0 - lh * la * r
        tau[:, 0, 1] = 1.0 + lh * r
        tau[:, 1, 0] = 1.0 + la * r
        tau[:, 1, 1] = 1.0 - r
        m = m * np.maximum(tau, 1e-9)
    return m / m.sum(axis=(1, 2), keepdims=True)


RHO_GRADE = np.round(np.arange(-0.20, 0.2001, 0.005), 4)  # ρ de Dixon-Coles costuma ficar entre −0,15 e +0,05 na literatura


def estimar_rho(d: DadosV1, hp: HP, x: np.ndarray, n_tr: int, R: float) -> float:
    """
    ρ de Dixon-Coles por máxima verossimilhança PERFILADA: com os λ já ajustados, escolhe o ρ da grade que maximiza
    Σ w·log τ sobre os jogos de placar baixo (os únicos em que τ ≠ 1), usando os mesmos pesos (decaimento) do ajuste.
    Só usa jogos de treino (anteriores a R). Sem jogos de placar baixo suficientes (< 50), devolve 0.
    """
    sl = slice(0, n_tr)
    w, _, _ = pesos_e_alvos(d, hp, n_tr, R)
    lh, la = prever_lambdas(d, hp, x, np.arange(n_tr))
    h, a = d.gh[sl], d.ga[sl]
    baixo = (h <= 1) & (a <= 1)
    if baixo.sum() < 50:
        return 0.0
    lh, la, h, a, w = lh[baixo], la[baixo], h[baixo], a[baixo], w[baixo]
    melhor, rho_melhor = -np.inf, 0.0
    for r in RHO_GRADE:
        tau = np.where((h == 0) & (a == 0), 1 - lh * la * r, np.where((h == 0) & (a == 1), 1 + lh * r, np.where((h == 1) & (a == 0), 1 + la * r, 1 - r)))
        if np.any(tau <= 1e-6):
            continue
        ll = np.sum(w * np.log(tau))
        if ll > melhor:
            melhor, rho_melhor = ll, float(r)
    return rho_melhor


#: Limites das flags de confiança na previsão (decisão R4 do usuário).
LIMITE_BAIXA_CONFIANCA = 4   # menos de 4 jogos de treino (qualquer competição) em algum dos times
LIMITE_SEM_HISTORICO = 0     # 0 jogos: o time entra com a "liga média" (γ = ω = 0)


def flags_confianca(n_casa: np.ndarray, n_fora: np.ndarray) -> dict:
    """Flags que a tela pode mostrar: `baixa_confianca` (algum time < 4 jogos) e `sem_historico` (algum time com 0 jogos)."""
    n_casa, n_fora = np.asarray(n_casa), np.asarray(n_fora)
    menor = np.minimum(n_casa, n_fora)
    return {"n_jogos_casa": n_casa, "n_jogos_fora": n_fora,
            "baixa_confianca": menor < LIMITE_BAIXA_CONFIANCA, "sem_historico": menor <= LIMITE_SEM_HISTORICO}


def contagem_jogos(d: DadosV1, n_tr: int, idx: np.ndarray, compartilhado: bool = True) -> np.ndarray:
    """Menor nº de jogos de treino (qualquer competição) entre os dois times de cada partida em `idx`."""
    n_c, n_f = contagem_por_time(d, n_tr, idx)
    return np.minimum(n_c, n_f)


def contagem_por_time(d: DadosV1, n_tr: int, idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nº de jogos de treino (qualquer competição) do mandante e do visitante de cada partida em `idx`."""
    K = d.n_team
    cont = np.bincount(d.hk[:n_tr], minlength=K) + np.bincount(d.ak[:n_tr], minlength=K)
    return cont[d.hk[idx]], cont[d.ak[idx]]
