"""
Etapa (d) — backtest walk-forward de escanteios e cartões (DESENVOLVIMENTO, sem confirmação).

Uso:  python experimentos\\backtest_d.py escanteios   |   python experimentos\\backtest_d.py cartoes
Somente leitura de `dados/partidas.csv`. Grava `dados/etapa_d_<mercado>.pkl` (ignorado pelo git) com as previsões de
TODOS os pontos da grade de cada variante e dos baselines, de 2025-02-01 a antes de 2026-12-01. A escolha dos
hiperparâmetros por bloco (aninhada) é feita depois, em `avaliar_d.py`, só com a janela anterior a cada bloco.
"""
from __future__ import annotations

import itertools
import pickle
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados_d as dd  # noqa: E402
import modelo_d as md  # noqa: E402

PASTA = Path(__file__).resolve().parent
INICIO = datetime(2025, 2, 1, tzinfo=timezone.utc)     # começo da janela de SELEÇÃO do primeiro bloco
FIM = dd.CORTE_LACRADO_D                                # nada a partir de 2026-12-01
DIAS = 86400.0

GRADE_MEIA_VIDA_L0 = (180.0, 365.0, 730.0, 1500.0)
GRADE_LAM_TIME = (2.0, 8.0, 30.0, 100.0, 300.0)       # rodada 2: + 300 (a rodada 1 escolheu o extremo 100 em todos os blocos)
GRADE_MEIA_VIDA = (180.0, 540.0, 1500.0)
GRADE_LAM_ARB = (5.0, 20.0, 80.0, 250.0)              # rodada 2: + 250 (a rodada 1 escolheu 80, o extremo, na maioria dos blocos)
#: rodada 2: λ de competição entra na grade. Na rodada 1 estava FIXO em 5, que vale ~1 jogo de pseudo-observação (a média
#: da liga usa 10 jogos): competições novas com poucos jogos saíam com médias absurdas (Série B italiana: 8,9 em vez de 6).
GRADE_LAM_COMP = (5.0, 25.0, 100.0)


def grade(variante: str) -> list[md.HPD]:
    if variante == "L0_liga":
        return [md.HPD(meia_vida=h, lam_comp=lc) for h, lc in itertools.product(GRADE_MEIA_VIDA_L0, GRADE_LAM_COMP)]
    if variante in ("L1_time", "L2_time_rival"):
        return [md.HPD(meia_vida=h, lam_time=lt, lam_comp=lc)
                for lt, h, lc in itertools.product(GRADE_LAM_TIME, GRADE_MEIA_VIDA, GRADE_LAM_COMP)]
    return [md.HPD(meia_vida=h, lam_time=lt, lam_arb=la, lam_comp=lc)
            for lt, h, la, lc in itertools.product(GRADE_LAM_TIME, GRADE_MEIA_VIDA, GRADE_LAM_ARB, GRADE_LAM_COMP)]


SENSIBILIDADE_SERIE_D = {("Brasileirão Série D", "2026")}   # análise de sensibilidade pedida (H14), só escanteios


def main(mercado: str, sensibilidade: bool = False) -> None:
    jogos, cont = dd.ler_jogos()
    el, ce = dd.jogos_elegiveis(jogos, mercado, SENSIBILIDADE_SERIE_D if sensibilidade else None)
    A = md.montar(el, mercado, dd.tipos_competicao())
    t0, t1 = INICIO.timestamp() / DIAS, FIM.timestamp() / DIAS
    ymax_tot = int((A.yh + A.ya).max()) + 20
    ymax_time = int(max(A.yh.max(), A.ya.max())) + 12
    saida = {"mercado": mercado, "ymax_tot": ymax_tot, "ymax_time": ymax_time, "variantes": {}, "baselines": {},
             "contagens": {"leitura": cont, "elegibilidade": ce}, "t0": t0, "t1": t1}
    ini = time.time()
    saida["baselines"]["B_liga_expansivel"] = md.walk_forward_liga(A, t0, t1)
    saida["baselines"]["B_liga_decaida_365"] = md.walk_forward_liga(A, t0, t1, meia_vida=365.0)
    saida["baselines"]["B_frequencia"] = md.walk_forward_frequencia(A, t0, t1, ymax_tot, ymax_time)
    for nome, var in md.VARIANTES.items():
        pontos = []
        for hp in grade(nome):
            pontos.append({"hp": hp, "res": md.walk_forward(A, var, hp, t0, t1)})
        saida["variantes"][nome] = pontos
        print(f"{mercado} {nome}: {len(pontos)} pontos de grade, {time.time() - ini:.0f}s", flush=True)
    # dados alinhados a A (para a avaliação não precisar remontar)
    saida["A"] = {"day": A.day, "yh": A.yh, "ya": A.ya, "comp": A.comp, "tipo": A.tipo, "n_prev_c": A.n_prev_c,
                  "n_prev_f": A.n_prev_f, "ids": [j.id for j in A.jogos], "comp_nome": [j.comp for j in A.jogos],
                  "temporada": [j.temporada for j in A.jogos], "ref_conhecido": (A.ref < A.n_ref)}
    with (PASTA / "dados" / f"etapa_d_{mercado}{'_sens_serieD' if sensibilidade else ''}.pkl").open("wb") as f:
        pickle.dump(saida, f)
    print("ok", mercado, f"{time.time() - ini:.0f}s", flush=True)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in ("escanteios", "cartoes") or (len(sys.argv) == 3 and sys.argv[2] != "--sensibilidade-serie-d"):
        raise SystemExit("uso: python experimentos/backtest_d.py escanteios|cartoes [--sensibilidade-serie-d]")
    main(sys.argv[1], len(sys.argv) == 3)
