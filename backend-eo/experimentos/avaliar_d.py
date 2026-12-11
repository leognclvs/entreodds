"""
Etapa (d) — avaliação de escanteios e cartões (DESENVOLVIMENTO, sem confirmação).

Uso:  python experimentos\\avaliar_d.py          (depois de `backtest_d.py escanteios` e `backtest_d.py cartoes`)
Lê `dados/etapa_d_<mercado>.pkl`, escolhe os hiperparâmetros POR BLOCO usando só o bloco anterior (log score do total),
emenda as previsões dos blocos e compara com os baselines. Grava `resultados/etapa_d/`.
"""
from __future__ import annotations

import csv
import json
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados_d as dd  # noqa: E402
import metricas as mt  # noqa: E402
import modelo_d as md  # noqa: E402

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "resultados" / "etapa_d"
DIAS = 86400.0


def _dia(a, m, d):
    return datetime(a, m, d, tzinfo=timezone.utc).timestamp() / DIAS


#: (nome, início, fim, janela de seleção = (início, fim))
BLOCOS = [
    ("O1", _dia(2025, 8, 1), _dia(2026, 2, 1), (_dia(2025, 2, 1), _dia(2025, 8, 1))),
    ("O2", _dia(2026, 2, 1), _dia(2026, 7, 1), (_dia(2025, 8, 1), _dia(2026, 2, 1))),
    ("O3", _dia(2026, 7, 1), _dia(2026, 10, 5), (_dia(2026, 2, 1), _dia(2026, 7, 1))),
    ("O4", _dia(2026, 10, 5), _dia(2026, 12, 1), (_dia(2026, 7, 1), _dia(2026, 10, 5))),
]
LINHAS = {"escanteios": (8.5, 9.5, 10.5, 11.5), "cartoes": (2.5, 3.5, 4.5, 5.5)}
LINHA_PRINCIPAL = {"escanteios": 9.5, "cartoes": 3.5}   # linhas usadas pelo Bolão
ESCADA = ["L0_liga", "L1_time", "L2_time_rival", "L3_time_rival_arbitro"]
REFERENCIA = "B1_liga_NB"


# ───────────────────────── perdas por jogo ─────────────────────────

def logscore(pmf: np.ndarray, y: np.ndarray) -> np.ndarray:
    yy = np.minimum(y.astype(int), pmf.shape[1] - 1)
    return -np.log(np.maximum(pmf[np.arange(len(y)), yy], mt.EPS_LOG))


def rps(pmf: np.ndarray, y: np.ndarray) -> np.ndarray:
    cdf = np.cumsum(pmf, axis=1)[:, :-1]
    ind = (np.arange(pmf.shape[1] - 1)[None, :] >= y[:, None]).astype(float)
    return np.sum((cdf - ind) ** 2, axis=1)


def perdas(pm: dict, A: dict, ix: np.ndarray, linhas: tuple) -> dict:
    """Vetores por jogo (n = len(ix)) de todas as perdas de um modelo."""
    yt = (A["yh"] + A["ya"])[ix]
    out = {"ls_tot": logscore(pm["pmf_tot"], yt), "rps_tot": rps(pm["pmf_tot"], yt),
           "ls_time": 0.5 * (logscore(pm["pmf_h"], A["yh"][ix]) + logscore(pm["pmf_a"], A["ya"][ix]))}
    for L in linhas:
        p = md.prob_over(pm["pmf_tot"], L)
        yo = (yt > L).astype(float)
        out[f"brier_{L}"] = (p - yo) ** 2
        out[f"ll_{L}"] = -np.log(np.maximum(np.where(yo == 1, p, 1 - p), mt.EPS_LOG))
        out[f"p_{L}"] = p
    return out


# ───────────────────────── seleção por bloco e emenda ─────────────────────────

def emendar(R: dict, A: dict, variante: str) -> tuple[dict, list]:
    """Para cada bloco escolhe o ponto da grade pelo log score do total na janela anterior e emenda as previsões do bloco."""
    ixs = R["variantes"][variante][0]["res"]["ix"]
    day = A["day"][ixs]
    L = []
    for ponto in R["variantes"][variante]:
        r = ponto["res"]
        assert np.array_equal(r["ix"], ixs)
        kt = np.array([md.k_de(i) for i in r["inv_k_tot"]])
        pm = md.pmf_nb(r["m_h"] + r["m_a"], kt, R["ymax_tot"])
        L.append(logscore(pm, (A["yh"] + A["ya"])[ixs]))
    L = np.array(L)
    escolhas, partes = [], []
    for nome, ini, fim, (si, sf) in BLOCOS:
        sel = (day >= si) & (day < sf)
        medias = L[:, sel].mean(axis=1)
        melhor = int(np.argmin(medias))
        hp = R["variantes"][variante][melhor]["hp"]
        escolhas.append({"bloco": nome, "hp": {k: getattr(hp, k) for k in ("meia_vida", "lam_time", "lam_arb", "lam_comp")},
                         "n_selecao": int(sel.sum()), "logscore_selecao": float(medias[melhor])})
        blk = (day >= ini) & (day < fim)
        r = R["variantes"][variante][melhor]["res"]
        partes.append({k: r[k][blk] for k in ("ix", "m_h", "m_a", "inv_k_tot", "inv_k_time")})
    res = {k: np.concatenate([p[k] for p in partes]) for k in partes[0]}
    return res, escolhas


def pmfs_baseline(R: dict, nome: str, poisson: bool) -> dict:
    b = R["baselines"][nome]
    if nome == "B_frequencia":
        return b
    return {"ix": b["ix"], **md.pmfs_de(b, R["ymax_tot"], R["ymax_time"], poisson=poisson)}


def recortar(pm: dict, ix_universo: np.ndarray) -> dict:
    pos = np.searchsorted(pm["ix"], ix_universo)
    assert np.array_equal(pm["ix"][pos], ix_universo)
    return {k: v[pos] for k, v in pm.items() if k != "ix"}


# ───────────────────────── relatório ─────────────────────────

def f_ic(d: dict) -> str:
    marca = "✔" if d["ic_alto"] < 0 else ("✘" if d["ic_baixo"] > 0 else "~")
    return f'{d["media"]:+.4f} [{d["ic_baixo"]:+.4f}; {d["ic_alto"]:+.4f}] {marca}'


def tabela(cab: list[str], linhas: list[list]) -> str:
    s = "| " + " | ".join(cab) + " |\n|" + "---|" * len(cab) + "\n"
    return s + "\n".join("| " + " | ".join(str(c) for c in l) + " |" for l in linhas) + "\n"


def avaliar(mercado: str, sens: bool = False) -> dict:
    global SAIDA
    suf = "_sens_serieD" if sens else ""
    SAIDA = PASTA / "resultados" / "etapa_d" / ("sensibilidade_serie_d" if sens else "")
    R = pickle.load((PASTA / "dados" / f"etapa_d_{mercado}{suf}.pkl").open("rb"))
    A = R["A"]
    linhas = LINHAS[mercado]
    lp = LINHA_PRINCIPAL[mercado]
    modelos_pm, escolhas = {}, {}
    # universo de teste: jogos dos blocos O1..O4
    ixs_all = R["variantes"]["L0_liga"][0]["res"]["ix"]
    ini_teste, fim_teste = BLOCOS[0][1], BLOCOS[-1][2]
    ix_u = ixs_all[(A["day"][ixs_all] >= ini_teste) & (A["day"][ixs_all] < fim_teste)]
    for v in ESCADA:
        res, esc = emendar(R, A, v)
        escolhas[v] = esc
        base = {"ix": res["ix"], **md.pmfs_de(res, R["ymax_tot"], R["ymax_time"])}
        modelos_pm[v] = recortar(base, ix_u)
        modelos_pm[v + "__Poisson"] = recortar({"ix": res["ix"], **md.pmfs_de(res, R["ymax_tot"], R["ymax_time"], poisson=True)}, ix_u)
    modelos_pm["B1_liga_NB"] = recortar(pmfs_baseline(R, "B_liga_expansivel", False), ix_u)
    modelos_pm["B1_liga_Poisson"] = recortar(pmfs_baseline(R, "B_liga_expansivel", True), ix_u)
    modelos_pm["B2_liga_decaida365_NB"] = recortar(pmfs_baseline(R, "B_liga_decaida_365", False), ix_u)
    modelos_pm["B3_frequencia"] = recortar(pmfs_baseline(R, "B_frequencia", False), ix_u)
    P = {nome: perdas(pm, A, ix_u, linhas) for nome, pm in modelos_pm.items()}
    n = len(ix_u)
    tipo = A["tipo"][ix_u]
    blocos_jogo = np.array([next(b[0] for b in BLOCOS if b[1] <= A["day"][i] < b[2]) for i in ix_u])
    nmin = np.minimum(A["n_prev_c"][ix_u], A["n_prev_f"][ix_u])
    sala = {"0 jogos": nmin == 0, "1 a 3 jogos": (nmin >= 1) & (nmin < 4), "4 ou mais": nmin >= 4}
    ref_ok = np.asarray(A["ref_conhecido"])[ix_u]

    def idx_para(nome: str, m: int):
        return mt.indices_bootstrap(m, mt.rng_do_grupo(f"d:{mercado}:{nome}"))

    idx = idx_para("global", n)
    chaves = ["ls_tot", "rps_tot", "ls_time"] + [f"brier_{L}" for L in linhas] + [f"ll_{L}" for L in linhas]
    out = {"mercado": mercado, "n": int(n), "escolhas": escolhas, "linhas": linhas, "linha_principal": lp}
    md_txt = [f"# Etapa (d) — {mercado}: resultados (DESENVOLVIMENTO, sem confirmação)\n",
              f"Jogos de teste: **n = {n}** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.\n"]

    # 1) métricas absolutas e Δ contra a referência
    nomes = ["B3_frequencia", "B1_liga_Poisson", "B1_liga_NB", "B2_liga_decaida365_NB"] + ESCADA + [v + "__Poisson" for v in ESCADA]
    linhas_t, csv_rows = [], []
    for nome in nomes:
        row = [nome]
        for k in ("ls_tot", "rps_tot", f"brier_{lp}", f"ll_{lp}", "ls_time"):
            row.append(f"{P[nome][k].mean():.4f}")
        dls = mt.resumo_diferenca(P[nome]["ls_tot"], P[REFERENCIA]["ls_tot"], idx) if nome != REFERENCIA else None
        dbr = mt.resumo_diferenca(P[nome][f"brier_{lp}"], P[REFERENCIA][f"brier_{lp}"], idx) if nome != REFERENCIA else None
        row += [f_ic(dls) if dls else "(referência)", f_ic(dbr) if dbr else "(referência)"]
        linhas_t.append(row)
        csv_rows.append({"modelo": nome, "n": n, **{k: float(P[nome][k].mean()) for k in chaves},
                         "d_ls_tot_vs_ref": dls["media"] if dls else 0.0, "d_ls_tot_ic_baixo": dls["ic_baixo"] if dls else 0.0,
                         "d_ls_tot_ic_alto": dls["ic_alto"] if dls else 0.0,
                         "d_brier_principal_vs_ref": dbr["media"] if dbr else 0.0,
                         "d_brier_principal_ic_baixo": dbr["ic_baixo"] if dbr else 0.0, "d_brier_principal_ic_alto": dbr["ic_alto"] if dbr else 0.0})
    md_txt.append(f"## 1. Todos os modelos (referência: {REFERENCIA}; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)\n")
    md_txt.append(tabela(["modelo", "log score total", "RPS total", f"Brier Over {lp}", f"log loss Over {lp}", "log score por time",
                          "Δ log score total vs ref [IC95]", f"Δ Brier Over {lp} vs ref [IC95]"], linhas_t))

    # 2) escada de ablação com a regra pré-registrada
    esc_rows, cadeia_ok, ultimo = [], True, ESCADA[0]
    for i, v in enumerate(ESCADA):
        if i == 0:
            d0 = mt.resumo_diferenca(P[v]["ls_tot"], P[REFERENCIA]["ls_tot"], idx)
            esc_rows.append([v, "(base da escada)", "(base)", f_ic(d0), "—"])
            continue
        d = mt.resumo_diferenca(P[v]["ls_tot"], P[ESCADA[i - 1]]["ls_tot"], idx)
        dref = mt.resumo_diferenca(P[v]["ls_tot"], P[REFERENCIA]["ls_tot"], idx)
        d_l0 = mt.resumo_diferenca(P[v]["ls_tot"], P[ESCADA[0]]["ls_tot"], idx)
        ganha = d["ic_alto"] < 0
        cadeia_ok = cadeia_ok and ganha
        if cadeia_ok:
            ultimo = v
        esc_rows.append([v, f_ic(d), f_ic(d_l0), f_ic(dref), "GANHA o lugar" if ganha else "não ganha (IC contém 0 ou é pior)"])
    md_txt.append("## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)\n")
    md_txt.append(tabela(["degrau", "Δ log score total vs degrau anterior [IC95]", "Δ vs L0 (informativo, fora da regra) [IC95]", "Δ vs B1_liga_NB [IC95]", "veredito da regra"], esc_rows))
    md_txt.append(f"**Último degrau da cadeia ininterrupta: {ultimo}.**\n")
    out["ultimo_degrau"] = ultimo
    melhor = ultimo
    destaque = [melhor] + ([ESCADA[-1]] if ESCADA[-1] != melhor else [])

    # 3) todas as linhas Over/Under: melhor degrau contra a referência
    ln = []
    for L in linhas:
        for nome in destaque + ["B3_frequencia"]:
            d = mt.resumo_diferenca(P[nome][f"brier_{L}"], P[REFERENCIA][f"brier_{L}"], idx)
            dl = mt.resumo_diferenca(P[nome][f"ll_{L}"], P[REFERENCIA][f"ll_{L}"], idx)
            ln.append([L, nome, f'{P[nome][f"brier_{L}"].mean():.4f}', f'{P[REFERENCIA][f"brier_{L}"].mean():.4f}', f_ic(d), f_ic(dl)])
    md_txt.append(f"## 3. Por linha Over/Under ({melhor} e frequência contra {REFERENCIA})\n")
    md_txt.append(tabela(["linha", "modelo", "Brier modelo", "Brier ref", "ΔBrier [IC95]", "Δ log loss [IC95]"], ln))

    # 4) por bloco, por tipo, por histórico do time
    def dif_grupo(mask, nome_grupo, modelo):
        m = int(mask.sum())
        if m < 2:
            return None
        ii = idx_para(nome_grupo, m)
        d = mt.resumo_diferenca(P[modelo]["ls_tot"][mask], P[REFERENCIA]["ls_tot"][mask], ii)
        db = mt.resumo_diferenca(P[modelo][f"brier_{lp}"][mask], P[REFERENCIA][f"brier_{lp}"][mask], ii)
        return m, mt.classe_amostra(m), d, db

    for titulo, mapa in (("4. Por bloco temporal", {b[0]: blocos_jogo == b[0] for b in BLOCOS}),
                         ("5. Por tipo de competição", {t: tipo == t for t in ("liga", "misto", "copa")}),
                         ("6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos)", sala),
                         ("7. Por árbitro conhecido", {"árbitro conhecido": ref_ok, "árbitro desconhecido": ~ref_ok})):
        rows = []
        for g, mask in mapa.items():
            for mod in destaque:
                r = dif_grupo(mask, f"{titulo}:{g}", mod)
                if r:
                    m, cl, d, db = r
                    rows.append([g, mod, m, cl, f_ic(d), f_ic(db)])
        md_txt.append(f"## {titulo} (contra {REFERENCIA})\n")
        md_txt.append(tabela(["grupo", "modelo", "n", "amostra", "Δ log score total [IC95]", f"Δ Brier Over {lp} [IC95]"], rows))

    # 5) calibração da linha principal
    cal = []
    yt = (A["yh"] + A["ya"])[ix_u]
    yo = (yt > lp).astype(float)
    for nome in (REFERENCIA, "B3_frequencia", melhor):
        p = P[nome][f"p_{lp}"]
        cal.append([nome, f"{mt.erro_calibracao_esperado(p, yo):.4f}", f"{p.mean():.3f}", f"{yo.mean():.3f}"])
        for b in mt.curva_calibracao(p, yo):
            csv_rows.append({"modelo": nome, "calibracao_faixa": str(b)})
    md_txt.append(f"## 8. Calibração da linha {lp} (ECE; média prevista; frequência observada)\n")
    md_txt.append(tabela(["modelo", "ECE", "prob. média", "observado"], cal))

    # 6) hiperparâmetros escolhidos por bloco
    md_txt.append("## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)\n")
    hp_rows = [[v, e["bloco"], e["hp"]["lam_comp"], e["hp"]["meia_vida"], e["hp"]["lam_time"] if "time" in v or "L" in v else "—", e["hp"]["lam_arb"] if "arbitro" in v else "—", e["n_selecao"]]
               for v in ESCADA for e in escolhas[v]]
    md_txt.append(tabela(["degrau", "bloco", "λ competição", "meia-vida (dias)", "λ time", "λ árbitro", "n seleção"], hp_rows))

    # sensibilidade: todos os pontos da grade, sem seleção, no universo de teste (diagnóstico)
    sens = []
    for v in ESCADA:
        deltas = []
        for ponto in R["variantes"][v]:
            r = ponto["res"]
            pm = recortar({"ix": r["ix"], **md.pmfs_de(r, R["ymax_tot"], R["ymax_time"])}, ix_u)
            deltas.append(float(logscore(pm["pmf_tot"], (A["yh"] + A["ya"])[ix_u]).mean() - P[REFERENCIA]["ls_tot"].mean()))
        sens.append([v, len(deltas), f"{min(deltas):+.4f}", f"{np.median(deltas):+.4f}", f"{max(deltas):+.4f}", f"{sum(d < 0 for d in deltas)} de {len(deltas)}"])
    md_txt.append("## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)\n")
    md_txt.append(tabela(["degrau", "pontos", "mínimo", "mediana", "máximo", "pontos melhores que B1"], sens))
    out["sensibilidade"] = sens

    # 7) dispersão
    out["inv_k_total_medio_B1"] = float(np.mean(R["baselines"]["B_liga_expansivel"]["inv_k_tot"]))
    out["inv_k_time_medio_B1"] = float(np.mean(R["baselines"]["B_liga_expansivel"]["inv_k_time"]))
    md_txt.append(f"## 10. Dispersão (B1, média dos reajustes): 1/k do total = {out['inv_k_total_medio_B1']:.3f}; 1/k por time = {out['inv_k_time_medio_B1']:.3f} "
                  "(0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).\n")
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / f"resultados_{mercado}.md").write_text("\n".join(md_txt), encoding="utf-8")
    with (SAIDA / f"metricas_{mercado}.csv").open("w", encoding="utf-8", newline="") as f:
        campos = sorted({k for r_ in csv_rows for k in r_})
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(csv_rows)
    (SAIDA / f"hiperparametros_{mercado}.json").write_text(json.dumps(escolhas, ensure_ascii=False, indent=1), encoding="utf-8")
    (SAIDA / f"contagens_{mercado}.json").write_text(json.dumps(R["contagens"], ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    if "--sensibilidade-serie-d" in sys.argv:
        r = avaliar("escanteios", True)
        print("sensibilidade escanteios n =", r["n"], "último degrau:", r["ultimo_degrau"])
        raise SystemExit
    for m in ("escanteios", "cartoes"):
        r = avaliar(m)
        print(m, "n =", r["n"], "último degrau:", r["ultimo_degrau"])
