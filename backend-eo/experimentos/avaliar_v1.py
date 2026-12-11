"""
Avaliação da v1 em DESENVOLVIMENTO (2025-08-01 até antes do corte do lacrado), com IC95 pareado, cobertura e por liga.

Metas aprovadas (docs/DECISOES.md, F2), avaliadas na média MACRO das ligas publicáveis E por liga:
  (i)  1X2: Brier e RPS da v1 melhores que o Elo, com IC pareado inteiro < 0; senão "empate com o Elo".
  (ii) Over 2,5, Ambos Marcam e placar exato melhores que o Poisson-liga, e ECE não pior que o dele.
Plano B: híbrido (total/placar do Poisson-liga + 1X2 do Elo), avaliado ao lado.

Convenções: menor é melhor; Δ = A − B; ✔ A melhor (IC95 < 0), ✘ A pior (IC95 > 0), ~ sem evidência.
Rodar: python experimentos\\avaliar_v1.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metricas as M  # noqa: E402
import v0c  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS, SAIDA = PASTA / "dados", PASTA / "resultados" / "etapa_v1"
VARIANTES_V1 = ["v1", "v1_sem_decaimento", "v1_sem_prior_temporada", "v1_sem_rating_compartilhado", "v1_sem_shrinkage", "v1_sem_xg",
                "v1_ancoragem_forte", "v1_sem_ancoragem", "v1_mando_global"]
LINHAS_TOTAL = (0.5, 1.5, 2.5, 3.5)
MERC = [("total", L) for L in LINHAS_TOTAL] + [("btts", 0.0)]
BOOT_ECE = 400  # reamostragens do bootstrap do ECE (mais caro; 400 basta para IC95 aproximado)


def selo(lo, hi):
    return "✔" if hi < 0 else "✘" if lo > 0 else "~"


def fmt(r):
    return f"{r['media']:+.4f} [{r['ic_baixo']:+.4f}; {r['ic_alto']:+.4f}] {selo(r['ic_baixo'], r['ic_alto'])}"


class Avaliacao:
    def __init__(self):
        df = pd.read_parquet(DADOS / "etapav1_lambdas.parquet")
        self.df = df.reset_index(drop=True)
        self.n = len(df)
        self.hs, self.as_ = df.hs.to_numpy(), df["as_"].to_numpy()
        self.y1 = np.where(self.hs > self.as_, 0, np.where(self.hs == self.as_, 1, 2))
        self.verd = {("total", L): (self.hs + self.as_ > L).astype(float) for L in LINHAS_TOTAL}
        self.verd[("btts", 0.0)] = ((self.hs > 0) & (self.as_ > 0)).astype(float)
        self.pool = df["v0_lh"].notna().to_numpy()
        self.cache = {}

    def _de_lambda(self, lh, la, normalizar):
        ok = ~np.isnan(lh)
        n = self.n
        p1 = np.full((n, 3), np.nan)
        pb = {k: np.full(n, np.nan) for k in MERC}
        ex = np.full(n, np.nan)
        if ok.any():
            m = v0c.matriz(lh[ok], la[ok], normalizar)
            mk = v0c.mercados(m)
            p1[ok] = mk["1x2"]
            for k in MERC:
                pb[k][ok] = mk[k]
            ex[ok] = v0c.prob_placar(m, self.hs[ok], self.as_[ok])
        return {"p1": p1, "bin": pb, "exact": ex, "lam": lh + la}

    def modelo(self, nome):
        if nome in self.cache:
            return self.cache[nome]
        d = self.df
        if nome in VARIANTES_V1:
            r = self._de_lambda(d[f"lh__{nome}"].to_numpy(), d[f"la__{nome}"].to_numpy(), True)
        elif nome == "v0":
            r = self._de_lambda(d.v0_lh.to_numpy(), d.v0_la.to_numpy(), False)
        elif nome == "v0cf":
            r = self._de_lambda(d.cf_lh.to_numpy(), d.cf_la.to_numpy(), True)
        elif nome == "poisson_liga":
            r = self._de_lambda(d.pl_lh.to_numpy(), d.pl_la.to_numpy(), False)
        elif nome == "elo":
            r = {"p1": d[["elo_c", "elo_e", "elo_f"]].to_numpy(), "bin": None, "exact": None, "lam": None}
        elif nome == "igual":
            r = {"p1": np.full((self.n, 3), 1 / 3), "bin": {k: np.full(self.n, 0.5) for k in MERC}, "exact": np.full(self.n, 1 / 121), "lam": None}
        elif nome == "hibrido":   # plano B: 1X2 do Elo, totais e placar do Poisson-liga
            pl, elo = self.modelo("poisson_liga"), self.modelo("elo")
            r = {"p1": elo["p1"], "bin": pl["bin"], "exact": pl["exact"], "lam": pl["lam"]}
        else:
            raise KeyError(nome)
        self.cache[nome] = r
        return r

    def perdas(self, nome):
        r = self.modelo(nome)
        out = {"brier_1x2": M.brier_1x2(r["p1"], self.y1), "rps_1x2": M.rps_1x2(r["p1"], self.y1), "ll_1x2": M.logloss_1x2(r["p1"], self.y1)}
        if r["bin"] is not None:
            out["brier_o25"] = M.brier_bin(r["bin"][("total", 2.5)], self.verd[("total", 2.5)])
            out["brier_btts"] = M.brier_bin(r["bin"][("btts", 0.0)], self.verd[("btts", 0.0)])
            out["ll_placar"] = M.logloss_prob_alvo(r["exact"])
        return out


ROT = {"brier_1x2": "Brier 1X2", "rps_1x2": "RPS 1X2", "ll_1x2": "LogLoss 1X2", "brier_o25": "Brier Over2,5", "brier_btts": "Brier BTTS", "ll_placar": "LogLoss placar"}


def md(df):
    df = df.round(4)
    cab = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "|".join("---" for _ in df.columns) + "|\n"
    return cab + "".join("| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) else str(v) for v in r) + " |\n" for r in df.itertuples(index=False))


def ece_modelo(A, nome, mask, mercado):
    r = A.modelo(nome)
    p = r["p1"][mask, 0] if mercado == "1x2_casa" else r["bin"][mercado][mask]
    y = (A.y1[mask] == 0).astype(float) if mercado == "1x2_casa" else A.verd[mercado][mask]
    return M.erro_calibracao_esperado(p, y)


def ece_dif_ic(A, a, b, mask, mercado, rng):
    """ECE(a) − ECE(b) com IC95 por bootstrap (reamostra partidas)."""
    pa = A.modelo(a)["bin"][mercado][mask]
    pb = A.modelo(b)["bin"][mercado][mask]
    y = A.verd[mercado][mask]
    n = len(y)
    pt = M.erro_calibracao_esperado(pa, y) - M.erro_calibracao_esperado(pb, y)
    ds = []
    for _ in range(BOOT_ECE):
        i = rng.integers(0, n, n)
        ds.append(M.erro_calibracao_esperado(pa[i], y[i]) - M.erro_calibracao_esperado(pb[i], y[i]))
    return {"media": pt, "ic_baixo": float(np.quantile(ds, .025)), "ic_alto": float(np.quantile(ds, .975))}


def tabela_modelos(A, mask, grupo, modelos, referencia_1x2="elo", referencia_tot="poisson_liga", total_finalizadas=None):
    n = int(mask.sum())
    idx_m = np.where(mask)[0]
    rng = M.rng_do_grupo(f"v1|{grupo}")
    idx = M.indices_bootstrap(n, rng)
    P = {m: {k: v[idx_m] for k, v in A.perdas(m).items()} for m in modelos}
    gols = (A.hs + A.as_)[idx_m].mean()
    linhas = []
    for m in modelos:
        lin = {"modelo": m, "n": n}
        for k, nome in ROT.items():
            lin[nome] = P[m][k].mean() if k in P[m] else np.nan
        lam = A.modelo(m)["lam"]
        lin["viés λ total %"] = 100 * (np.nanmean(lam[idx_m]) / gols - 1) if lam is not None else np.nan
        for k in ("brier_1x2", "rps_1x2"):
            if m != referencia_1x2 and referencia_1x2 in P:
                lin[f"Δ{ROT[k]} vs {referencia_1x2}"] = fmt(M.resumo_diferenca(P[m][k], P[referencia_1x2][k], idx))
        for k in ("brier_o25", "brier_btts", "ll_placar"):
            if k in P[m] and m != referencia_tot and referencia_tot in P:
                lin[f"Δ{ROT[k]} vs {referencia_tot}"] = fmt(M.resumo_diferenca(P[m][k], P[referencia_tot][k], idx))
        linhas.append(lin)
    return pd.DataFrame(linhas)


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    A = Avaliacao()
    df = A.df
    pool = A.pool
    hp = json.loads((SAIDA / "hiperparametros_escolhidos.json").read_text(encoding="utf-8"))
    grade = pd.read_csv(SAIDA / "hiperparametros_grade.csv")
    partes = ["# Resultados da v1 em DESENVOLVIMENTO (conjunto lacrado NÃO aberto)\n",
              f"Janela de avaliação: 2025-08-01 até antes de 2026-10-05 ({A.n} jogos com nomes de time válidos). Pool comum (regra do v0: >= 2 jogos de cada time na competição+temporada): {int(pool.sum())} jogos.\n",
              "Hiperparâmetros escolhidos por validação temporal aninhada (cada bloco usa só dados anteriores a ele):\n```\n" + json.dumps(hp, indent=1) + "\n```\n",
              "Δ = A − B; menor é melhor; ✔ A melhor com evidência (IC95 pareado < 0), ✘ A pior, ~ sem evidência.\n"]
    ref = ["v0", "v0cf", "v1", "poisson_liga", "elo", "hibrido", "igual"]

    # 1) pool comum por tipo
    tabs = []
    for nome, mask in (("pool: todas", pool), ("pool: liga", pool & (df.tipo == "liga").to_numpy()), ("pool: misto", pool & (df.tipo == "misto").to_numpy()),
                       ("pool: copa", pool & (df.tipo == "copa").to_numpy())):
        if mask.sum() < 30:
            continue
        t = tabela_modelos(A, mask, nome, ref)
        t.insert(0, "grupo", nome)
        tabs.append(t)
        partes.append(f"\n## {nome} (n = {int(mask.sum())})\n" + md(t.drop(columns=["grupo"])))
    pd.concat(tabs).to_csv(SAIDA / "pool_por_tipo.csv", index=False, encoding="utf-8")

    # 2) por competição
    linhas = []
    for comp, g in df[pool].groupby("competition"):
        mask = pool & (df.competition == comp).to_numpy()
        n = int(mask.sum())
        if n < M.N_INDICATIVO:
            continue
        t = tabela_modelos(A, mask, f"comp|{comp}", ["v0", "v0cf", "v1", "poisson_liga", "elo", "hibrido"])
        t.insert(0, "competição", comp)
        t.insert(1, "tipo", g.tipo.iloc[0])
        t.insert(2, "amostra", M.classe_amostra(n))
        linhas.append(t)
    por_comp = pd.concat(linhas)
    por_comp.to_csv(SAIDA / "por_competicao.csv", index=False, encoding="utf-8")
    partes.append("\n## Por competição (n >= 100 no pool), v1 contra Elo (1X2) e Poisson-liga (totais, placar)\n" +
                  md(por_comp[por_comp.modelo.isin(["v1", "elo", "poisson_liga", "v0cf"])][["competição", "tipo", "amostra", "modelo", "n", "Brier 1X2", "RPS 1X2", "Brier Over2,5", "Brier BTTS", "LogLoss placar",
                                                                                          "ΔBrier 1X2 vs elo", "ΔRPS 1X2 vs elo", "ΔBrier Over2,5 vs poisson_liga", "ΔLogLoss placar vs poisson_liga"]]))

    # 3) macro das ligas publicáveis: metas (i) e (ii)
    pub = [c for c, g in df[pool & (df.tipo == "liga").to_numpy()].groupby("competition") if len(g) >= M.N_PUBLICAVEL]
    L = []
    for contra, ks in (("elo", ["brier_1x2", "rps_1x2"]), ("poisson_liga", ["brier_o25", "brier_btts", "ll_placar"]), ("hibrido", ["brier_1x2", "rps_1x2", "brier_o25", "brier_btts", "ll_placar"]), ("v0cf", ["brier_1x2", "rps_1x2", "brier_o25", "brier_btts", "ll_placar"])):
        for k in ks:
            dist, pts = [], []
            for c in pub:
                mk = pool & (df.competition == c).to_numpy()
                a, b = A.perdas("v1")[k][mk], A.perdas(contra)[k][mk]
                idx = M.indices_bootstrap(int(mk.sum()), M.rng_do_grupo(f"macroV1|{c}|{contra}|{k}"))
                dist.append(M.medias_bootstrap(a - b, idx))
                pts.append((a - b).mean())
            dd = np.mean(dist, axis=0)
            r = {"media": float(np.mean(pts)), "ic_baixo": float(np.quantile(dd, .025)), "ic_alto": float(np.quantile(dd, .975))}
            L.append({"v1 menos": contra, "métrica": ROT[k], "ligas": len(pub), "Δ macro [IC95]": fmt(r), "veredito": ("v1 melhor" if r["ic_alto"] < 0 else "v1 pior" if r["ic_baixo"] > 0 else "EMPATE (IC inclui 0)")})
    macro = pd.DataFrame(L)
    macro.to_csv(SAIDA / "macro.csv", index=False, encoding="utf-8")
    partes.append(f"\n## MACRO das {len(pub)} ligas publicáveis ({', '.join(pub)}): v1 contra referências\n" + md(macro))

    # ECE: v1 vs Poisson-liga (meta ii), por liga e macro
    rng = M.rng_do_grupo("ece_v1")
    el = []
    for c in pub:
        mk = pool & (df.competition == c).to_numpy()
        for merc, nome in ((("total", 2.5), "Over 2,5"), (("btts", 0.0), "Ambos Marcam")):
            r = ece_dif_ic(A, "v1", "poisson_liga", mk, merc, rng)
            el.append({"competição": c, "mercado": nome, "n": int(mk.sum()), "ECE v1": ece_modelo(A, "v1", mk, merc), "ECE Poisson-liga": ece_modelo(A, "poisson_liga", mk, merc), "Δ ECE v1−PL [IC95]": fmt(r)})
    mkl = pool & (df.tipo == "liga").to_numpy()
    for merc, nome in ((("total", 2.5), "Over 2,5"), (("btts", 0.0), "Ambos Marcam")):
        r = ece_dif_ic(A, "v1", "poisson_liga", mkl, merc, rng)
        el.append({"competição": "TODAS AS LIGAS (agregado)", "mercado": nome, "n": int(mkl.sum()), "ECE v1": ece_modelo(A, "v1", mkl, merc), "ECE Poisson-liga": ece_modelo(A, "poisson_liga", mkl, merc), "Δ ECE v1−PL [IC95]": fmt(r)})
    pd.DataFrame(el).to_csv(SAIDA / "ece.csv", index=False, encoding="utf-8")
    partes.append("\n## Calibração (ECE; menor é melhor): v1 contra Poisson-liga\n" + md(pd.DataFrame(el)))

    # 4) ablação dos componentes da v1 (pool, ligas e geral)
    abl = []
    for nome, mask in (("pool: liga", pool & (df.tipo == "liga").to_numpy()), ("pool: todas", pool)):
        idx_m = np.where(mask)[0]
        idx = M.indices_bootstrap(len(idx_m), M.rng_do_grupo(f"abl|{nome}"))
        base = {k: v[idx_m] for k, v in A.perdas("v1").items()}
        for v in VARIANTES_V1:
            P = {k: x[idx_m] for k, x in A.perdas(v).items()}
            lin = {"grupo": nome, "variante": v, "n": len(idx_m)}
            for k in ("brier_1x2", "rps_1x2", "brier_o25", "brier_btts", "ll_placar"):
                lin[ROT[k]] = P[k].mean()
                if v != "v1":
                    lin[f"Δ{ROT[k]} vs v1"] = fmt(M.resumo_diferenca(P[k], base[k], idx))
            lam = A.modelo(v)["lam"]
            lin["viés λ total %"] = 100 * (np.nanmean(lam[idx_m]) / (A.hs + A.as_)[idx_m].mean() - 1)
            abl.append(lin)
    abl = pd.DataFrame(abl)
    abl.to_csv(SAIDA / "ablacao_v1.csv", index=False, encoding="utf-8")
    partes.append("\n## Ablação dos componentes da v1 (um por vez; Δ vs v1 completa; positivo = o componente AJUDA, pois remover piora)\n" + md(abl))

    # 5) cobertura por mínimo de jogos e por tipo (v1 cobre jogos que o v0 não cobre)
    cob = []
    tot_tipo = df.groupby("tipo").size().to_dict()
    for m in (0, 2, 4, 6, 8):
        for tipo in ("liga", "misto", "copa", "todos"):
            mk = (df.n_jogos_v1 >= m).to_numpy() & ((df.tipo == tipo).to_numpy() if tipo != "todos" else True)
            base = ((df.tipo == tipo).to_numpy() if tipo != "todos" else np.ones(A.n, bool))
            n = int(mk.sum())
            if n < 30:
                cob.append({"mín. jogos (qualquer competição)": m, "tipo": tipo, "n": n, "cobertura %": round(100 * n / base.sum(), 1)})
                continue
            idx_m = np.where(mk)[0]
            P = {x: A.perdas(x) for x in ("v1", "elo", "poisson_liga")}
            lin = {"mín. jogos (qualquer competição)": m, "tipo": tipo, "n": n, "cobertura %": round(100 * n / base.sum(), 1)}
            for x in ("v1", "elo", "poisson_liga"):
                lin[f"Brier 1X2 {x}"] = float(np.nanmean(P[x]["brier_1x2"][idx_m]))
            lin["RPS 1X2 v1"] = float(np.nanmean(P["v1"]["rps_1x2"][idx_m]))
            lin["RPS 1X2 elo"] = float(np.nanmean(P["elo"]["rps_1x2"][idx_m]))
            lin["Brier Over2,5 v1"] = float(np.nanmean(P["v1"]["brier_o25"][idx_m]))
            lin["Brier Over2,5 PL"] = float(np.nanmean(P["poisson_liga"]["brier_o25"][idx_m]))
            cob.append(lin)
    cob = pd.DataFrame(cob)
    cob.to_csv(SAIDA / "cobertura_minimo_jogos.csv", index=False, encoding="utf-8")
    v0cob = {t: round(100 * (pool & ((df.tipo == t).to_numpy() if t != "todos" else True)).sum() / (((df.tipo == t).to_numpy() if t != "todos" else np.ones(A.n, bool)).sum()), 1) for t in ("liga", "misto", "copa", "todos")}
    partes.append("\n## Cobertura da v1 conforme o mínimo de jogos de cada time (qualquer competição, antes do jogo)\n" + md(cob) +
                  f"\nCobertura do v0/v0-corrigida (regra de 2 jogos na competição+temporada), mesma janela: {v0cob}.\n")

    (SAIDA / "resumo_v1.md").write_text("\n".join(partes), encoding="utf-8")
    print("resumo_v1.md gravado")


if __name__ == "__main__":
    main()
