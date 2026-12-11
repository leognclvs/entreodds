"""Estudo de ML, passo 1 (H85+): tabela de variáveis, cobertura e desvios reais. NÃO treina candidato nenhum.

Roda no ambiente isolado, a partir de backend-eo/experimentos:  ...\\ml_experimentos\\Scripts\\python.exe ml/passo1_variaveis.py
Lê só CSV: dados/partidas.csv, dados/xg_status.csv, tipos_competicao.csv e ml/cache_csv/*.csv (cópias em CSV dos parquets de resultados anteriores,
geradas uma vez com o Python do projeto, que tem pyarrow). Escreve ml/saida_passo1.json.

Desvios "reais": desvio por jogo da DIFERENÇA de perda entre dois modelos já existentes e competentes (proxy do que será candidato − referência):
  1X2: Elo × v1 (1X2 derivado da matriz de Poisson); placar exato: v1 × Poisson-liga; Over 2,5 (Brier): v1 × Poisson-liga; Ambos Marcam (Brier): v1 × Poisson-liga.
Um candidato de ML recebe Elo, v1 e Poisson-liga como entradas, então tende a diferir MENOS da referência que dois modelos de famílias diferentes: o proxy é conservador (desvio maior, n maior).
"""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm, poisson

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import auditoria_passo0 as a0  # noqa: E402

CACHE = AQUI / "cache_csv"
GOLS_MAX = 10
ALFA_FAMILIA, N_TESTES, PODER = 0.05, 8, 0.80
GANHO = {"1x2": 0.010, "placar": 0.020, "over25": 0.003, "btts": 0.003}


def matriz(lh, la):
    k = np.arange(GOLS_MAX + 1)
    ph = poisson.pmf(k[None, :], np.asarray(lh)[:, None])
    pa = poisson.pmf(k[None, :], np.asarray(la)[:, None])
    return ph[:, :, None] * pa[:, None, :]                    # n × (casa) × (fora)


def mercados(lh, la, hs, as_):
    M = matriz(lh, la)
    n = len(hs)
    i, j = np.arange(n), None
    h = np.minimum(hs, GOLS_MAX).astype(int)
    a = np.minimum(as_, GOLS_MAX).astype(int)
    p_placar = np.clip(M[i, h, a], 1e-12, None)
    gc, gf = np.indices((GOLS_MAX + 1, GOLS_MAX + 1))
    pH = M[:, gc > gf].sum(axis=1); pD = M[:, gc == gf].sum(axis=1); pA = M[:, gc < gf].sum(axis=1)
    p1x2 = np.stack([pH, pD, pA], axis=1)
    p1x2 = p1x2 / p1x2.sum(axis=1, keepdims=True)
    y = np.where(hs > as_, 0, np.where(hs == as_, 1, 2))
    ll_1x2 = -np.log(np.clip(p1x2[i, y], 1e-12, None))
    over = M[:, (gc + gf) >= 3].sum(axis=1)
    btts = M[:, (gc >= 1) & (gf >= 1)].sum(axis=1)
    return {"placar": -np.log(p_placar), "1x2": ll_1x2, "over25": (over - ((hs + as_) >= 3)) ** 2, "btts": (btts - ((hs >= 1) & (as_ >= 1))) ** 2}


def n_min(sd, delta, alfa):
    z = norm.ppf(1 - alfa / 2)
    return ((z + norm.ppf(PODER)) * sd / delta) ** 2


def poder(sd, delta, n, alfa):
    z = norm.ppf(1 - alfa / 2)
    return float(norm.cdf(delta / (sd / np.sqrt(n)) - z))


def main():
    p = a0.carregar()
    f = a0.variaveis(p)
    full = pd.concat([p[["id", "date", "tipo", "competition_name", "xg_none", "home_team_id", "away_team_id"]], f], axis=1)
    v1 = pd.read_csv(CACHE / "etapav1_lambdas.csv")
    elo_todos = pd.read_csv(CACHE / "etapab_elo_todos.csv")
    pl_dev = pd.read_csv(CACHE / "etapab_lambdas.csv", usecols=["match_id", "pl_lh", "pl_la"])
    res = {}

    # ---------- cobertura de cada fonte de força ----------
    ids_pool = set(v1.match_id)
    res["fontes_de_forca"] = {
        "elo (etapab_elo_todos)": {"jogos": int(len(elo_todos)), "no_pool_O1_O3": int(elo_todos.match_id.isin(ids_pool).sum()), "periodo": "todo o histórico com ids de time"},
        "poisson_liga (etapab_lambdas)": {"jogos": int(len(pl_dev)), "no_pool_O1_O3": int(pl_dev.match_id.isin(ids_pool).sum())},
        "v1 (etapav1_lambdas)": {"jogos": int(len(v1)), "no_pool_O1_O3": int(len(v1)), "periodo": f"{v1.date.min()[:10]} a {v1.date.max()[:10]} (SÓ os blocos O1 a O3)"},
        "v0 (etapav1_lambdas v0_lh)": {"jogos": int(v1.v0_lh.notna().sum()), "observacao": "ausente em 28% (v0 exige 2 jogos anteriores da mesma temporada)"},
    }
    res["achado_v1_so_no_pool"] = ("A v1 só tem λ nos 4.853 jogos dos blocos O1 a O3. Um candidato de ML treinado antes do bloco O1 não tem v1 como variável nos jogos de treino: "
                                   "para usar a v1 como variável é preciso recalculá-la no walk-forward de todo o histórico (passo 2), ou treinar só dentro de O1 a O3.")

    # ---------- paridade das chaves e coincidência de dados ----------
    ids_csv = set(p.id)
    res["pool_ids_dentro_de_partidas_csv"] = bool(ids_pool <= ids_csv)
    res["pool_jogos_em_partidas_csv_com_ids_de_time"] = int(full[full.id.isin(ids_pool)].home_team_id.notna().sum())
    pool = v1.merge(full, left_on="match_id", right_on="id", how="left", suffixes=("", "_f"))
    res["pool_tipos"] = pool.tipo.value_counts().to_dict()
    res["pool_xg_ausente"] = int(pool.xg_none.sum())

    # ---------- desvios reais das diferenças de perda ----------
    out = {}
    for tipo in ("liga", "todos"):
        d = pool if tipo == "todos" else pool[pool.tipo == "liga"]
        hs, as_ = d.hs.values, d.as_.values
        mv1 = mercados(d.lh__v1.values, d.la__v1.values, hs, as_)
        mpl = mercados(d.pl_lh.values, d.pl_la.values, hs, as_)
        y = np.where(hs > as_, 0, np.where(hs == as_, 1, 2))
        elo = d[["elo_c", "elo_e", "elo_f"]].values
        ll_elo = -np.log(np.clip(elo[np.arange(len(d)), y], 1e-12, None))
        difs = {"1x2": mv1["1x2"] - ll_elo, "placar": mv1["placar"] - mpl["placar"], "over25": mv1["over25"] - mpl["over25"], "btts": mv1["btts"] - mpl["btts"]}
        o = {"n": int(len(d))}
        for k, v in difs.items():
            sd = float(np.std(v, ddof=1))
            o[k] = {"media_diferenca": round(float(v.mean()), 4), "desvio_por_jogo": round(sd, 4),
                    "n_min_4_testes": int(round(n_min(sd, GANHO[k], ALFA_FAMILIA / 4))), "n_min_8_testes": int(round(n_min(sd, GANHO[k], ALFA_FAMILIA / N_TESTES))),
                    "poder_com_n_disponivel_8_testes": round(poder(sd, GANHO[k], len(d), ALFA_FAMILIA / N_TESTES), 3)}
        if tipo == "liga":
            for b in ("O1", "O2", "O3"):
                m = (d.bloco == b).values
                o[f"desvio_{b}"] = {k: round(float(np.std(v[m], ddof=1)), 4) for k, v in difs.items()}
        out[tipo] = o
    res["desvios_e_tamanhos"] = out

    # ---------- tabela de variáveis (cobertura no pool e no histórico) ----------
    linhas = []
    for c in [c for c in f.columns if c.startswith("home_")]:
        nome = c[5:]
        linhas.append({"variavel": nome, "cobertura_pool_liga_casa": round(float(pool[pool.tipo == "liga"][c].notna().mean()), 3), "cobertura_todo_historico_casa": round(float(full[c].notna().mean()), 3)})
    res["cobertura_variaveis_proprias"] = linhas
    (AQUI / "saida_passo1.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8"); print(json.dumps(res, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
