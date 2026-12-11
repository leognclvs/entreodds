"""Estudo de ML, passo 3: TRIAGEM no desenvolvimento (H91 + pré-registro v2, H104; o v1 da H99 foi uma tentativa abortada por falha técnica, sem resultados).
Única mudança do v2 no desenho: jogo com PLACAR INVÁLIDO (`validador_placar.py`) sai do treino e da avaliação, em todos os blocos e candidatos.

Roda no ambiente isolado:  ...\\ml_experimentos\\Scripts\\python.exe ml/passo3_triagem.py <modo>   (a partir de backend-eo/experimentos)
Modos (só o último treina com dados reais, e só depois da autorização do usuário):
  --checar-entradas        confere as entradas (valores finitos, domínio) depois do filtro; NÃO treina.
  --listas                 escreve ml/triagem_listas.csv (jogo, bloco, papel) e imprime os hashes; NÃO treina.
  --paridade-referencias   perdas das REFERÊNCIAS (Elo, v1, Poisson-liga) nos jogos de liga, para conferir com o passo 1; NÃO treina candidato.
  --sintetico              pipeline completo sobre dados SINTÉTICOS (sorteados), só para provar que o código roda; não lê nenhum dado real.
  --executar               a triagem única. Recusa rodar se o hash deste arquivo, da tabela de dados, das listas ou do adendo diferir do registrado em
                           docs/PREREGISTRO_TRIAGEM_ML_V2.md, se faltar o registro ou se já existir ml/saida_triagem.json (execução única).

Desenho (tudo fixado em docs/PREREGISTRO_TRIAGEM_ML_V2.md, que mantém o do v1, e docs/ADENDO_TRIAGEM_ML.md):
  * Candidatos: C-LR (regressão logística L2; para o placar, regressão de Poisson L2 com a mesma força de regularização), C-GB (HistGradientBoosting), C-NN (rede
    de 16 unidades, só termômetro no 1X2, nunca sobrevive). Mercados: 1X2, placar exato, Over 2,5, Ambos Marcam. Referências: 1X2 Elo; placar v1; Over 2,5 v1; BTTS Poisson-liga.
  * Walk-forward: a cada 30 dias dentro de cada bloco (O1, O2, O3) o modelo é re-treinado só com jogos de data < início do período − 1 dia.
    Hiperparâmetros escolhidos UMA vez por bloco, na janela de 180 dias imediatamente anterior ao bloco (nunca nele).
  * Decisão: descarte D1 a D3 do adendo (jogos de liga, IC95% por bootstrap em pares); D4 = auditoria de integridade desta execução.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.metrics import log_loss
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from validador_placar import motivo_jogo  # noqa: E402  (módulo coberto por HASH_VALIDADOR)
DOCS = AQUI.parents[2] / "docs"
TABELA = AQUI / "dados_ml" / "variaveis_finais.csv"

# ---------------- parâmetros fixados (não mudam depois de ver resultado) ----------------
SEMENTE = 20261126
ATRASO = pd.Timedelta(days=1)
RETREINO = pd.Timedelta(days=30)
JANELA_HP = pd.Timedelta(days=180)
BLOCOS = {"O1": ("2025-08-01", "2026-02-01"), "O2": ("2026-02-01", "2026-07-01"), "O3": ("2026-07-01", "2026-10-05")}
GRADE = {"lr_C": [0.01, 0.1, 1.0], "gb_profundidade": [2, 3], "nn_alpha": [0.001, 0.01]}
GB = {"learning_rate": 0.05, "max_iter_max": 300, "min_iter": 20, "min_samples_leaf": 100, "l2_regularization": 1.0, "fracao_validacao_recente": 0.15}
NN_UNIDADES = 16
MIN_TREINO = 300                       # menos linhas de treino que isto: o período não é avaliado
GOLS_MAX = 10
GANHO_MIN = {"1x2": 0.010, "placar": 0.020, "over25": 0.003, "btts": 0.003}
REFERENCIA = {"1x2": "Elo", "placar": "v1", "over25": "v1", "btts": "Poisson-liga"}
BOOT, NIVEL_IC = 2000, 0.95
D3_ECE, D3_RAZAO = 0.01, (0.95, 1.05)
MAIORIA = 2                            # "2 dos 3 blocos" (e "2 dos 2" na sensibilidade)
PODER = 0.80
CANDIDATOS = ("C-LR", "C-GB")
MERCADOS = ("1x2", "placar", "over25", "btts")
OBRIG_V1 = ["v1d_lh", "v1d_la", "pl1d_lh", "pl1d_la", "elo_c", "elo_e", "elo_f"]


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------- dados e variáveis ----------------
def carregar(caminho=TABELA) -> pd.DataFrame:
    d = pd.read_csv(caminho)
    d["data"] = pd.to_datetime(d["date"], utc=True)
    d = d.sort_values(["data", "match_id"]).reset_index(drop=True)
    return filtrar_validos(d)


def filtrar_validos(d: pd.DataFrame) -> pd.DataFrame:
    """Regra do v2: jogo com placar inválido sai de TUDO (treino, escolha de hiperparâmetros, avaliação, sensibilidade e auditoria). Os excluídos ficam em `d.attrs`."""
    motivos = [motivo_jogo(c, f) for c, f in zip(d["home_score"], d["away_score"])]
    ruim = np.array([m is not None for m in motivos])
    fora = [{"match_id": r.match_id, "data": r.date, "tipo": r.tipo, "bloco": r.bloco, "placar": f"{r.home_score} x {r.away_score}", "motivo": m}
            for r, m in zip(d[ruim].itertuples(), [m for m in motivos if m is not None])]
    limpo = d[~ruim].reset_index(drop=True)
    limpo.attrs["excluidos_placar_invalido"] = fora
    return limpo


def construir_X(d: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=d.index)
    for c in ("elo_c", "elo_e", "elo_f"):
        X["l_" + c] = np.log(np.clip(d[c], 1e-6, None))
    for c in ("pl1d_lh", "pl1d_la", "v1d_lh", "v1d_la"):
        X["l_" + c] = np.log(np.clip(d[c], 0.05, None))
    for lado in ("home", "away"):
        for c in ("pts5", "gf5", "ga5", "pts5_loc", "gf5_loc", "ga5_loc", "xgf5", "shots5"):
            X[f"{lado}_{c}"] = d[f"{lado}_{c}"]
        X[f"{lado}_rest"] = np.log1p(d[f"{lado}_rest"].clip(0, 30))
        X[f"{lado}_n_prior"] = np.log1p(d[f"{lado}_n_prior"])
    X["tipo_misto"] = (d["tipo"] == "misto").astype(float)
    X["tipo_copa"] = (d["tipo"] == "copa").astype(float)
    return X


def indicadores_falta(X: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({f"{l}_falta_{k}": X[f"{l}_{c}"].isna().astype(float) for l in ("home", "away") for k, c in (("forma", "pts5"), ("loc", "pts5_loc"), ("xg", "xgf5"), ("chutes", "shots5"), ("rest", "rest"))})


def preparar_lr(Xtr: pd.DataFrame, Xte: pd.DataFrame):
    """Média do TREINO no lugar do ausente + indicadores de ausência + padronização (ajustada só no treino)."""
    mu = Xtr.mean()
    A = pd.concat([Xtr.fillna(mu), indicadores_falta(Xtr)], axis=1)
    B = pd.concat([Xte.fillna(mu), indicadores_falta(Xte)], axis=1)
    sc = StandardScaler().fit(A.values)
    return sc.transform(A.values), sc.transform(B.values)


def alvos(d: pd.DataFrame) -> dict:
    hs, as_ = d["home_score"].values.astype(int), d["away_score"].values.astype(int)
    return {"hs": hs, "as": as_, "y1x2": np.where(hs > as_, 0, np.where(hs == as_, 1, 2)), "over25": ((hs + as_) >= 3).astype(int), "btts": ((hs >= 1) & (as_ >= 1)).astype(int)}


# ---------------- matriz de placares e perdas (mesma convenção do passo 1) ----------------
def matriz(lh, la):
    k = np.arange(GOLS_MAX + 1)
    ph = poisson.pmf(k[None, :], np.asarray(lh, float)[:, None])
    pa = poisson.pmf(k[None, :], np.asarray(la, float)[:, None])
    return ph[:, :, None] * pa[:, None, :]


def probs_da_matriz(lh, la):
    M = matriz(lh, la)
    gc, gf = np.indices((GOLS_MAX + 1, GOLS_MAX + 1))
    p = np.stack([M[:, gc > gf].sum(1), M[:, gc == gf].sum(1), M[:, gc < gf].sum(1)], axis=1)
    return M, p / p.sum(1, keepdims=True), M[:, (gc + gf) >= 3].sum(1), M[:, (gc >= 1) & (gf >= 1)].sum(1)


def perda_placar(lh, la, hs, as_):
    M = matriz(lh, la)
    i = np.arange(len(hs))
    return -np.log(np.clip(M[i, np.minimum(hs, GOLS_MAX), np.minimum(as_, GOLS_MAX)], 1e-12, None))


def ll_1x2(p, y):
    return -np.log(np.clip(p[np.arange(len(y)), y], 1e-12, None))


def rps_1x2(p, y):
    o = np.eye(3)[y]
    return 0.5 * (((p[:, 0] - o[:, 0]) ** 2) + (((p[:, 0] + p[:, 1]) - (o[:, 0] + o[:, 1])) ** 2))


def ece(p, y, bins=10):
    p, y = np.asarray(p, float).ravel(), np.asarray(y, float).ravel()
    partes = np.array_split(np.argsort(p, kind="stable"), bins)
    return float(sum(len(ix) / len(p) * abs(p[ix].mean() - y[ix].mean()) for ix in partes if len(ix)))


# ---------------- modelos ----------------
def _fab_gb_clf(prof, k):
    return HistGradientBoostingClassifier(max_iter=k, learning_rate=GB["learning_rate"], max_depth=prof, min_samples_leaf=GB["min_samples_leaf"], l2_regularization=GB["l2_regularization"], early_stopping=False, random_state=SEMENTE)


def _fab_gb_reg(prof, k):
    return HistGradientBoostingRegressor(loss="poisson", max_iter=k, learning_rate=GB["learning_rate"], max_depth=prof, min_samples_leaf=GB["min_samples_leaf"], l2_regularization=GB["l2_regularization"], early_stopping=False, random_state=SEMENTE)


def _melhor_iteracao(fab, X, y, clf):
    """Parada antecipada no passado recente: ajusta nos 85% mais antigos e escolhe o nº de árvores pela perda nos 15% mais recentes (X em ordem de data)."""
    k = int(len(X) * (1 - GB["fracao_validacao_recente"]))
    m = fab(GB["max_iter_max"]).fit(X[:k], y[:k])
    if clf:
        perdas = [log_loss(y[k:], p, labels=[0, 1, 2]) for p in m.staged_predict_proba(X[k:])]
    else:
        perdas = [float(np.mean(np.clip(mu, 1e-9, None) - y[k:] * np.log(np.clip(mu, 1e-9, None)))) for mu in m.staged_predict(X[k:])]
    return max(GB["min_iter"], int(np.argmin(perdas)) + 1)


def gb_clf(X, y, Xte, prof):
    k = _melhor_iteracao(lambda it: _fab_gb_clf(prof, it), X, y, True)
    return _fab_gb_clf(prof, k).fit(X, y).predict_proba(Xte)


def gb_reg(X, y, Xte, prof):
    k = _melhor_iteracao(lambda it: _fab_gb_reg(prof, it), X, y, False)
    return np.clip(_fab_gb_reg(prof, k).fit(X, y).predict(Xte), 0.05, 8.0)


def lr_clf(A, y, B, C, classes=(0, 1, 2)):
    m = LogisticRegression(C=C, max_iter=3000).fit(A, y)
    p = np.zeros((len(B), len(classes)))
    p[:, [list(classes).index(c) for c in m.classes_]] = m.predict_proba(B)
    return p


def lr_pois(A, y, B, C):
    return np.clip(PoissonRegressor(alpha=1.0 / (C * len(A)), max_iter=2000).fit(A, y).predict(B), 0.05, 8.0)


def nn_clf(A, y, B, alfa):
    m = MLPClassifier(hidden_layer_sizes=(NN_UNIDADES,), alpha=alfa, max_iter=800, random_state=SEMENTE).fit(A, y)
    p = np.zeros((len(B), 3))
    p[:, list(m.classes_)] = m.predict_proba(B)
    return p


def ajustar_prever(Xtr, ytr, Xte, hp, so_lr_gb=False):
    """Todos os candidatos num treino. Devolve as previsões para as linhas de teste."""
    A, B = preparar_lr(Xtr, Xte)
    Xn, Xt = Xtr.values, Xte.values
    sai = {}
    sai["LR_1x2"] = lr_clf(A, ytr["y1x2"], B, hp["lr_C_1x2"])
    sai["LR_over25"] = lr_clf(A, ytr["over25"], B, hp["lr_C_over25"], (0, 1))[:, 1]
    sai["LR_btts"] = lr_clf(A, ytr["btts"], B, hp["lr_C_btts"], (0, 1))[:, 1]
    sai["LR_lam"] = np.stack([lr_pois(A, ytr["hs"], B, hp["lr_C_placar"]), lr_pois(A, ytr["as"], B, hp["lr_C_placar"])], axis=1)
    sai["GB_1x2"] = gb_clf(Xn, ytr["y1x2"], Xt, hp["gb_prof_1x2"])
    sai["GB_lam"] = np.stack([gb_reg(Xn, ytr["hs"], Xt, hp["gb_prof_placar"]), gb_reg(Xn, ytr["as"], Xt, hp["gb_prof_placar"])], axis=1)
    if not so_lr_gb:
        sai["NN_1x2"] = nn_clf(A, ytr["y1x2"], B, hp["nn_alpha"])
    return sai


def escolher_hp(d, X, inicio):
    """Hiperparâmetros do bloco: treina em jogos < inicio − 180 d − 1 d e mede na janela [inicio − 180 d, inicio − 1 d). Nunca olha o bloco."""
    v0 = inicio - JANELA_HP
    ok = d[OBRIG_V1].notna().all(axis=1)
    tr = (d["data"] < v0 - ATRASO) & ok
    va = (d["data"] >= v0) & (d["data"] < inicio - ATRASO) & ok
    Ytr, Yva = {k: v[tr.values] for k, v in alvos(d).items()}, {k: v[va.values] for k, v in alvos(d).items()}
    Xtr, Xva = X[tr], X[va]
    A, B = preparar_lr(Xtr, Xva)
    hp = {}

    def melhor(cands, f):
        perdas = [f(c) for c in cands]
        return cands[int(np.argmin(perdas))], perdas

    reg = {}
    hp["lr_C_1x2"], reg["lr_1x2"] = melhor(GRADE["lr_C"], lambda C: float(log_loss(Yva["y1x2"], lr_clf(A, Ytr["y1x2"], B, C), labels=[0, 1, 2])))
    hp["lr_C_over25"], reg["lr_over25"] = melhor(GRADE["lr_C"], lambda C: float(log_loss(Yva["over25"], lr_clf(A, Ytr["over25"], B, C, (0, 1))[:, 1], labels=[0, 1])))
    hp["lr_C_btts"], reg["lr_btts"] = melhor(GRADE["lr_C"], lambda C: float(log_loss(Yva["btts"], lr_clf(A, Ytr["btts"], B, C, (0, 1))[:, 1], labels=[0, 1])))
    hp["lr_C_placar"], reg["lr_placar"] = melhor(GRADE["lr_C"], lambda C: float(perda_placar(lr_pois(A, Ytr["hs"], B, C), lr_pois(A, Ytr["as"], B, C), Yva["hs"], Yva["as"]).mean()))
    hp["gb_prof_1x2"], reg["gb_1x2"] = melhor(GRADE["gb_profundidade"], lambda p: float(log_loss(Yva["y1x2"], gb_clf(Xtr.values, Ytr["y1x2"], Xva.values, p), labels=[0, 1, 2])))
    hp["gb_prof_placar"], reg["gb_placar"] = melhor(GRADE["gb_profundidade"], lambda p: float(perda_placar(gb_reg(Xtr.values, Ytr["hs"], Xva.values, p), gb_reg(Xtr.values, Ytr["as"], Xva.values, p), Yva["hs"], Yva["as"]).mean()))
    hp["nn_alpha"], reg["nn_1x2"] = melhor(GRADE["nn_alpha"], lambda a: float(log_loss(Yva["y1x2"], nn_clf(A, Ytr["y1x2"], B, a), labels=[0, 1, 2])))
    hp["_perdas_validacao"] = reg
    hp["_janela"] = [str(v0.date()), str((inicio - ATRASO).date()), int(tr.sum()), int(va.sum())]
    return hp


def um_periodo(d, X, Y, t, fim, bloco, hp, so_hp_passado=False, so_lr_gb=False, atraso=ATRASO):
    """UM re-treino: treino = jogos de data < t − atraso (com v1); teste = jogos do bloco com data em [t, fim). Único caminho de código do treino
    (a auditoria D4 usa esta mesma função; só ela aceita um `atraso` negativo, para o controle negativo)."""
    tr = (d["data"] < t - atraso) & d[OBRIG_V1].notna().all(axis=1)
    if so_hp_passado:
        tr &= d["v1d_hp_origem"] == "hp_so_passado"
    te = ((d["data"] >= t) & (d["data"] < fim) & (d["bloco"] == bloco)).values
    info = {"bloco": bloco, "inicio": str(t.date()), "treino": int(tr.sum()), "teste": int(te.sum())}
    if tr.sum() < MIN_TREINO or not te.any():
        info["avaliado"] = False
        return te, None, info
    assert d.loc[tr, "data"].max() < t - atraso, "treino com jogo posterior ao corte − 1 dia (D4)"
    if atraso >= ATRASO:
        assert not (tr.values & te).any(), "jogo de teste dentro do treino (D4)"
    sai = ajustar_prever(X[tr], {k: v[tr.values] for k, v in Y.items()}, X[te], hp, so_lr_gb=so_lr_gb)
    info["treino_ate"] = str(d.loc[tr, "data"].max().date())
    return te, sai, info


def walk_forward(d, X, blocos, hp_fixos=None, so_hp_passado=False, so_lr_gb=False):
    """Previsões para todos os jogos dos blocos, re-treinando a cada 30 dias dentro de cada bloco."""
    Y = alvos(d)
    n = len(d)
    pred = {k: np.full((n,) + s, np.nan) for k, s in {"LR_1x2": (3,), "LR_over25": (), "LR_btts": (), "LR_lam": (2,), "GB_1x2": (3,), "GB_lam": (2,), "NN_1x2": (3,)}.items()}
    hps, periodos = {}, []
    for b in blocos:
        ini, fim_b = (pd.Timestamp(x, tz="UTC") for x in BLOCOS[b])
        hp = hp_fixos[b] if hp_fixos is not None else escolher_hp(d, X, ini)
        hps[b] = hp
        t = ini
        while t < fim_b:
            fim = min(t + RETREINO, fim_b)
            te, sai, info = um_periodo(d, X, Y, t, fim, b, hp, so_hp_passado, so_lr_gb)
            periodos.append(info)
            if sai is not None:
                for k, v in sai.items():
                    pred[k][te] = v
            t = fim
    return pred, hps, periodos


# ---------------- avaliação ----------------
def objetos_mercado(d, pred):
    """Para cada (candidato, mercado) e para cada referência: perda por jogo, probabilidades para a calibração e λ total."""
    Y = alvos(d)
    hs, as_ = Y["hs"], Y["as"]
    ref_v1 = probs_da_matriz(d["v1d_lh"].values, d["v1d_la"].values)
    ref_pl = probs_da_matriz(d["pl1d_lh"].values, d["pl1d_la"].values)
    elo = d[["elo_c", "elo_e", "elo_f"]].values
    elo = elo / elo.sum(1, keepdims=True)

    def do_lam(lam):
        return probs_da_matriz(lam[:, 0], lam[:, 1]), perda_placar(lam[:, 0], lam[:, 1], hs, as_), lam.sum(1)

    out = {"ref": {}, "C-LR": {}, "C-GB": {}, "C-NN": {}}
    out["ref"]["1x2"] = {"loss": ll_1x2(elo, Y["y1x2"]), "P": elo, "rps": rps_1x2(elo, Y["y1x2"])}
    out["ref"]["placar"] = {"loss": perda_placar(d["v1d_lh"].values, d["v1d_la"].values, hs, as_), "lam": d["v1d_lh"].values + d["v1d_la"].values}
    out["ref"]["over25"] = {"loss": (ref_v1[2] - Y["over25"]) ** 2, "p": ref_v1[2]}
    out["ref"]["btts"] = {"loss": (ref_pl[3] - Y["btts"]) ** 2, "p": ref_pl[3]}
    P = pred["LR_1x2"]
    out["C-LR"]["1x2"] = {"loss": ll_1x2(P, Y["y1x2"]), "P": P, "rps": rps_1x2(P, Y["y1x2"])}
    (_, _, mo, mb), lp, lt = do_lam(pred["LR_lam"])
    out["C-LR"]["placar"] = {"loss": lp, "lam": lt}
    out["C-LR"]["over25"] = {"loss": (pred["LR_over25"] - Y["over25"]) ** 2, "p": pred["LR_over25"]}
    out["C-LR"]["btts"] = {"loss": (pred["LR_btts"] - Y["btts"]) ** 2, "p": pred["LR_btts"]}
    P = pred["GB_1x2"]
    out["C-GB"]["1x2"] = {"loss": ll_1x2(P, Y["y1x2"]), "P": P, "rps": rps_1x2(P, Y["y1x2"])}
    (_, _, mo, mb), lp, lt = do_lam(pred["GB_lam"])
    out["C-GB"]["placar"] = {"loss": lp, "lam": lt}
    out["C-GB"]["over25"] = {"loss": (mo - Y["over25"]) ** 2, "p": mo}
    out["C-GB"]["btts"] = {"loss": (mb - Y["btts"]) ** 2, "p": mb}
    P = pred["NN_1x2"]
    out["C-NN"]["1x2"] = {"loss": ll_1x2(P, Y["y1x2"]), "P": P, "rps": rps_1x2(P, Y["y1x2"])}
    return out, Y


def ic_bootstrap(dif):
    rng = np.random.default_rng(SEMENTE)
    idx = rng.integers(0, len(dif), size=(BOOT, len(dif)))
    m = dif[idx].mean(1)
    a = (1 - NIVEL_IC) / 2
    return float(np.quantile(m, a)), float(np.quantile(m, 1 - a))


def n_min(sd, ganho, k_testes):
    return int(np.ceil(((norm.ppf(1 - 0.05 / k_testes / 2) + norm.ppf(PODER)) * sd / ganho) ** 2))


def calibracao(obj, mercado, Y, m):
    if mercado == "1x2":
        P = obj["P"][m]
        return ece(P.ravel(), np.eye(3)[Y["y1x2"][m]].ravel())
    if mercado == "placar":
        return float(obj["lam"][m].mean() / (Y["hs"][m] + Y["as"][m]).mean())
    return ece(obj["p"][m], Y["over25" if mercado == "over25" else "btts"][m])


def comparar(cand, ref, mercado, Y, bloco, liga, blocos):
    """Diferença candidato − referência (negativa = candidato melhor) nos jogos de liga, por bloco e no agregado; critérios D1 a D3."""
    dif = cand["loss"] - ref["loss"]
    res = {"blocos": {}}
    fav = 0
    d1 = 0
    for b in blocos:
        m = liga & (bloco == b)
        lo, hi = ic_bootstrap(dif[m])
        res["blocos"][b] = {"n": int(m.sum()), "media": float(dif[m].mean()), "ic95": [lo, hi]}
        fav += int(dif[m].mean() < 0)
        d1 += int(lo > 0)
    m = liga & np.isin(bloco, list(blocos))
    media, sd = float(dif[m].mean()), float(dif[m].std(ddof=1))
    se = sd / np.sqrt(m.sum())
    lo, hi = ic_bootstrap(dif[m])
    res.update({"n_liga": int(m.sum()), "media": media, "desvio": sd, "erro_padrao": se, "z_padronizado": float(-media / se), "ic95": [lo, hi],
                "blocos_favoraveis": fav, "n_min_1_teste": n_min(sd, GANHO_MIN[mercado], 1), "n_min_2_testes": n_min(sd, GANHO_MIN[mercado], 2)})
    d1_ = d1 >= MAIORIA
    d2_ = (media > -0.5 * GANHO_MIN[mercado]) and (fav < MAIORIA)
    e_c, e_r = calibracao(cand, mercado, Y, m), calibracao(ref, mercado, Y, m)
    if mercado == "placar":
        d3_ = not (D3_RAZAO[0] <= e_c <= D3_RAZAO[1])
        res["calibracao"] = {"razao_gols_candidato": e_c, "razao_gols_referencia": e_r}
    else:
        d3_ = (e_c - e_r) > D3_ECE
        res["calibracao"] = {"ece_candidato": e_c, "ece_referencia": e_r}
    res.update({"D1": bool(d1_), "D2": bool(d2_), "D3": bool(d3_), "descartado": bool(d1_ or d2_ or d3_)})
    return res


def avaliar(d, pred, blocos):
    sel = d["bloco"].isin(list(blocos)).values
    dd = d[sel].reset_index(drop=True)
    pp = {k: v[sel] for k, v in pred.items()}
    for k in ("LR_1x2", "LR_lam", "LR_over25", "LR_btts", "GB_1x2", "GB_lam"):
        assert not np.isnan(pp[k]).any(), f"período sem previsão em {k}: treino insuficiente (MIN_TREINO)"
    obj, Y = objetos_mercado(dd, pp)
    liga = (dd["tipo"] == "liga").values
    bloco = dd["bloco"].values
    saida = {}
    for c in ("C-LR", "C-GB"):
        for mk in MERCADOS:
            r = comparar(obj[c][mk], obj["ref"][mk], mk, Y, bloco, liga, blocos)
            dif = obj[c][mk]["loss"] - obj["ref"][mk]["loss"]
            r["todos_os_tipos_media"] = float(dif.mean())
            r["por_tipo_media"] = {t: float(dif[(dd["tipo"] == t).values].mean()) for t in ("liga", "misto", "copa") if (dd["tipo"] == t).any()}
            saida[f"{c}|{mk}"] = r
    # termômetro (descritivo, nunca sobrevive)
    dn = obj["C-NN"]["1x2"]["loss"] - obj["ref"]["1x2"]["loss"]
    saida["C-NN|1x2 (termômetro)"] = {"media_liga": float(dn[liga].mean()), "media_todos": float(dn.mean()), "por_bloco": {b: float(dn[liga & (bloco == b)].mean()) for b in blocos}}
    # descritivo: RPS do 1X2
    saida["rps_1x2_liga"] = {c: float(obj[c]["1x2"]["rps"][liga].mean()) for c in ("C-LR", "C-GB")} | {"Elo": float(obj["ref"]["1x2"]["rps"][liga].mean())}
    # descritivo: perdas médias absolutas (liga)
    saida["perda_media_liga"] = {f"{c}|{mk}": float(obj[c][mk]["loss"][liga].mean()) for c in ("C-LR", "C-GB") for mk in MERCADOS} | {f"ref {REFERENCIA[mk]}|{mk}": float(obj["ref"][mk]["loss"][liga].mean()) for mk in MERCADOS}
    return saida, obj, dd


def finalistas(saida):
    cand = []
    for mk in MERCADOS:
        vivos = [(c, saida[f"{c}|{mk}"]) for c in CANDIDATOS if not saida[f"{c}|{mk}"]["descartado"]]
        if not vivos:
            continue
        vivos.sort(key=lambda t: (-round(t[1]["z_padronizado"], 9), CANDIDATOS.index(t[0])))      # mais favorável primeiro; empate: C-LR antes de C-GB
        cand.append({"mercado": mk, "candidato": vivos[0][0], "z_padronizado": vivos[0][1]["z_padronizado"], "media": vivos[0][1]["media"], "desvio": vivos[0][1]["desvio"],
                     "n_min_1_teste": vivos[0][1]["n_min_1_teste"], "n_min_2_testes": vivos[0][1]["n_min_2_testes"]})
    cand.sort(key=lambda t: -t["z_padronizado"])
    return cand[:2], cand


# ---------------- D4: integridade desta execução ----------------
HP_AUDITORIA = {"lr_C_1x2": 0.1, "lr_C_over25": 0.1, "lr_C_btts": 0.1, "lr_C_placar": 0.1, "gb_prof_1x2": 2, "gb_prof_placar": 2, "nn_alpha": 0.01}


def auditoria_integridade(d, X, t):
    """Usa o MESMO `um_periodo` do treino real, com hiperparâmetros fixos, no primeiro período do bloco O2. (1) embaralhar os resultados de todos os jogos com
    data ≥ t − 1 dia não pode mudar nenhuma previsão do período (C-LR e C-GB); (2) controle positivo: embaralhar o TREINO tem de mudar; (3) controle negativo:
    deixar entrar 7 dias do futuro no treino tem de mudar (prova que o teste enxerga vazamento)."""
    Y0 = alvos(d)
    fim = t + RETREINO
    rng = np.random.default_rng(SEMENTE)
    chaves = ("LR_1x2", "LR_lam", "GB_1x2", "GB_lam")

    def prever(Y, atraso=ATRASO):
        te, sai, _ = um_periodo(d, X, Y, t, fim, "O2", HP_AUDITORIA, so_lr_gb=True, atraso=atraso)
        return te, sai

    te, base = prever(Y0)
    futuro = np.where((d["data"] >= t - ATRASO).values)[0]
    passado = np.where((d["data"] < t - ATRASO).values)[0]

    def embaralhar(idx):
        Y = {k: v.copy() for k, v in Y0.items()}
        perm = rng.permutation(idx)
        for k in Y:
            Y[k][idx] = Y0[k][perm]
        return Y

    def dif(a, b):
        return float(max(np.abs(a[k] - b[k]).max() for k in chaves))

    r = {"periodo": [str(t.date()), str(fim.date())], "jogos_no_periodo": int(te.sum()),
         "embaralhar_futuro_diferenca_maxima": dif(base, prever(embaralhar(futuro))[1]),
         "controle_positivo_embaralhar_treino": dif(base, prever(embaralhar(passado))[1]),
         "controle_negativo_vazar_7_dias": dif(base, prever(Y0, atraso=-pd.Timedelta(days=7))[1])}
    r["aprovada"] = bool(r["embaralhar_futuro_diferenca_maxima"] < 1e-12 and r["controle_positivo_embaralhar_treino"] > 1e-4 and r["controle_negativo_vazar_7_dias"] > 1e-6)
    return r


# ---------------- sensibilidade S1 (linhas hp_so_passado) ----------------
def decisao_comparavel(saida):
    return {k: {"descartado": v["descartado"], "media": v["media"], "D1": v["D1"], "D2": v["D2"], "D3": v["D3"]} for k, v in saida.items() if "|" in k and "termômetro" not in k}


def sensibilidade_s1(d, X, hps):
    blocos = ("O2", "O3")
    pred_s1, _, per_s1 = walk_forward(d, X, blocos, hp_fixos=hps, so_hp_passado=True, so_lr_gb=True)
    pred_m, _, _ = walk_forward(d, X, blocos, hp_fixos=hps, so_hp_passado=False, so_lr_gb=True)
    pred_s1["NN_1x2"] = pred_m["NN_1x2"] = np.zeros((len(d), 3)) + 1 / 3                     # a rede não entra na sensibilidade
    s1, _, _ = avaliar(d, pred_s1, blocos)
    m2, _, _ = avaliar(d, pred_m, blocos)
    dm, ds = decisao_comparavel(m2), decisao_comparavel(s1)
    mudou = [k for k in dm if dm[k]["descartado"] != ds[k]["descartado"]]
    return {"blocos": list(blocos), "periodos": per_s1, "principal_O2_O3": dm, "s1_O2_O3": ds, "pares_com_decisao_diferente": mudou,
            "regra": "par com decisão diferente entre principal (O2+O3) e S1 (O2+O3) é decidido pela versão S1 (limpa de olhar adiante no hiperparâmetro da v1)"}


# ---------------- orquestração ----------------
def triagem(d, saida_dir, completo=True):
    t0 = time.time()
    X = construir_X(d)
    res = {"codigo_sha256": sha(__file__), "linhas": int(len(d)), "semente": SEMENTE, "excluidos_placar_invalido": d.attrs.get("excluidos_placar_invalido", [])}
    aud = auditoria_integridade(d, X, pd.Timestamp("2026-02-01", tz="UTC"))
    res["D4_auditoria_integridade"] = aud
    pred, hps, periodos = walk_forward(d, X, tuple(BLOCOS))
    res["hiperparametros_por_bloco"] = hps
    res["periodos"] = periodos
    saida, obj, dd = avaliar(d, pred, tuple(BLOCOS))
    res["resultados"] = saida
    fin, ordenados = finalistas(saida)
    res["finalistas"], res["ordem_dos_sobreviventes"] = fin, ordenados
    res["sensibilidade_S1_hp_so_passado"] = sensibilidade_s1(d, X, hps) if completo else None
    res["D4_valida"] = bool(aud["aprovada"])
    res["segundos"] = round(time.time() - t0)
    saida_dir = Path(saida_dir)
    saida_dir.mkdir(parents=True, exist_ok=True)
    (saida_dir / "saida_triagem.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    prev = pd.DataFrame({"match_id": dd["match_id"], "bloco": dd["bloco"], "tipo": dd["tipo"]})
    for k, v in pred.items():
        v = v[d["bloco"].isin(list(BLOCOS)).values]
        for j in range(v.shape[1] if v.ndim == 2 else 1):
            prev[f"{k}_{j}" if v.ndim == 2 else k] = v[:, j] if v.ndim == 2 else v
    prev.to_csv(saida_dir / "triagem_previsoes.csv", index=False)
    return res


def listas(d, destino):
    papel = np.where(d["bloco"].isin(list(BLOCOS)), "avaliacao_e_treino_posterior", "somente_treino")
    out = pd.DataFrame({"match_id": d["match_id"], "data": d["date"], "tipo": d["tipo"], "bloco": d["bloco"], "papel": papel})
    out.to_csv(destino, index=False)
    h = {"arquivo_listas_sha256": sha(destino)}
    for b in ["treino_antes_de_O1", *BLOCOS]:
        ids = sorted(d.loc[d["bloco"] == b, "match_id"])
        h[b] = {"jogos": len(ids), "liga": int(((d["bloco"] == b) & (d["tipo"] == "liga")).sum()), "sha256_ids_ordenados": hashlib.sha256("\n".join(ids).encode()).hexdigest()}
    h["jogos_sem_v1_excluidos_do_treino"] = int(d[OBRIG_V1].isna().any(axis=1).sum())
    h["excluidos_placar_invalido"] = d.attrs.get("excluidos_placar_invalido", [])
    h["validador_sha256"] = sha(AQUI / "validador_placar.py")
    h["grade_e_parametros_sha256"] = hashlib.sha256(json.dumps({"grade": GRADE, "gb": GB, "nn": NN_UNIDADES, "blocos": BLOCOS, "retreino_dias": 30, "janela_hp_dias": 180, "boot": BOOT, "semente": SEMENTE, "ganho_min": GANHO_MIN,
                                                                "d3": [D3_ECE, D3_RAZAO], "min_treino": MIN_TREINO}, sort_keys=True).encode()).hexdigest()
    return h


def sintetico(n=6908, semente=7):
    rng = np.random.default_rng(semente)
    datas = pd.to_datetime(np.sort(rng.integers(pd.Timestamp("2023-07-28").value // 10**9, pd.Timestamp("2026-10-04").value // 10**9, n)), unit="s", utc=True)
    d = pd.DataFrame({"match_id": [f"s{i:05d}" for i in range(n)], "date": datas.strftime("%Y-%m-%dT%H:%M:%S+00:00")})
    d["tipo"] = rng.choice(["liga", "misto", "copa"], n, p=[0.68, 0.2, 0.12])
    d["competition_name"] = "X"
    d["bloco"] = np.select([datas < pd.Timestamp("2025-08-01", tz="UTC"), datas < pd.Timestamp("2026-02-01", tz="UTC"), datas < pd.Timestamp("2026-07-01", tz="UTC")], ["treino_antes_de_O1", "O1", "O2"], "O3")
    forca = rng.normal(0, 0.3, n)
    d["home_score"] = rng.poisson(np.exp(0.3 + forca)); d["away_score"] = rng.poisson(np.exp(0.0 - forca))
    for lado in ("home", "away"):
        d[f"{lado}_rest"] = rng.integers(2, 12, n).astype(float); d[f"{lado}_n_prior"] = rng.integers(0, 60, n).astype(float)
        for c in ("pts5", "gf5", "ga5", "pts5_loc", "gf5_loc", "ga5_loc", "xgf5", "shots5"):
            d[f"{lado}_{c}"] = np.abs(rng.normal(1.4, 0.5, n)); d.loc[rng.random(n) < 0.15, f"{lado}_{c}"] = np.nan
    for c in ("pl1d_lh", "v1d_lh"):
        d[c] = np.exp(0.3 + 0.5 * forca + rng.normal(0, 0.1, n))
    for c in ("pl1d_la", "v1d_la"):
        d[c] = np.exp(0.0 - 0.5 * forca + rng.normal(0, 0.1, n))
    d["v1d_n_jogos"] = 100; d.loc[:55, ["v1d_lh", "v1d_la"]] = np.nan
    d["v1d_hp_origem"] = np.where(d["bloco"] == "treino_antes_de_O1", "hp_com_olhar_adiante", "hp_so_passado")
    e = np.exp(np.stack([0.4 + forca, np.zeros(n), -0.1 - forca], 1)); e /= e.sum(1, keepdims=True)
    d["elo_c"], d["elo_e"], d["elo_f"] = e[:, 0], e[:, 1], e[:, 2]
    d["home_team_id"] = "a"; d["away_team_id"] = "b"
    d["data"] = datas
    d.loc[len(d) // 2, "away_score"] = -1          # um placar inválido de propósito, para exercitar o filtro
    return filtrar_validos(d.reset_index(drop=True))


def paridade_referencias(d):
    X = d[d["bloco"].isin(list(BLOCOS)) & (d["tipo"] == "liga")].reset_index(drop=True)
    Y = alvos(X)
    mv1, mpl = probs_da_matriz(X["v1d_lh"].values, X["v1d_la"].values), probs_da_matriz(X["pl1d_lh"].values, X["pl1d_la"].values)
    elo = X[["elo_c", "elo_e", "elo_f"]].values
    r = {"jogos_liga": int(len(X)),
         "1x2 v1 − Elo (log loss)": float((ll_1x2(mv1[1], Y["y1x2"]) - ll_1x2(elo, Y["y1x2"])).mean()),
         "placar v1 − Poisson-liga (log loss)": float((perda_placar(X["v1d_lh"].values, X["v1d_la"].values, Y["hs"], Y["as"]) - perda_placar(X["pl1d_lh"].values, X["pl1d_la"].values, Y["hs"], Y["as"])).mean()),
         "over25 v1 − Poisson-liga (Brier)": float((((mv1[2] - Y["over25"]) ** 2) - ((mpl[2] - Y["over25"]) ** 2)).mean()),
         "btts v1 − Poisson-liga (Brier)": float((((mv1[3] - Y["btts"]) ** 2) - ((mpl[3] - Y["btts"]) ** 2)).mean()),
         "passo1 (v1 de 3 h, liga): 1x2 / placar / over25 / btts": [-0.0088, -0.0511, -0.0024, 0.0001]}
    return r


def checar_entradas(d):
    """Domínio das entradas usadas por treino e avaliação. Não ajusta nem avalia nenhum modelo."""
    Y = alvos(d)
    X = construir_X(d)
    pool = d["bloco"].isin(list(BLOCOS)).values
    r = {"linhas": int(len(d)), "excluidos": d.attrs.get("excluidos_placar_invalido", []),
         "gols_negativos": int((Y["hs"] < 0).sum() + (Y["as"] < 0).sum()), "gols_acima_de_15": int((Y["hs"] > 15).sum() + (Y["as"] > 15).sum()),
         "infinitos_em_X": int(np.isinf(X.values).sum()), "lambdas_nao_positivos": int((d[["pl1d_lh", "pl1d_la", "v1d_lh", "v1d_la"]] <= 0).sum().sum()),
         "elo_fora_de_0_1": int(((d[["elo_c", "elo_e", "elo_f"]] <= 0) | (d[["elo_c", "elo_e", "elo_f"]] >= 1)).sum().sum()),
         "entradas_obrigatorias_ausentes_no_pool": int(d.loc[pool, OBRIG_V1].isna().sum().sum()), "tipos": sorted(d["tipo"].unique()), "blocos": sorted(d["bloco"].unique()),
         "colunas_X_todas_ausentes": [c for c in X.columns if X[c].isna().all()], "datas_ausentes": int(d["data"].isna().sum())}
    r["aprovado"] = not any(r[k] for k in ("gols_negativos", "gols_acima_de_15", "infinitos_em_X", "lambdas_nao_positivos", "elo_fora_de_0_1", "entradas_obrigatorias_ausentes_no_pool", "colunas_X_todas_ausentes", "datas_ausentes"))
    return r


def verificar_preregistro(d):
    doc = DOCS / "PREREGISTRO_TRIAGEM_ML_V2.md"
    if not doc.exists():
        sys.exit("RECUSADO: docs/PREREGISTRO_TRIAGEM_ML_V2.md não existe (a triagem só roda com o pré-registro assinado).")
    if (AQUI / "saida_triagem.json").exists():
        sys.exit("RECUSADO: ml/saida_triagem.json já existe (a execução é única).")
    txt = doc.read_text(encoding="utf-8")
    h = listas(d, AQUI / "triagem_listas_verificacao.csv")
    esperado = {"CODIGO": sha(__file__), "TABELA": sha(TABELA), "LISTAS": h["arquivo_listas_sha256"], "PARAMETROS": h["grade_e_parametros_sha256"], "ADENDO": sha(DOCS / "ADENDO_TRIAGEM_ML.md"), "VALIDADOR": h["validador_sha256"]}
    for nome, valor in esperado.items():
        if not re.search(rf"HASH_{nome}:\s*{valor}", txt):
            sys.exit(f"RECUSADO: o hash de {nome} ({valor}) não é o registrado em docs/PREREGISTRO_TRIAGEM_ML_V2.md.")
    (AQUI / "triagem_listas_verificacao.csv").unlink()
    print("pré-registro v2 verificado: código, tabela, listas, parâmetros, adendo e validador conferem.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    for nome in ("checar-entradas", "listas", "paridade-referencias", "sintetico", "executar"):
        g.add_argument("--" + nome, action="store_true")
    ap.add_argument("--saida", default=str(AQUI))
    a = ap.parse_args()
    if a.sintetico:
        d = sintetico()
        r = triagem(d, a.saida, completo=True)
        print(json.dumps({k: r[k] for k in ("D4_auditoria_integridade", "finalistas", "segundos", "D4_valida")}, ensure_ascii=False, indent=1, default=str))
        return
    d = carregar()
    if a.checar_entradas:
        print(json.dumps(checar_entradas(d), ensure_ascii=False, indent=1))
    elif a.listas:
        print(json.dumps(listas(d, AQUI / "triagem_listas.csv"), ensure_ascii=False, indent=1))
    elif a.paridade_referencias:
        print(json.dumps(paridade_referencias(d), ensure_ascii=False, indent=1))
    else:
        verificar_preregistro(d)
        r = triagem(d, a.saida)
        print(json.dumps({k: r[k] for k in ("D4_valida", "finalistas", "segundos")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
