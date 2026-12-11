"""
Poder esperado do conjunto lacrado para a condição (a) da R1 (não inferioridade do C1 contra o Elo no Brier e no RPS do 1X2).

USA SOMENTE desenvolvimento: a variância e o efeito observados vêm das partidas de desenvolvimento; do lacrado só se contam
partidas por tipo (datas e tipo de competição, nenhum desfecho, nenhuma métrica).

Teste de não inferioridade: H0: Δ >= margem  (Δ = métrica(C1) − métrica(Elo); menor é melhor).  Rejeita-se H0 (C1 "não pior") quando o
limite superior do IC95 do Δ fica abaixo da margem, ou seja Δ̂ + 1,96·EP < margem. Com Δ verdadeiro conhecido, o poder é
    poder = Φ( (margem − Δ_verdadeiro) / EP − 1,96 ),     EP = DP_dev / √n_lacrado     (DP_dev = desvio-padrão das diferenças por partida).
Cenários: OTIMISTA (Δ_verdadeiro = Δ observado em desenvolvimento) e CÉTICO (Δ_verdadeiro = 0).
Critério registrado: margem "viável" = menor valor da grade {0,003; 0,004; 0,005; 0,006; 0,008; 0,010} com poder >= 80% no cenário otimista.
Também mede a detectabilidade de superioridade em misto e copa: um ganho igual ao observado em desenvolvimento só seria detectável se
1,96·EP < |Δ_dev|; senão o tipo é "inconclusivo" (padrão: híbrido).

Rodar (de backend-eo/):  python experimentos\\poder_lacrado.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lacrado  # noqa: E402
import metricas as M  # noqa: E402
import v0_offline as v0  # noqa: E402
import v1_modelo as m1  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS, SAIDA = v0.PASTA_DADOS, PASTA / "resultados" / "etapa_c"
GRADE_MARGENS = (0.003, 0.004, 0.005, 0.006, 0.008, 0.010)
PODER_ALVO = 0.80


def phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def poder_ni(delta_verdadeiro: float, margem: float, ep: float) -> float:
    return phi((margem - delta_verdadeiro) / ep - 1.96)


def contagem_lacrado_por_tipo() -> dict:
    """Só contagens: partidas com nomes válidos e data >= corte, por tipo (classificação ATUAL de tipos_competicao.csv)."""
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    cont = {"liga": 0, "misto": 0, "copa": 0}
    por_comp = {}
    with (DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["home_team_name"] and r["away_team_name"] and datetime.fromisoformat(r["date"]) >= lacrado.CORTE:
                t = tipos.get(r["competition_name"], "liga")
                cont[t] += 1
                por_comp[r["competition_name"].strip()] = por_comp.get(r["competition_name"].strip(), 0) + 1
    return {"por_tipo": cont, "por_competicao": dict(sorted(por_comp.items(), key=lambda kv: -kv[1]))}


def main() -> None:
    c = pd.read_parquet(DADOS / "etapac_lambdas.parquet")
    e = pd.read_parquet(DADOS / "etapav1_lambdas.parquet")[["match_id", "elo_c", "elo_e", "elo_f"]]
    df = c.merge(e, on="match_id").reset_index(drop=True)
    assert pd.to_datetime(df.date, utc=True).max() < pd.Timestamp(lacrado.CORTE), "desenvolvimento deve terminar antes do corte"
    hs, as_ = df.hs.to_numpy(), df["as_"].to_numpy()
    y = np.where(hs > as_, 0, np.where(hs == as_, 1, 2))
    # C1 final = versão simples com mando por competição em copas e mistos (coluna S_mc)
    m = m1.distribuicao_placar(df["lh__S_mc"].to_numpy(), df["la__S_mc"].to_numpy())
    import v0c
    p1 = v0c.mercados(m)["1x2"]
    elo = df[["elo_c", "elo_e", "elo_f"]].to_numpy()
    dif = {"brier": M.brier_1x2(p1, y) - M.brier_1x2(elo, y), "rps": M.rps_1x2(p1, y) - M.rps_1x2(elo, y)}
    cont = contagem_lacrado_por_tipo()
    n_lac = cont["por_tipo"]
    saida = {"observacao": "variância e efeito de DESENVOLVIMENTO; do lacrado só contagens por tipo", "n_lacrado_por_tipo": n_lac,
             "n_lacrado_por_competicao": cont["por_competicao"], "criterio_margem": f"menor valor de {GRADE_MARGENS} com poder >= {PODER_ALVO} no cenário otimista (Δ verdadeiro = Δ observado em desenvolvimento), para Brier E RPS",
             "tipos": {}}
    for tipo in ("liga", "misto", "copa"):
        mk = (df.tipo == tipo).to_numpy()
        n_dev = int(mk.sum())
        ent = {"n_dev": n_dev, "n_lacrado": n_lac[tipo], "metricas": {}}
        for k in ("brier", "rps"):
            d = dif[k][mk]
            delta_dev, sd = float(d.mean()), float(d.std(ddof=1))
            ep = sd / math.sqrt(n_lac[tipo])
            linhas = {f"{m_:.3f}": {"poder_otimista": round(poder_ni(delta_dev, m_, ep), 3), "poder_cetico": round(poder_ni(0.0, m_, ep), 3)} for m_ in GRADE_MARGENS}
            viavel = next((m_ for m_ in GRADE_MARGENS if poder_ni(delta_dev, m_, ep) >= PODER_ALVO), None)
            ent["metricas"][k] = {"delta_dev": round(delta_dev, 5), "dp_diferencas_dev": round(sd, 5), "ep_esperado_no_lacrado": round(ep, 5),
                                  "meia_largura_IC95_esperada": round(1.96 * ep, 5), "superioridade_detectavel_com_efeito_dev": bool(1.96 * ep < abs(delta_dev)),
                                  "poder_por_margem": linhas, "menor_margem_viavel": viavel}
        saida["tipos"][tipo] = ent
    marg_liga = [saida["tipos"]["liga"]["metricas"][k]["menor_margem_viavel"] for k in ("brier", "rps")]
    saida["margem_recomendada_ligas"] = None if None in marg_liga else max(marg_liga)
    (SAIDA / "poder_lacrado.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(saida, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
