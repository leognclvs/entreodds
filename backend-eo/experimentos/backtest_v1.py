"""
Backtest da v1 em DESENVOLVIMENTO (nunca toca o conjunto lacrado). Gera `dados/etapav1_lambdas.parquet` e
`resultados/etapa_v1/hiperparametros.csv`.

Passos: (1) carrega só dados de desenvolvimento (`lacrado.carregar_dev`); (2) seleciona hiperparâmetros por validação
temporal aninhada (`protocolo_v1`); (3) roda a v1 e 8 ablações (um componente por vez) em cada bloco externo com os
hiperparâmetros daquele bloco; (4) recalcula, SÓ com dados de desenvolvimento, os baselines v0, v0-corrigida final
(B1+B2a+B3+B4+B5, sem B2b), Poisson-liga e Elo.

Rodar (de backend-eo/):  python experimentos\\backtest_v1.py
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
import backtest_b as bt_b  # noqa: E402  (perda_placar, GRADE_DEFESA)
import baselines_b as bb  # noqa: E402
import lacrado  # noqa: E402
import protocolo_v1 as pr  # noqa: E402
import v0_offline as v0  # noqa: E402
import v0c  # noqa: E402
import v1_modelo as m1  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS, SAIDA = v0.PASTA_DADOS, PASTA / "resultados" / "etapa_v1"
INICIO_AVALIACAO = "2025-08-01"

#: Ablações da v1: nome -> alteração sobre os hiperparâmetros escolhidos do bloco (um componente por vez).
ABLACOES = {
    "v1_sem_decaimento": lambda hp: replace(hp, meia_vida=None),
    "v1_sem_prior_temporada": lambda hp: replace(hp, kappa=0.0),
    "v1_sem_rating_compartilhado": lambda hp: replace(hp, compartilhado=False),
    "v1_sem_shrinkage": lambda hp: replace(hp, lam_gamma=0.05, lam_omega=0.05),
    "v1_sem_xg": lambda hp: replace(hp, alfa_xg=1.0),
    "v1_ancoragem_forte": lambda hp: replace(hp, lam_omega=1e6),
    "v1_sem_ancoragem": lambda hp: replace(hp, lam_omega=hp.lam_gamma),
    "v1_mando_global": lambda hp: replace(hp, lam_eta=1e7),
}


def baselines_dev(dev: list, lados: dict, gt: dict, xg_ok: dict, ids_times: dict, tipos: dict) -> dict:
    """v0, v0-corrigida final, Poisson-liga e Elo, calculados SÓ com os jogos de desenvolvimento. Devolve dict por match_id."""
    motor = v0.MotorV0Offline(dev, lados, gt)
    ok = [p for p in dev if p.home_name and p.away_name]
    preparos = {}
    pool = []
    for p in ok:
        pr_ = v0c.preparar(motor, p, xg_ok)
        if pr_ is not None:
            preparos[p.id] = pr_
            pool.append(p)
    cfg = motor.config
    datas = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in pool])
    hs = np.array([p.home_score for p in pool])
    as_ = np.array([p.away_score for p in pool])
    out = {p.id: {} for p in ok}

    def arr(o):
        r = np.array([v0c.lambdas_da_variante(preparos[p.id], o, cfg) for p in pool])
        return r[:, 0], r[:, 1]

    lh0, la0 = arr(v0c.Opcoes())
    # v0-corrigida FINAL = B1 + B2a + B3 (peso da defesa escolhido online) + B4 + B5; SEM B2b
    base = v0c.Opcoes(b1=True, b2a=True, b4=True, b5=True)
    cand = [arr(replace(base, peso_defesa=g)) for g in bt_b.GRADE_DEFESA]
    perdas = np.array([bt_b.perda_placar(lh, la, True, hs, as_) for lh, la in cand])
    esc = bb.escolher_online(perdas, datas, padrao=0)
    lhc = np.array([cand[e][0][i] for i, e in enumerate(esc)])
    lac = np.array([cand[e][1][i] for i, e in enumerate(esc)])
    for i, p in enumerate(pool):
        out[p.id].update(v0_lh=lh0[i], v0_la=la0[i], cf_lh=lhc[i], cf_la=lac[i], n_casa=preparos[p.id].n_casa, n_fora=preparos[p.id].n_fora)
    pl = bb.poisson_liga(ok, {p.id for p in ok})
    for p in ok:
        out[p.id].update(pl_lh=pl[p.id][0], pl_la=pl[p.id][1])
    probs, _ = bb.elo_probabilidades(ok, ids_times)
    datas_ok = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in ok])
    y = np.array([0 if p.home_score > p.away_score else 1 if p.home_score == p.away_score else 2 for p in ok])
    valido = ~np.isnan(probs[0, :, 0])
    iv = np.where(valido)[0]
    perdas_elo = np.full((len(bb.ELO_GRADE), len(ok)), np.nan)
    for g in range(len(bb.ELO_GRADE)):
        pv = probs[g, iv, :]
        perdas_elo[g, iv] = -np.log(np.maximum(pv[np.arange(len(iv)), y[iv]], 1e-12))
    esc_elo = bb.escolher_online(perdas_elo, datas_ok, padrao=bb.ELO_GRADE.index((20, 70)))
    for i, p in enumerate(ok):
        if valido[i]:
            pe = probs[esc_elo[i], i]
            out[p.id].update(elo_c=pe[0], elo_e=pe[1], elo_f=pe[2])
    return out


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
    d = m1.construir_dados(dev, ids_times, xg_ok)
    assert d.ids == [p.id for p in ps]
    n_vazios = sum(1 for p in dev if not (p.home_name and p.away_name))
    print(f"Desenvolvimento: {len(ps)} jogos válidos ({n_vazios} com nome de time vazio, fora do escopo) [{time.time()-t0:.0f}s]")

    # 1) seleção aninhada de hiperparâmetros e 2) v1 + ablações
    nomes = ["v1"] + list(ABLACOES)
    lam = {n: [np.full(len(ps), np.nan), np.full(len(ps), np.nan)] for n in nomes}
    ngames = np.zeros(len(ps), int)
    bloco = np.array([""] * len(ps), dtype=object)
    escolhidos = {}
    todos_scores = []
    for b, (ini, fim, (iv_ini, iv_fim)) in pr.BLOCOS.items():
        print(f"== Bloco {b}: seleção em [{iv_ini}, {iv_fim}) ...", flush=True)
        hp_dict, scores = pr.escolher_hp(d, iv_ini, iv_fim)
        hp = replace(m1.HP(), **hp_dict)
        escolhidos[b] = hp_dict
        for s, g in scores:
            todos_scores.append({"bloco": b, "janela_selecao": f"{iv_ini}..{iv_fim}", "placar_logloss_medio": s, **g})
        idx = pr.indices_janela(d, ini, fim)
        bloco[idx] = b
        for n in nomes:
            hpv = hp if n == "v1" else ABLACOES[n](hp)
            lh, la, ng = pr.rodar_janela(d, hpv, idx)
            lam[n][0][idx], lam[n][1][idx] = lh, la
            if n == "v1":
                ngames[idx] = ng
        print(f"   {b}: hiperparâmetros {hp_dict} | {len(idx)} jogos [{time.time()-t0:.0f}s]", flush=True)
    pd.DataFrame(todos_scores).to_csv(SAIDA / "hiperparametros_grade.csv", index=False, encoding="utf-8")
    (SAIDA / "hiperparametros_escolhidos.json").write_text(json.dumps(escolhidos, indent=1), encoding="utf-8")

    # 3) baselines só com dev
    print("Baselines (v0, v0-corrigida final, Poisson-liga, Elo) só com dados de desenvolvimento...", flush=True)
    base = baselines_dev(dev, lados, gt, xg_ok, ids_times, tipos)
    epoch = np.datetime64("1970-01-01")
    inicio_d = (np.datetime64(INICIO_AVALIACAO) - epoch) / np.timedelta64(1, "D")
    sel = np.where(bloco != "")[0]
    linhas = []
    for i in sel:
        p = ps[i]
        r = {"match_id": p.id, "date": p.date.isoformat(), "competition_id": p.competition_id, "competition": p.competition_name.strip(),
             "season": p.season_name, "tipo": tipos.get(p.competition_name, "A_CLASSIFICAR"), "bloco": bloco[i],
             "hs": p.home_score, "as_": p.away_score, "n_jogos_v1": int(ngames[i]), "xg_none": bool(xg_none.get(p.id, False))}
        for n in nomes:
            r[f"lh__{n}"], r[f"la__{n}"] = lam[n][0][i], lam[n][1][i]
        r.update(base.get(p.id, {}))
        linhas.append(r)
    df = pd.DataFrame(linhas)
    assert pd.to_datetime(df.date, utc=True).max() < pd.Timestamp(lacrado.CORTE), "conjunto lacrado vazou para a saída!"
    df.to_parquet(DADOS / "etapav1_lambdas.parquet", index=False)
    print(f"Concluído em {time.time()-t0:.0f}s: {len(df)} jogos de avaliação de desenvolvimento ({INICIO_AVALIACAO} .. < {lacrado.CORTE.date()}).")
    print("Hiperparâmetros escolhidos:", json.dumps(escolhidos))


if __name__ == "__main__":
    rodar()
