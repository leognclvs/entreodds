"""Estudo de ML, passo 0 (H78+): preparação e auditoria de vazamento. NÃO treina nenhum modelo e NÃO produz resultado de avaliação.

Rodar com o ambiente isolado:  C:\\Users\\leona\\ambientes\\ml_experimentos\\Scripts\\python.exe ml/auditoria_passo0.py   (a partir de backend-eo/experimentos)
Somente leitura: lê dados/partidas.csv, dados/xg_status.csv e tipos_competicao.csv; escreve só ml/saida_passo0.json.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
DADOS = AQUI.parent / "dados"
ATRASO_DIAS = 1.0                      # regra do plano de ML (a mesma da Elo e da recalibração; a v1 usa 3 h, ver relatório)
BLOCOS = {"O1": ("2025-08-01", "2026-02-01"), "O2": ("2026-02-01", "2026-07-01"), "O3": ("2026-07-01", "2026-10-05")}
STATS = ["shots", "shots_on_target", "corners", "fouls", "passes", "possession"]


def carregar():
    p = pd.read_csv(DADOS / "partidas.csv")
    x = pd.read_csv(DADOS / "xg_status.csv")
    tipos = pd.read_csv(AQUI.parent / "tipos_competicao.csv", encoding="utf-8")
    p = p.merge(x[["match_id", "xg_none"]], left_on="id", right_on="match_id", how="left")
    p["tipo"] = p.competition_name.map(dict(zip(tipos.competition, tipos.tipo)))
    p["t"] = (pd.to_datetime(p.date, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) / pd.Timedelta(days=1)    # dias desde 1970 (float)
    p = p.sort_values("t", kind="stable").reset_index(drop=True)
    # REGRA "ausente nunca vira zero": o extrator gravou estatística ausente como 0; xG ausente = xg_none; demais estatísticas com os dois lados em 0 = ausente
    for lado in ("home", "away"):
        p[f"{lado}_xg"] = p[f"{lado}_xg"].where(~p.xg_none)
    for s in STATS:
        ausente = (p[f"home_{s}"] == 0) & (p[f"away_{s}"] == 0)
        for lado in ("home", "away"):
            p[f"{lado}_{s}"] = p[f"{lado}_{s}"].where(~ausente)
    return p


def longo(p):
    """Uma linha por (time, jogo): o que o time fez no jogo (só vale como histórico para jogos POSTERIORES)."""
    linhas = []
    for lado, outro in (("home", "away"), ("away", "home")):
        d = pd.DataFrame({"idx": p.index, "team": p[f"{lado}_team_id"], "t": p.t, "gf": p[f"{lado}_score"], "ga": p[f"{outro}_score"],
                          "xgf": p[f"{lado}_xg"], "shots": p[f"{lado}_shots"]})
        linhas.append(d)
    d = pd.concat(linhas).dropna(subset=["team"]).sort_values(["team", "t"], kind="stable")
    d["pts"] = np.where(d.gf > d.ga, 3, np.where(d.gf == d.ga, 1, 0))
    return {k: g.reset_index(drop=True) for k, g in d.groupby("team")}


def variaveis(p, atraso=ATRASO_DIAS, n=5):
    """Variáveis de forma e descanso de cada jogo, só com jogos de (data <= data do jogo − atraso). Devolve um DataFrame alinhado a p."""
    hist = longo(p)
    cols = ["rest", "n_prior", "pts5", "gf5", "ga5", "xgf5", "shots5"]
    out = {f"{lado}_{c}": np.full(len(p), np.nan) for lado in ("home", "away") for c in cols}
    for i, (t, h, a) in enumerate(zip(p.t.values, p.home_team_id.values, p.away_team_id.values)):
        for lado, tm in (("home", h), ("away", a)):
            if tm is None or tm != tm or tm not in hist:
                continue
            g = hist[tm]
            k = int(np.searchsorted(g.t.values, t - atraso, side="right"))       # jogos conhecidos: data <= t − atraso
            out[f"{lado}_n_prior"][i] = k
            if k == 0:
                continue
            u = g.iloc[max(0, k - n):k]
            out[f"{lado}_rest"][i] = min(t - g.t.values[k - 1], 30.0)
            out[f"{lado}_pts5"][i], out[f"{lado}_gf5"][i], out[f"{lado}_ga5"][i] = u.pts.mean(), u.gf.mean(), u.ga.mean()
            if u.xgf.notna().sum() >= 2:
                out[f"{lado}_xgf5"][i] = u.xgf.mean()
            if u.shots.notna().sum() >= 2:
                out[f"{lado}_shots5"][i] = u.shots.mean()
    return pd.DataFrame(out, index=p.index)


def iguais(a, b):
    return bool(np.allclose(a.values.astype(float), b.values.astype(float), equal_nan=True, atol=0, rtol=0))


RESULT_COLS = [f"{l}_{c}" for l in ("home", "away") for c in ["score", "xg"] + STATS + ["penalties", "yellow_cards", "red_cards"]]


def teste_truncamento(p, f_cheio, amostra, rng, atraso=ATRASO_DIAS):
    """(i)/(ii) Variável de um jogo não muda se TODO o futuro for removido e o resultado do próprio jogo trocado por lixo."""
    falhas = 0
    for i in amostra:
        t = p.t.values[i]
        sub = p[p.t <= t - atraso].copy()
        g = p.loc[[i]].copy()
        for c in RESULT_COLS:
            g[c] = 99.0
        sub = pd.concat([sub, g]).sort_values("t", kind="stable").reset_index(drop=True)
        j = int(np.where(sub.id.values == p.id.values[i])[0][0])
        f_sub = variaveis(sub, atraso).iloc[[j]]
        if not iguais(f_sub, f_cheio.iloc[[i]]):
            falhas += 1
    return falhas


def teste_embaralhar(p, f_cheio, corte, rng, atraso=ATRASO_DIAS):
    """Embaralha todos os resultados dos jogos a partir de `corte` e confere: variáveis de jogos com t < corte + atraso ficam idênticas."""
    q = p.copy()
    fut = np.where(q.t.values >= corte)[0]
    perm = rng.permutation(fut)
    for c in RESULT_COLS:
        q.loc[fut, c] = p[c].values[perm]
    f_q = variaveis(q, atraso)
    antes = p.t.values < corte + max(atraso, 0.0)
    mudou_antes = int((~np.isclose(f_q[antes].values.astype(float), f_cheio[antes].values.astype(float), equal_nan=True, atol=0, rtol=0).all(axis=1)).sum())
    depois = ~antes
    mudou_depois = int((~np.isclose(f_q[depois].values.astype(float), f_cheio[depois].values.astype(float), equal_nan=True, atol=0, rtol=0).all(axis=1)).sum())
    return mudou_antes, int(antes.sum()), mudou_depois, int(depois.sum())


def main():
    rng = np.random.default_rng(20261126)
    p = carregar()
    res = {"jogos": int(len(p)), "periodo": [p.date.min(), p.date.max()], "tipos": p.tipo.value_counts(dropna=False).to_dict()}
    res["sem_id_time"] = int((p.home_team_id.isna() | p.away_team_id.isna()).sum())
    res["xg_ausente"] = int(p.xg_none.sum())
    res["cobertura_estatisticas"] = {s: round(float(p[f"home_{s}"].notna().mean()), 3) for s in STATS} | {"xg": round(float(p.home_xg.notna().mean()), 3)}
    # blocos externos e tamanhos (jogos com os dois ids de time; é o pool avaliável)
    ok = p.home_team_id.notna() & p.away_team_id.notna()
    blocos = {}
    for b, (ini, fim) in BLOCOS.items():
        m = ok & (p.date >= ini) & (p.date < fim)
        blocos[b] = {"total": int(m.sum()), **{k: int((m & (p.tipo == k)).sum()) for k in ("liga", "misto", "copa")}}
    blocos["O1+O2+O3"] = {k: sum(blocos[b][k] for b in BLOCOS) for k in ("total", "liga", "misto", "copa")}
    res["blocos_avaliaveis"] = blocos
    # variáveis e auditoria
    f = variaveis(p)
    res["variaveis_cobertura"] = {c: round(float(f[c].notna().mean()), 3) for c in f.columns if c.startswith("home_")}
    liga_idx = np.where(ok & p.date.between("2025-08-01", "2026-10-05"))[0]
    amostra = rng.choice(liga_idx, size=60, replace=False)
    res["teste_truncamento_falhas"] = teste_truncamento(p, f, amostra, rng)
    res["teste_truncamento_amostra"] = 60
    corte = float((pd.Timestamp("2026-02-01", tz="UTC") - pd.Timestamp("1970-01-01", tz="UTC")) / pd.Timedelta(days=1))
    mA, nA, mD, nD = teste_embaralhar(p, f, corte, rng)
    res["embaralhar"] = {"corte": "2026-02-01", "mudaram_antes_do_corte": mA, "jogos_antes": nA, "mudaram_depois_(controle_positivo)": mD, "jogos_depois": nD}
    # controle negativo: construtor com vazamento deliberado (atraso negativo = enxerga 7 dias à frente) DEVE falhar no teste de embaralhar
    f_vaz = variaveis(p, atraso=-7.0)
    mA2, nA2, _, _ = teste_embaralhar(p, f_vaz, corte, rng, atraso=-7.0)
    res["controle_vazamento_deliberado_mudaram_antes_do_corte"] = mA2
    ok_final = res["teste_truncamento_falhas"] == 0 and mA == 0 and mD > 0 and mA2 > 0
    res["auditoria_aprovada"] = bool(ok_final)
    (AQUI / "saida_passo0.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
