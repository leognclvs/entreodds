"""
Seleção dos hiperparâmetros do BLOCO FINAL (O4 = o período do conjunto lacrado), SÓ com dados de desenvolvimento.

Procedimento congelado (R5): validação temporal aninhada, janela imediatamente anterior ao bloco (aqui O3 = 2026-07-01..2026-10-05,
inteiramente anterior ao corte), critério = log loss do placar exato, grade de 288 pontos (`protocolo_v1.GRADE`).
Não lê nem usa nenhum jogo lacrado (carrega por `lacrado.carregar_dev`).
Grava `resultados/etapa_c/hiperparametros_O4.json` e `hiperparametros_O4_grade.csv`.

Rodar (de backend-eo/):  python experimentos\\selecionar_hp_final.py     (~6 min)
"""
from __future__ import annotations

import csv
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lacrado  # noqa: E402
import protocolo_v1 as pr  # noqa: E402
import v0_offline as v0  # noqa: E402
import v1_modelo as m1  # noqa: E402

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "resultados" / "etapa_c"
JANELA_SELECAO = ("2026-07-01", "2026-10-05")


def main() -> None:
    t0 = time.time()
    lacrado.verificar_integridade()
    dev, _, _ = lacrado.carregar_dev()
    xg_none = pd.read_csv(v0.PASTA_DADOS / "xg_status.csv").set_index("match_id")["xg_none"].to_dict()
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    with (v0.PASTA_DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        ids_times = {r["id"]: (r["home_team_id"], r["away_team_id"]) for r in csv.DictReader(f)}
    d = m1.construir_dados(dev, ids_times, {k: (not v) for k, v in xg_none.items()}, tipos)
    assert d.t.max() < (pd.Timestamp(lacrado.CORTE.replace(tzinfo=None)) - pd.Timestamp("1970-01-01")) / pd.Timedelta(days=1)
    hp_dict, scores = pr.escolher_hp(d, *JANELA_SELECAO)
    pd.DataFrame([{"placar_logloss_medio": s, **g} for s, g in scores]).to_csv(SAIDA / "hiperparametros_O4_grade.csv", index=False, encoding="utf-8")
    (SAIDA / "hiperparametros_O4.json").write_text(json.dumps({"janela_selecao": list(JANELA_SELECAO), "hp": hp_dict}, indent=1), encoding="utf-8")
    print(f"Hiperparâmetros do bloco final (selecionados em {JANELA_SELECAO}): {hp_dict} [{time.time()-t0:.0f}s]")


if __name__ == "__main__":
    main()
