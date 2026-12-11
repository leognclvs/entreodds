"""Estudo de ML, passo 2 (H95+): recalcula a v1 em TODO o histórico de desenvolvimento com atraso de 1 dia, monta as variáveis finais e audita o que é novo.
NÃO treina candidato nenhum. Só desenvolvimento (jogos < 2026-10-05, `lacrado.carregar_dev`); o lacrado antigo e o selo não são lidos além da verificação de integridade
que os próprios experimentos já fazem. Não escreve em partidas.csv nem em nenhum arquivo existente.

Rodar (a partir de backend-eo/experimentos), no ambiente isolado:  ...\\ml_experimentos\\Scripts\\python.exe ml/passo2_variaveis_finais.py
Escreve: ml/dados_ml/variaveis_finais.csv, ml/dados_ml/v1_historico_1dia.csv e ml/saida_passo2.json.
"""
import csv
import json
import sys
import time
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
EXP = AQUI.parent
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(AQUI))
import auditoria_passo0 as a0  # noqa: E402
import lacrado  # noqa: E402
import protocolo_v1 as pr  # noqa: E402
import baselines_b as bb  # noqa: E402
import v0_offline as v0  # noqa: E402
import v1_modelo as m1  # noqa: E402

SAIDA = AQUI / "dados_ml"
ATRASO_ML = 1.0
HP_BLOCOS = json.loads((EXP / "resultados" / "etapa_v1" / "hiperparametros_escolhidos.json").read_text(encoding="utf-8"))
PERIODOS = [("pre_O1", "0000-01-01", "2025-08-01", "O1")] + [(b, ini, fim, b) for b, (ini, fim, _) in pr.BLOCOS.items()]


def dias(s):
    return float((np.datetime64(s) - np.datetime64("1970-01-01")) / np.timedelta64(1, "D"))


def carregar_dev_dados():
    lacrado.verificar_integridade()
    dev, lados, gt = lacrado.carregar_dev()
    xg_none = pd.read_csv(a0.DADOS / "xg_status.csv").set_index("match_id")["xg_none"].to_dict()
    xg_ok = {k: (not v) for k, v in xg_none.items()}
    with (a0.DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        ids_times = {r["id"]: (r["home_team_id"], r["away_team_id"]) for r in csv.DictReader(f)}
    d = m1.construir_dados(dev, ids_times, xg_ok)
    ps = [p for p in dev if p.home_name and p.away_name]
    assert d.ids == [p.id for p in ps]
    return dev, ps, d


def rodar_periodos(d, atraso, hp_blocos=HP_BLOCOS):
    """λ da v1 para todos os jogos, por período, com o hiperparâmetro de cada bloco (pre_O1 usa o de O1: ver `hp_origem`)."""
    pr.ATRASO_TREINO_DIAS = atraso
    lh, la = np.full(d.t.size, np.nan), np.full(d.t.size, np.nan)
    ng = np.zeros(d.t.size, int)
    origem = np.array([""] * d.t.size, dtype=object)
    for nome, ini, fim, chave in PERIODOS:
        idx = pr.indices_janela(d, ini if ini != "0000-01-01" else "1970-01-01", fim)
        if idx.size == 0:
            continue
        hp = replace(m1.HP(), **hp_blocos[chave])
        a, b, n = pr.rodar_janela(d, hp, idx)
        lh[idx], la[idx], ng[idx] = a, b, n
        origem[idx] = "hp_com_olhar_adiante" if nome == "pre_O1" else "hp_so_passado"
    return lh, la, ng, origem


def paridade_v1_3h(d, ps):
    """Replica a v1 publicada (atraso de 3 h, mesmo hiperparâmetro e mesmo encadeamento por bloco) e compara com etapav1_lambdas."""
    pub = pd.read_csv(AQUI / "cache_csv" / "etapav1_lambdas.csv").set_index("match_id")
    lh, la, ng, _ = rodar_periodos(d, 3 / 24)
    ids = np.array(d.ids)
    m = np.isin(ids, pub.index.values) & ~np.isnan(lh)
    pa = pub.loc[ids[m], ["lh__v1", "la__v1"]].values
    mine = np.stack([lh[m], la[m]], axis=1)
    return {"jogos_comparados": int(m.sum()), "diferenca_maxima": float(np.abs(pa - mine).max()), "diferenca_media": float(np.abs(pa - mine).mean())}


def poisson_liga_atraso(ps, atraso, estrito_sem_atraso=False):
    """λ do Poisson-liga com o mesmo resultado de `v0_offline.poisson_liga` quando atraso = 0 (jogos estritamente anteriores); com atraso = 1, só jogos até 1 dia antes."""
    t = np.array([(np.datetime64(p.date.replace(tzinfo=None)) - np.datetime64("1970-01-01T00:00:00")) / np.timedelta64(1, "D") for p in ps])
    hs = np.array([p.home_score for p in ps], float)
    as_ = np.array([p.away_score for p in ps], float)
    comp = np.array([p.competition_id for p in ps])
    side = "left" if estrito_sem_atraso else "right"
    corte = t - atraso
    ordem = np.argsort(t, kind="stable")
    tg, hg, ag = t[ordem], np.concatenate([[0], np.cumsum(hs[ordem])]), np.concatenate([[0], np.cumsum(as_[ordem])])
    kg = np.searchsorted(tg, corte, side=side)
    por = {}
    for c in np.unique(comp):
        sel = np.where(comp == c)[0]
        o = sel[np.argsort(t[sel], kind="stable")]
        por[c] = (t[o], np.concatenate([[0], np.cumsum(hs[o])]), np.concatenate([[0], np.cumsum(as_[o])]))
    out = np.zeros((len(ps), 2))
    for i in range(len(ps)):
        n_g = kg[i]
        mg_c = hg[n_g] / n_g if n_g else bb.MU_CASA_INICIAL
        mg_f = ag[n_g] / n_g if n_g else bb.MU_FORA_INICIAL
        tc, hc, ac = por[comp[i]]
        k = np.searchsorted(tc, corte[i], side=side)
        out[i] = ((hc[k] + bb.PSEUDO_JOGOS * mg_c) / (k + bb.PSEUDO_JOGOS), (ac[k] + bb.PSEUDO_JOGOS * mg_f) / (k + bb.PSEUDO_JOGOS))
    return out


def paridade_poisson_liga(ps):
    ref = bb.poisson_liga(ps, {p.id for p in ps})
    mine = poisson_liga_atraso(ps, 0.0, estrito_sem_atraso=True)
    r = np.array([ref[p.id] for p in ps])
    return {"jogos": len(ps), "diferenca_maxima": float(np.abs(r - mine).max())}


# ---------------------------------------------------------------- variáveis próprias (passo 0 + forma por mando) -----------------------------------
def variaveis2(p, atraso=a0.ATRASO_DIAS, n=5):
    """Mesmas variáveis do passo 0 e mais a forma só no mesmo mando (casa → últimos 5 em casa; fora → últimos 5 fora)."""
    hist = {}
    for lado, outro in (("home", "away"), ("away", "home")):
        df = pd.DataFrame({"team": p[f"{lado}_team_id"], "t": p.t, "gf": p[f"{lado}_score"], "ga": p[f"{outro}_score"], "xgf": p[f"{lado}_xg"], "shots": p[f"{lado}_shots"], "role": lado})
        hist[lado] = df
    d = pd.concat(hist.values()).dropna(subset=["team"]).sort_values(["team", "t"], kind="stable")
    d["pts"] = np.where(d.gf > d.ga, 3, np.where(d.gf == d.ga, 1, 0))
    g_por = {k: g.reset_index(drop=True) for k, g in d.groupby("team")}
    cols = ["rest", "n_prior", "pts5", "gf5", "ga5", "xgf5", "shots5", "pts5_loc", "gf5_loc", "ga5_loc"]
    out = {f"{lado}_{c}": np.full(len(p), np.nan) for lado in ("home", "away") for c in cols}
    for i, (t, h, a) in enumerate(zip(p.t.values, p.home_team_id.values, p.away_team_id.values)):
        for lado, tm in (("home", h), ("away", a)):
            if tm is None or tm != tm or tm not in g_por:
                continue
            g = g_por[tm]
            k = int(np.searchsorted(g.t.values, t - atraso, side="right"))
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
            ul = g.iloc[:k]
            ul = ul[ul.role == lado].tail(n)
            if len(ul):
                out[f"{lado}_pts5_loc"][i], out[f"{lado}_gf5_loc"][i], out[f"{lado}_ga5_loc"][i] = ul.pts.mean(), ul.gf.mean(), ul.ga.mean()
    return pd.DataFrame(out, index=p.index)


# ---------------------------------------------------------------- auditorias novas ---------------------------------------------------------------------
def auditoria_v1(d):
    """(1) embaralha resultados a partir de um corte e confere que os λ da v1 dos jogos anteriores a corte + 1 dia não mudam; (2) controle positivo; (3) controle negativo (atraso −7 dias)."""
    ini, fim, corte = dias("2026-01-05"), dias("2026-02-12"), dias("2026-02-01")
    hp = replace(m1.HP(), **HP_BLOCOS["O1"])
    idx = np.where((d.t >= ini) & (d.t < fim))[0]

    def rodar(dd, atraso):
        pr.ATRASO_TREINO_DIAS = atraso
        return pr.rodar_janela(dd, hp, idx)[:2]

    a0h, a0a = rodar(d, ATRASO_ML)
    fut = np.where(d.t >= corte)[0]
    perm = np.random.default_rng(20261126).permutation(fut)
    emb = replace(d, gh=d.gh.copy(), ga=d.ga.copy(), xh=d.xh.copy(), xa=d.xa.copy())
    for nome in ("gh", "ga", "xh", "xa"):
        getattr(emb, nome)[fut] = getattr(d, nome)[perm]
    a1h, a1a = rodar(emb, ATRASO_ML)
    antes = d.t[idx] < corte + ATRASO_ML
    ok = ~np.isnan(a0h)
    iguais_antes = bool(np.array_equal(a0h[antes & ok], a1h[antes & ok]) and np.array_equal(a0a[antes & ok], a1a[antes & ok]))
    mudou_depois = int(((~antes) & ok & ~np.isclose(a0h, a1h, rtol=0, atol=0)).sum())
    # negativo: com atraso −7 dias o λ de jogos de antes do corte passa a ver o futuro embaralhado
    n0h, _ = rodar(d, -7.0)
    n1h, _ = rodar(emb, -7.0)
    antes2 = d.t[idx] < corte
    mudou_neg = int((antes2 & ~np.isnan(n0h) & ~np.isclose(n0h, n1h, rtol=0, atol=0)).sum())
    pr.ATRASO_TREINO_DIAS = ATRASO_ML
    return {"jogos_na_janela": int(idx.size), "jogos_antes_do_corte_mais_1_dia": int((antes & ok).sum()), "lambdas_identicos_antes_do_corte": iguais_antes,
            "controle_positivo_jogos_posteriores_que_mudaram": mudou_depois, "controle_negativo_atraso_-7d_jogos_anteriores_que_mudaram": mudou_neg}


def auditoria_pl(ps, rng):
    """Truncamento: o λ do Poisson-liga de um jogo não muda se os jogos de data > t − 1 dia forem removidos."""
    pl = poisson_liga_atraso(ps, ATRASO_ML)
    t = np.array([(np.datetime64(p.date.replace(tzinfo=None)) - np.datetime64("1970-01-01T00:00:00")) / np.timedelta64(1, "D") for p in ps])
    falhas = 0
    amostra = rng.choice(len(ps), size=60, replace=False)
    for i in amostra:
        sub = [p for p, ti in zip(ps, t) if ti <= t[i] - ATRASO_ML] + [ps[i]]
        sub_pl = poisson_liga_atraso(sub, ATRASO_ML)
        if not np.allclose(sub_pl[-1], pl[i], rtol=0, atol=1e-12):
            falhas += 1
    return pl, {"amostra": 60, "falhas": falhas}


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261126)
    SAIDA.mkdir(exist_ok=True)
    dev, ps, d = carregar_dev_dados()
    res = {"jogos_dev_com_nomes": len(ps), "periodo": [min(p.date for p in ps).isoformat(), max(p.date for p in ps).isoformat()]}

    # 1) paridade da v1 (3 h, igual ao publicado) e do Poisson-liga
    res["paridade_v1_3h_contra_publicado"] = paridade_v1_3h(d, ps)
    print("paridade v1", res["paridade_v1_3h_contra_publicado"], round(time.time() - t0), "s", flush=True)
    res["paridade_poisson_liga"] = paridade_poisson_liga(ps)

    # 2) v1 em todo o histórico com atraso de 1 dia
    lh, la, ng, origem = rodar_periodos(d, ATRASO_ML)
    v1h = pd.DataFrame({"match_id": d.ids, "v1d_lh": lh, "v1d_la": la, "v1d_n_jogos": ng, "v1d_hp_origem": origem})
    v1h.to_csv(SAIDA / "v1_historico_1dia.csv", index=False)
    res["v1_1dia"] = {"jogos_com_lambda": int((~np.isnan(lh)).sum()), "sem_lambda_por_pouco_treino": int(np.isnan(lh).sum()),
                      "jogos_hp_so_passado": int((origem == "hp_so_passado").sum()), "jogos_hp_com_olhar_adiante": int((origem == "hp_com_olhar_adiante").sum())}
    # diferença entre a v1 com 1 dia e a publicada (3 h) nos blocos O1 a O3
    pub = pd.read_csv(AQUI / "cache_csv" / "etapav1_lambdas.csv").set_index("match_id")
    m = v1h.match_id.isin(pub.index) & v1h.v1d_lh.notna()
    dif = (v1h[m].set_index("match_id").v1d_lh - pub.loc[v1h[m].match_id, "lh__v1"]).abs()
    res["v1_1dia_contra_3h_nos_blocos"] = {"jogos": int(m.sum()), "dif_media_lambda_casa": float(dif.mean()), "dif_maxima": float(dif.max())}
    print("v1 1 dia pronta", round(time.time() - t0), "s", flush=True)

    # 3) Poisson-liga com 1 dia de atraso e auditoria
    pl, aud_pl = auditoria_pl(ps, rng)
    res["auditoria_poisson_liga_truncamento"] = aud_pl

    # 4) variáveis próprias (forma, descanso, estatísticas) sobre o conjunto de desenvolvimento
    p = a0.carregar()
    p = p[p.id.isin(set(d.ids))].reset_index(drop=True)
    f = variaveis2(p)
    # 5) auditorias novas das variáveis próprias (mesmos testes do passo 0, agora com a forma por mando)
    a0.variaveis = variaveis2
    amostra = rng.choice(np.where(p.home_team_id.notna() & p.away_team_id.notna() & p.date.between("2025-08-01", "2026-10-04"))[0], size=60, replace=False)
    corte = float((pd.Timestamp("2026-02-01", tz="UTC") - pd.Timestamp("1970-01-01", tz="UTC")) / pd.Timedelta(days=1))
    mA, nA, mD, nD = a0.teste_embaralhar(p, f, corte, rng)
    mA2, _, _, _ = a0.teste_embaralhar(p, variaveis2(p, atraso=-7.0), corte, rng, atraso=-7.0)
    res["auditoria_variaveis_proprias"] = {"truncamento_falhas": a0.teste_truncamento(p, f, amostra, rng), "truncamento_amostra": 60,
                                           "embaralhar_antes_do_corte_mudaram": mA, "jogos_antes": nA, "controle_positivo_depois_mudaram": mD, "controle_negativo_vazamento_7d_mudaram": mA2}

    # 6) auditoria da v1
    res["auditoria_v1_embaralhar"] = auditoria_v1(d)
    print("auditorias prontas", round(time.time() - t0), "s", flush=True)

    # 7) tabela final de variáveis (Elo publicada + Poisson-liga 1 dia + v1 1 dia + próprias)
    elo = pd.read_csv(AQUI / "cache_csv" / "etapab_elo_todos.csv")[["match_id", "elo_c", "elo_e", "elo_f"]]
    tab = pd.DataFrame({"match_id": d.ids, "pl1d_lh": pl[:, 0], "pl1d_la": pl[:, 1]})
    tab = tab.merge(v1h, on="match_id", how="left").merge(elo, on="match_id", how="left")
    base = pd.concat([p[["id", "date", "tipo", "competition_name", "home_team_id", "away_team_id", "home_score", "away_score"]], f], axis=1).rename(columns={"id": "match_id"})
    final = base.merge(tab, on="match_id", how="inner")
    final["bloco"] = np.select([(final.date >= "2025-08-01") & (final.date < "2026-02-01"), (final.date >= "2026-02-01") & (final.date < "2026-07-01"), (final.date >= "2026-07-01") & (final.date < "2026-10-05")], ["O1", "O2", "O3"], "treino_antes_de_O1")
    final.to_csv(SAIDA / "variaveis_finais.csv", index=False)
    pool = final[final.bloco != "treino_antes_de_O1"]
    liga = pool[pool.tipo == "liga"]
    res["tabela_final"] = {"linhas": int(len(final)), "linhas_com_ids_de_time": int((final.home_team_id.notna() & final.away_team_id.notna()).sum()),
                           "pool_O1_O3": int(len(pool)), "pool_liga": int(len(liga)), "linhas_treino_antes_de_O1": int((final.bloco == "treino_antes_de_O1").sum()),
                           "cobertura_pool_liga": {c: round(float(liga[c].notna().mean()), 3) for c in final.columns if c not in ("match_id", "date", "tipo", "competition_name", "bloco", "v1d_hp_origem", "home_team_id", "away_team_id")}}
    ok = (res["paridade_v1_3h_contra_publicado"]["diferenca_maxima"] < 1e-6 and res["paridade_poisson_liga"]["diferenca_maxima"] < 1e-9 and aud_pl["falhas"] == 0
          and res["auditoria_variaveis_proprias"]["truncamento_falhas"] == 0 and mA == 0 and mD > 0 and mA2 > 0
          and res["auditoria_v1_embaralhar"]["lambdas_identicos_antes_do_corte"] and res["auditoria_v1_embaralhar"]["controle_positivo_jogos_posteriores_que_mudaram"] > 0
          and res["auditoria_v1_embaralhar"]["controle_negativo_atraso_-7d_jogos_anteriores_que_mudaram"] > 0)
    res["tudo_aprovado"] = bool(ok)
    res["segundos"] = round(time.time() - t0)
    (AQUI / "saida_passo2.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
