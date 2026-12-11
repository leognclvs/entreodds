"""
Etapa (c), parte 1: λ da versão SIMPLES congelada (R3) e das variações de descanso, em DESENVOLVIMENTO (lacrado fora de vista).
Gera `dados/etapac_lambdas.parquet`. Dixon-Coles e recalibração são aplicados depois, em `avaliar_c.py`, sobre estes λ e ρ.

Hiperparâmetros: os MESMOS escolhidos por bloco na v1 (`resultados/etapa_v1/hiperparametros_escolhidos.json`), sem nova seleção
(grade e procedimento congelados, R5). Os coeficientes novos (ρ de Dixon-Coles, β do descanso) são estimados online no ajuste.

Rodar (de backend-eo/):  python experimentos\\backtest_c.py     (~2 min)
"""
from __future__ import annotations

import csv
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lacrado  # noqa: E402
import protocolo_v1 as pr  # noqa: E402
import v0_offline as v0  # noqa: E402
import v1_modelo as m1  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS, SAIDA = v0.PASTA_DADOS, PASTA / "resultados" / "etapa_c"


def rodar() -> None:
    t0 = time.time()
    SAIDA.mkdir(parents=True, exist_ok=True)
    lacrado.verificar_integridade()
    dev, lados, gt = lacrado.carregar_dev()
    xg_none = pd.read_csv(DADOS / "xg_status.csv").set_index("match_id")["xg_none"].to_dict()
    xg_ok = {k: (not v) for k, v in xg_none.items()}
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    with (DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        ids_times = {r["id"]: (r["home_team_id"], r["away_team_id"]) for r in csv.DictReader(f)}
    ps = [p for p in dev if p.home_name and p.away_name]
    d = m1.construir_dados(dev, ids_times, xg_ok, tipos)
    assert d.ids == [p.id for p in ps]
    escolhidos = json.loads((PASTA / "resultados" / "etapa_v1" / "hiperparametros_escolhidos.json").read_text(encoding="utf-8"))
    n = len(ps)
    nomes = {"v1_completa": None, "S": False, "S_desc": True, "S_descC": True, "S_mc": False}
    lam = {k: {"lh": np.full(n, np.nan), "la": np.full(n, np.nan)} for k in nomes}
    extra = {"rho": np.full(n, np.nan), "rho_desc": np.full(n, np.nan), "beta_desc": np.full(n, np.nan), "beta_descC": np.full(n, np.nan),
             "n_casa": np.zeros(n, int), "n_fora": np.zeros(n, int)}
    bloco = np.array([""] * n, dtype=object)
    for b, (ini, fim, _) in pr.BLOCOS.items():
        hp = replace(m1.HP(), **escolhidos[b])
        idx = pr.indices_janela(d, ini, fim)
        bloco[idx] = b
        lh, la, _ = pr.rodar_janela(d, hp, idx)
        lam["v1_completa"]["lh"][idx], lam["v1_completa"]["la"][idx] = lh, la
        r = pr.rodar_janela_simples(d, hp, idx, descanso=False)
        lam["S"]["lh"][idx], lam["S"]["la"][idx] = r["lh"], r["la"]
        extra["rho"][idx], extra["n_casa"][idx], extra["n_fora"][idx] = r["rho"], r["n_casa"], r["n_fora"]
        r2 = pr.rodar_janela_simples(d, hp, idx, descanso=True)
        lam["S_desc"]["lh"][idx], lam["S_desc"]["la"][idx] = r2["lh"], r2["la"]
        extra["rho_desc"][idx], extra["beta_desc"][idx] = r2["rho"], r2["beta"]
        r3 = pr.rodar_janela_simples(d, hp, idx, descanso=True, centrado=True)   # diagnóstico: descanso centrado no hábito do time
        lam["S_descC"]["lh"][idx], lam["S_descC"]["la"][idx] = r3["lh"], r3["la"]
        extra["beta_descC"][idx] = r3["beta"]
        r4 = pr.rodar_janela_simples(d, hp, idx, descanso=False, mando_copas=True)   # exploratória: mando por competição só em copas e mistos
        lam["S_mc"]["lh"][idx], lam["S_mc"]["la"][idx] = r4["lh"], r4["la"]
        print(f"  bloco {b}: {len(idx)} jogos [{time.time()-t0:.0f}s]", flush=True)
    sel = np.where(bloco != "")[0]
    linhas = []
    for i in sel:
        p = ps[i]
        r = {"match_id": p.id, "date": p.date.isoformat(), "competition": p.competition_name.strip(), "season": p.season_name,
             "tipo": d.tipo[i], "bloco": bloco[i], "hs": p.home_score, "as_": p.away_score, "desc": d.desc[i],
             "rho": extra["rho"][i], "rho_desc": extra["rho_desc"][i], "beta_desc": extra["beta_desc"][i], "beta_descC": extra["beta_descC"][i],
             "n_casa": int(extra["n_casa"][i]), "n_fora": int(extra["n_fora"][i])}
        for k in nomes:
            r[f"lh__{k}"], r[f"la__{k}"] = lam[k]["lh"][i], lam[k]["la"][i]
        linhas.append(r)
    df = pd.DataFrame(linhas)
    assert pd.to_datetime(df.date, utc=True).max() < pd.Timestamp(lacrado.CORTE), "conjunto lacrado vazou para a saída!"
    df.to_parquet(DADOS / "etapac_lambdas.parquet", index=False)
    print(f"Concluído em {time.time()-t0:.0f}s: {len(df)} jogos. ρ médio {np.nanmean(df.rho):+.4f} | β (descanso) médio {np.nanmean(df.beta_desc):+.4f}")


if __name__ == "__main__":
    rodar()
