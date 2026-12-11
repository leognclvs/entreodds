"""
Avaliação do backtest do v0: métricas por liga, por tipo de competição e agregadas, sempre com tamanho
de amostra e intervalo de incerteza (bootstrap de 95%).

Lê `dados/previsoes_*.parquet` (gerados por `backtest_v0.py`) e grava tabelas em
`resultados/etapa_a/` (versionadas). Nada de banco aqui.

Como ler as tabelas (detalhes em docs/BACKTEST.md):
  * colunas `media`, `ic_baixo`, `ic_alto`: perda média por partida e seu IC95% por bootstrap;
  * linhas `modelo = v0_menos_freq` / `v0_menos_igual`: diferença PAREADA de perda (v0 - baseline).
    Negativa = v0 melhor. `ic_alto < 0` => v0 melhor com evidência; `ic_baixo > 0` => v0 PIOR com
    evidência; IC contendo 0 => sem evidência de diferença;
  * `classe_amostra`: publicavel (n>=300), indicativo (100<=n<300), amostra_insuficiente (n<100).

Rodar (de `backend-eo/`):   python experimentos\\avaliar_v0.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metricas as M  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SAIDA = PASTA / "resultados" / "etapa_a"

MODELOS = {"v0": "v0", "fr": "freq_liga", "ig": "igual"}


def _perdas_1x2(df: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    y = df["y"].to_numpy()
    saida = {}
    for pref, nome in MODELOS.items():
        P = df[[f"{pref}_c", f"{pref}_e", f"{pref}_f"]].to_numpy()
        saida[nome] = {"brier": M.brier_1x2(P, y), "logloss": M.logloss_1x2(P, y), "rps": M.rps_1x2(P, y), "acerto": M.acerto_1x2(P, y)}
    return saida


def _perdas_bin(df: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    y = df["y"].to_numpy().astype(float)
    return {nome: {"brier": M.brier_bin(df[pref].to_numpy(), y), "logloss": M.logloss_bin(df[pref].to_numpy(), y),
                   "acerto": M.acerto_bin(df[pref].to_numpy(), y)} for pref, nome in MODELOS.items()}


def _linhas_metricas(nivel: str, grupo: str, subconjunto: str, mercado: str, linha: float, perdas: dict, n: int, rng_nome: str) -> list[dict]:
    """Uma linha por (modelo, métrica) e por diferença pareada v0 - baseline, com IC por bootstrap."""
    rng = M.rng_do_grupo(f"{nivel}|{grupo}|{subconjunto}|{mercado}|{linha}")
    idx = M.indices_bootstrap(n, rng)
    saida = []
    base = {"nivel": nivel, "grupo": grupo, "subconjunto": subconjunto, "mercado": mercado, "linha": linha, "n": n, "classe_amostra": M.classe_amostra(n)}
    for modelo, d in perdas.items():
        for metrica, vetor in d.items():
            if metrica == "acerto":
                lo, hi = M.wilson(float(vetor.sum()), n)
                saida.append({**base, "modelo": modelo, "metrica": metrica, "media": float(vetor.mean()), "ic_baixo": lo, "ic_alto": hi})
            else:
                saida.append({**base, "modelo": modelo, "metrica": metrica, **M.resumo_ic(vetor, idx)})
    for baseline, rotulo in (("freq_liga", "v0_menos_freq"), ("igual", "v0_menos_igual")):
        for metrica in perdas["v0"]:
            if metrica == "acerto":
                continue
            saida.append({**base, "modelo": rotulo, "metrica": metrica, **M.resumo_diferenca(perdas["v0"][metrica], perdas[baseline][metrica], idx)})
    return saida


def _curvas(nivel: str, grupo: str, subconjunto: str, mercado: str, linha: float, df: pd.DataFrame) -> list[dict]:
    y = df["y"].to_numpy().astype(float)
    saida = []
    for pref, nome in (("v0", "v0"), ("fr", "freq_liga")):
        p = df[pref].to_numpy()
        for f in M.curva_calibracao(p, y):
            saida.append({"nivel": nivel, "grupo": grupo, "subconjunto": subconjunto, "mercado": mercado, "linha": linha, "modelo": nome, **f,
                          "faixa_com_amostra_pequena": f["n"] < 30})
    return saida


def _curvas_1x2(nivel: str, grupo: str, subconjunto: str, df: pd.DataFrame) -> list[dict]:
    """Calibração do 1X2 em 'um contra o resto': empilha as 3 classes (casa, empate, fora)."""
    y = df["y"].to_numpy()
    saida = []
    for pref, nome in (("v0", "v0"), ("fr", "freq_liga")):
        for k, cls in enumerate(("c", "e", "f")):
            p = df[f"{pref}_{cls}"].to_numpy()
            for f in M.curva_calibracao(p, (y == k).astype(float)):
                saida.append({"nivel": nivel, "grupo": grupo, "subconjunto": subconjunto, "mercado": "1x2", "linha": float(k), "modelo": nome, **f,
                              "faixa_com_amostra_pequena": f["n"] < 30})
    return saida


def avaliar() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    d1 = pd.read_parquet(DADOS / "previsoes_1x2.parquet")
    db = pd.read_parquet(DADOS / "previsoes_binarios.parquet")
    dp = pd.read_parquet(DADOS / "previsoes_placar.parquet")
    pa = pd.read_parquet(DADOS / "partidas_avaliadas.parquet")
    estaveis = set(pa.loc[pa["estavel"] == 1, "match_id"])
    # O campo Competition.format do banco está como "liga" em TODAS as competições (inclusive copas), então não
    # serve para separar tipos. Usamos a classificação manual `tipos_competicao.csv` (a confirmar pelo usuário).
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    for df in (d1, db, dp):
        df["estavel"] = df["match_id"].isin(estaveis)
        df["format"] = df["competition"].map(tipos).fillna("A_CLASSIFICAR")

    # Grupos: cada competição, cada tipo (liga/copa/misto) e o conjunto de todas as ligas.
    def grupos(df: pd.DataFrame):
        for (cid, nome), g in df.groupby(["competition_id", "competition"]):
            yield "competicao", nome, g
        for fmt, g in df.groupby("format"):
            yield "tipo", fmt, g
        yield "geral", "todas_as_competicoes", df

    metricas, curvas = [], []
    macro_distribuicoes: dict[tuple, list[np.ndarray]] = {}
    for sub in ("todas", "estavel"):
        filtro = (lambda d: d) if sub == "todas" else (lambda d: d[d["estavel"]])
        for nivel, nome, g in grupos(filtro(d1)):
            if len(g) == 0:
                continue
            perdas = _perdas_1x2(g)
            metricas += _linhas_metricas(nivel, nome, sub, "1x2", 0.0, perdas, len(g), "")
            if nivel == "tipo" or nivel == "geral" or len(g) >= M.N_PUBLICAVEL:
                curvas += _curvas_1x2(nivel, nome, sub, g)
        for (nivel, nome, g) in grupos(filtro(dp)):
            if len(g) == 0:
                continue
            y_ = g["v0"].to_numpy()
            perdas = {"v0": {"logloss": M.logloss_prob_alvo(g["v0"].to_numpy())}, "freq_liga": {"logloss": M.logloss_prob_alvo(g["fr"].to_numpy())},
                      "igual": {"logloss": M.logloss_prob_alvo(g["ig"].to_numpy())}}
            linhas = _linhas_metricas(nivel, nome, sub, "placar_exato", 0.0, perdas, len(g), "")
            for ac in ("v0_top1", "v0_top3"):
                lo, hi = M.wilson(float(g[ac].sum()), len(g))
                linhas.append({"nivel": nivel, "grupo": nome, "subconjunto": sub, "mercado": "placar_exato", "linha": 0.0, "n": len(g),
                               "classe_amostra": M.classe_amostra(len(g)), "modelo": "v0", "metrica": ac, "media": float(g[ac].mean()), "ic_baixo": lo, "ic_alto": hi})
            metricas += linhas
        for (mercado, linha), gm in filtro(db).groupby(["mercado", "linha"]):
            for nivel, nome, g in grupos(gm):
                if len(g) == 0:
                    continue
                perdas = _perdas_bin(g)
                metricas += _linhas_metricas(nivel, nome, sub, mercado, float(linha), perdas, len(g), "")
                principal = (mercado, linha) in (("total", 2.5), ("btts", 0.0))
                if nivel in ("tipo", "geral") or (principal and len(g) >= M.N_PUBLICAVEL):
                    curvas += _curvas(nivel, nome, sub, mercado, float(linha), g)

    tabela = pd.DataFrame(metricas)
    tabela.to_csv(SAIDA / "metricas.csv", index=False, encoding="utf-8")
    pd.DataFrame(curvas).to_csv(SAIDA / "calibracao.csv", index=False, encoding="utf-8")

    # Cobertura do modelo por competição (quantos jogos o v0 consegue prever e quem fica de fora).
    q = pd.read_csv(DADOS / "qualidade_competicao_temporada.csv")
    tipos_q = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    q["format"] = q["competition"].map(tipos_q).fillna("A_CLASSIFICAR")
    todos = q.groupby(["competition_id", "competition"]).agg(formato=("format", "first"), n_jogos=("n_jogos", "sum"),
                                                            temporadas=("season", "nunique")).reset_index()
    prev = pa.groupby("competition_id").agg(n_previstos=("match_id", "count"), n_estaveis=("estavel", "sum")).reset_index()
    cob = todos.merge(prev, on="competition_id", how="left").fillna({"n_previstos": 0, "n_estaveis": 0})
    cob["pct_previsto"] = cob["n_previstos"] / cob["n_jogos"]
    cob["classe_amostra_1x2"] = cob["n_previstos"].astype(int).map(M.classe_amostra)

    def motivo(r):
        if r["n_previstos"] >= M.N_PUBLICAVEL:
            return ""
        if r["n_previstos"] == 0:
            return "nenhuma previsão possível (poucos jogos por time na temporada ou sem nomes de time)"
        return "poucos jogos avaliáveis: " + ("copa/mata-mata, cada time joga poucas partidas por temporada" if "copa" in str(r["formato"]) else "temporada curta ou competição pequena")

    cob["motivo_se_nao_publicavel"] = cob.apply(motivo, axis=1)
    cob.sort_values("n_previstos", ascending=False).to_csv(SAIDA / "cobertura_modelo.csv", index=False, encoding="utf-8")
    q.to_csv(SAIDA / "qualidade_dados_competicao_temporada.csv", index=False, encoding="utf-8")
    print(f"Tabelas gravadas em {SAIDA}")


if __name__ == "__main__":
    avaliar()
