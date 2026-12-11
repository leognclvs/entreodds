"""
Avaliação da etapa (b): v0 × v0-corrigida (ablação) × escala × baselines fortes, com cobertura e IC95 pareado.

Lê `dados/etapab_lambdas.parquet` (λ de cada variante, gerado por `backtest_b.py`) e `dados/previsoes_*.parquet`
da etapa (a) (baselines "igual" e "frequência"). Grava tabelas em `resultados/etapa_b/`.

Convenções: menor é melhor; Δ = A − B; ✔ A melhor com evidência (IC95 < 0), ✘ A pior com evidência (IC95 > 0), ~ sem evidência.
Cobertura = jogos com previsão ÷ jogos encerrados do grupo (a mesma para todas as variantes, que usam a regra de >= 2 jogos).
Rodar: python experimentos\\avaliar_b.py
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
DADOS, SAIDA = PASTA / "dados", PASTA / "resultados" / "etapa_b"

ORDEM = ["v0", "iso_B1", "iso_B2a", "iso_B2b", "iso_B3", "iso_B4", "iso_B5",
         "c1_B1", "c2_B1_B2a", "c3_B1_B2a_B2b", "c4_B1_B2a_B2b_B3", "c5_B1_B2a_B2b_B3_B4", "c6_B1_B2a_B2b_B3_B4_B5",
         "v0+E_glob", "v0+E_comp", "v0+E_jogo", "c6+E_glob", "c6+E_comp", "c6+E_jogo"]
ANTERIOR = {"c1_B1": "v0", "c2_B1_B2a": "c1_B1", "c3_B1_B2a_B2b": "c2_B1_B2a", "c4_B1_B2a_B2b_B3": "c3_B1_B2a_B2b",
            "c5_B1_B2a_B2b_B3_B4": "c4_B1_B2a_B2b_B3", "c6_B1_B2a_B2b_B3_B4_B5": "c5_B1_B2a_B2b_B3_B4_B5".replace("_B5", "")}
ANTERIOR["c6_B1_B2a_B2b_B3_B4_B5"] = "c5_B1_B2a_B2b_B3_B4"
BASELINES = ["igual", "freq_liga", "poisson_liga", "elo"]
LINHAS_TOTAL = (0.5, 1.5, 2.5, 3.5)
MERCADOS_BIN = [("total", L) for L in LINHAS_TOTAL] + [("btts", 0.0)] + [("casa", 0.5), ("fora", 0.5), ("casa", 1.5), ("fora", 1.5)]


def selo(r) -> str:
    return "✔" if r["ic_alto"] < 0 else "✘" if r["ic_baixo"] > 0 else "~"


def fmt(r) -> str:
    return f"{r['media']:+.4f} [{r['ic_baixo']:+.4f}; {r['ic_alto']:+.4f}] {selo(r)}"


class Dados:
    def __init__(self):
        bruto = pd.read_parquet(DADOS / "etapab_lambdas.parquet")
        # Jogos com nome de time vazio (placeholders de fases de qualificação) entram no pool do v0 porque '' == ''
        # casa com todos os outros placeholders. Não há como identificar os times, então ficam FORA da avaliação.
        self.n_nomes_vazios = int((~bruto.nomes_ok).sum())
        self.df = bruto[bruto.nomes_ok].reset_index(drop=True)
        self.meta = json.loads((DADOS / "etapab_meta.json").read_text(encoding="utf-8"))
        a1 = pd.read_parquet(DADOS / "previsoes_1x2.parquet").set_index("match_id")
        ab = pd.read_parquet(DADOS / "previsoes_binarios.parquet")
        ap = pd.read_parquet(DADOS / "previsoes_placar.parquet").set_index("match_id")
        d = self.df
        self.hs, self.as_ = d.hs.to_numpy(), d["as_"].to_numpy()
        self.y1 = np.where(self.hs > self.as_, 0, np.where(self.hs == self.as_, 1, 2))
        self.n = len(d)
        ids = d.match_id.to_numpy()
        self.freq_1x2 = a1.loc[ids, ["fr_c", "fr_e", "fr_f"]].to_numpy()
        self.freq_exact = ap.loc[ids, "fr"].to_numpy()
        self.freq_bin = {}
        for (mk, L), g in ab.groupby(["mercado", "linha"]):
            if (mk, L) in MERCADOS_BIN:
                self.freq_bin[(mk, L)] = g.set_index("match_id").loc[ids, "fr"].to_numpy()
        tot = pd.read_csv(DADOS / "partidas.csv", keep_default_na=False, usecols=["id", "competition_name", "home_team_name", "away_team_name"])
        tot = tot[(tot.home_team_name != "") & (tot.away_team_name != "")]
        tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
        tot["tipo"] = tot.competition_name.map(tipos)
        self.finalizadas_comp = tot.groupby("competition_name").size().to_dict()
        self.finalizadas_tipo = tot.groupby("tipo").size().to_dict()
        self.cache = {}
        self.verd = {("total", L): (self.hs + self.as_ > L).astype(float) for L in LINHAS_TOTAL}
        self.verd[("btts", 0.0)] = ((self.hs > 0) & (self.as_ > 0)).astype(float)
        for L in (0.5, 1.5):
            self.verd[("casa", L)] = (self.hs > L).astype(float)
            self.verd[("fora", L)] = (self.as_ > L).astype(float)

    def modelo(self, nome: str) -> dict:
        """Probabilidades do modelo para todas as partidas do pool."""
        if nome in self.cache:
            return self.cache[nome]
        d = self.df
        if nome in self.meta["variantes"]:
            lh, la = d[f"lh__{nome}"].to_numpy(), d[f"la__{nome}"].to_numpy()
            m = v0c.matriz(lh, la, self.meta["variantes"][nome]["normaliza_matriz"])
            mk = v0c.mercados(m)
            r = {"p1": mk["1x2"], "bin": {k: mk[k] for k in MERCADOS_BIN}, "exact": v0c.prob_placar(m, self.hs, self.as_), "lam": lh + la}
        elif nome == "poisson_liga":
            lh, la = d.pl_lh.to_numpy(), d.pl_la.to_numpy()
            m = v0c.matriz(lh, la, False)
            mk = v0c.mercados(m)
            r = {"p1": mk["1x2"], "bin": {k: mk[k] for k in MERCADOS_BIN}, "exact": v0c.prob_placar(m, self.hs, self.as_), "lam": lh + la}
        elif nome == "elo":
            r = {"p1": d[["elo_c", "elo_e", "elo_f"]].to_numpy(), "bin": None, "exact": None, "lam": None}
        elif nome == "freq_liga":
            r = {"p1": self.freq_1x2, "bin": self.freq_bin, "exact": self.freq_exact, "lam": None}
        elif nome == "igual":
            r = {"p1": np.full((self.n, 3), 1 / 3), "bin": {k: np.full(self.n, 0.5) for k in MERCADOS_BIN}, "exact": np.full(self.n, 1 / 121), "lam": None}
        else:
            raise KeyError(nome)
        self.cache[nome] = r
        return r

    def perdas(self, nome: str) -> dict:
        r = self.modelo(nome)
        out = {"brier_1x2": M.brier_1x2(r["p1"], self.y1), "rps_1x2": M.rps_1x2(r["p1"], self.y1), "ll_1x2": M.logloss_1x2(r["p1"], self.y1)}
        if r["bin"] is not None:
            out["brier_o25"] = M.brier_bin(r["bin"][("total", 2.5)], self.verd[("total", 2.5)])
            out["brier_btts"] = M.brier_bin(r["bin"][("btts", 0.0)], self.verd[("btts", 0.0)])
            out["brier_totais"] = np.mean([M.brier_bin(r["bin"][("total", L)], self.verd[("total", L)]) for L in LINHAS_TOTAL], axis=0)
            out["ll_placar"] = M.logloss_prob_alvo(r["exact"])
        return out


METRICAS = ["brier_1x2", "rps_1x2", "ll_1x2", "brier_o25", "brier_btts", "brier_totais", "ll_placar"]
ROTULO = {"brier_1x2": "Brier 1X2", "rps_1x2": "RPS 1X2", "ll_1x2": "LogLoss 1X2", "brier_o25": "Brier Over2,5", "brier_btts": "Brier BTTS",
          "brier_totais": "Brier médio Over 0,5–3,5", "ll_placar": "LogLoss placar"}


def tabela(D: Dados, mascara: np.ndarray, grupo: str, modelos: list, finalizadas: int) -> pd.DataFrame:
    idx_m = np.where(mascara)[0]
    n = len(idx_m)
    rng = M.rng_do_grupo(f"b|{grupo}")
    idx = M.indices_bootstrap(n, rng)
    perdas = {m: {k: v[idx_m] for k, v in D.perdas(m).items()} for m in modelos}
    gols = (D.hs + D.as_)[idx_m].mean()
    linhas = []
    for m in modelos:
        lin = {"modelo": m, "n": n, "cobertura_%": round(100 * n / finalizadas, 1) if finalizadas else np.nan}
        for k in METRICAS:
            lin[ROTULO[k]] = perdas[m][k].mean() if k in perdas[m] else np.nan
        lam = D.modelo(m)["lam"]
        lin["viés λ total %"] = 100 * (lam[idx_m].mean() / gols - 1) if lam is not None else np.nan
        for k in ("brier_1x2", "rps_1x2", "brier_o25", "ll_placar"):
            if "v0" in perdas and k in perdas[m] and m != "v0":
                lin[f"Δ{ROTULO[k]} vs v0"] = fmt(M.resumo_diferenca(perdas[m][k], perdas["v0"][k], idx))
            ant = ANTERIOR.get(m)
            if ant and ant in perdas and k in perdas[m]:
                lin[f"Δ{ROTULO[k]} vs anterior"] = fmt(M.resumo_diferenca(perdas[m][k], perdas[ant][k], idx))
        linhas.append(lin)
    return pd.DataFrame(linhas)


def md(df: pd.DataFrame) -> str:
    df = df.round(4)
    cab = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "|".join("---" for _ in df.columns) + "|\n"
    return cab + "".join("| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) else str(v) for v in r) + " |\n" for r in df.itertuples(index=False))


def main() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    D = Dados()
    d = D.df
    modelos = [m for m in ORDEM if m in D.meta["variantes"]] + BASELINES
    partes = ["# Resultados da Etapa (b)\n", f"Pool: {D.n} jogos com previsão, após excluir {D.n_nomes_vazios} jogos com nome de time vazio (regra de ≥ 2 jogos anteriores de cada time, igual para todas as variantes). "
              "Δ = modelo − referência; negativo = melhor. ✔ melhor com evidência, ✘ pior com evidência, ~ sem evidência (IC95 por bootstrap pareado).\n"]
    csvs = []
    grupos = [("liga", d.tipo == "liga", D.finalizadas_tipo.get("liga", 0)), ("misto", d.tipo == "misto", D.finalizadas_tipo.get("misto", 0)),
              ("copa", d.tipo == "copa", D.finalizadas_tipo.get("copa", 0)), ("geral", d.tipo.notna(), sum(D.finalizadas_tipo.values())),
              ("liga_estavel (>=6 jogos de cada time)", (d.tipo == "liga") & d.estavel, D.finalizadas_tipo.get("liga", 0))]
    for nome, mask, fin in grupos:
        mask = mask.to_numpy()
        if mask.sum() < 30:
            continue
        mods = modelos if nome != "copa" else [m for m in modelos if m in ("v0", "c6_B1_B2a_B2b_B3_B4_B5", "igual", "freq_liga", "poisson_liga", "elo")]
        t = tabela(D, mask, nome, mods, fin)
        t.insert(0, "grupo", nome)
        csvs.append(t)
        partes.append(f"\n## Grupo: {nome} (n = {int(mask.sum())})\n" + md(t.drop(columns=["grupo"])))
    pd.concat(csvs).to_csv(SAIDA / "ablacao_por_tipo.csv", index=False, encoding="utf-8")

    # Por competição publicável: v0, c6, c6+escala e baselines
    mods_c = ["v0", "c6_B1_B2a_B2b_B3_B4_B5", "c6+E_comp", "poisson_liga", "elo", "freq_liga", "igual"]
    linhas = []
    for comp, g in d.groupby("competition"):
        mask = (d.competition == comp).to_numpy()
        n = int(mask.sum())
        if n < M.N_INDICATIVO:
            continue
        t = tabela(D, mask, f"comp|{comp}", mods_c, D.finalizadas_comp.get(comp, 0))
        t.insert(0, "competição", comp)
        t.insert(1, "amostra", M.classe_amostra(n))
        linhas.append(t)
    comp_df = pd.concat(linhas)
    comp_df.to_csv(SAIDA / "por_competicao.csv", index=False, encoding="utf-8")
    partes.append("\n## Por competição (n ≥ 100): v0, v0-corrigida (c6), c6 + escala por competição e baselines\n" +
                  md(comp_df[comp_df.modelo.isin(["v0", "c6_B1_B2a_B2b_B3_B4_B5", "poisson_liga", "elo", "freq_liga"])][["competição", "amostra", "modelo", "n", "cobertura_%", "Brier 1X2", "RPS 1X2", "Brier Over2,5", "LogLoss placar", "viés λ total %", "ΔBrier 1X2 vs v0", "ΔBrier Over2,5 vs v0"]]))

    # Agrupados (histórico curto), sempre marcados como agrupados
    europa = d[(d.tipo == "liga") & d.season.isin(["26/27"]) & (d.competition.isin(["Premier League", "LaLiga", "Serie A", "Ligue 1", "Primeira Liga"]))]
    outras_26 = d[(d.tipo == "liga") & d.season.isin(["26/27"]) & ~d.competition.isin(["Premier League", "LaLiga", "Serie A", "Ligue 1", "Primeira Liga", "Bundesliga", "2. Bundesliga", "3. Liga"])]
    brasil = d[(d.tipo == "liga") & d.season.isin(["2026"])]
    bloco = []
    for nome, sub in (("AGRUPADO: 5 grandes ligas europeias 26/27 (PL, LaLiga, Serie A, Ligue 1, Primeira Liga)", europa),
                      ("AGRUPADO: demais ligas europeias 26/27 (Championship, L1, L2, LaLiga 2, Serie B, Ligue 2, Segunda Liga, Regionalliga)", outras_26),
                      ("AGRUPADO: ligas brasileiras 2026 (A, B, C, Paranaense 2ª)", brasil)):
        if len(sub) < 30:
            continue
        mask = d.index.isin(sub.index)
        fin = sum(D.finalizadas_comp.get(c, 0) for c in sub.competition.unique())
        t = tabela(D, mask, nome, mods_c, fin)
        t.insert(0, "grupo", nome)
        bloco.append(t)
        partes.append(f"\n## {nome} (n = {len(sub)}; **mistura ligas diferentes**, mostrado ao lado das métricas por liga)\n" + md(t.drop(columns=["grupo"])[["modelo", "n", "cobertura_%", "Brier 1X2", "RPS 1X2", "Brier Over2,5", "LogLoss placar", "viés λ total %", "ΔBrier 1X2 vs v0", "ΔBrier Over2,5 vs v0"]]))
    if bloco:
        pd.concat(bloco).to_csv(SAIDA / "agrupados.csv", index=False, encoding="utf-8")

    # Macro entre as ligas publicáveis (cada liga pesa igual): Δ c6 − v0 e c6 − baselines
    pub = [c for c, g in d[d.tipo == "liga"].groupby("competition") if len(g) >= M.N_PUBLICAVEL]
    linhas = []
    for contra in ("v0", "poisson_liga", "freq_liga", "elo"):
        for k in ("brier_1x2", "rps_1x2", "brier_o25", "ll_placar"):
            if contra == "elo" and k not in ("brier_1x2", "rps_1x2"):
                continue
            if contra in ("freq_liga",) and k == "ll_placar":
                pass
            dist = []
            for c in pub:
                mk = (d.competition == c).to_numpy()
                idx = M.indices_bootstrap(int(mk.sum()), M.rng_do_grupo(f"macroB|{c}|{contra}|{k}"))
                a = D.perdas("c6_B1_B2a_B2b_B3_B4_B5")[k][mk]
                b = D.perdas(contra)[k][mk]
                dist.append(M.medias_bootstrap(a - b, idx))
            dd = np.mean(dist, axis=0)
            r = {"media": float(np.mean([ (D.perdas("c6_B1_B2a_B2b_B3_B4_B5")[k][(d.competition == c).to_numpy()] - D.perdas(contra)[k][(d.competition == c).to_numpy()]).mean() for c in pub])),
                 "ic_baixo": float(np.quantile(dd, .025)), "ic_alto": float(np.quantile(dd, .975))}
            linhas.append({"métrica": ROTULO[k], "c6 menos": contra, "ligas (n≥300)": len(pub), "Δ macro [IC95]": fmt(r)})
    macro = pd.DataFrame(linhas)
    macro.to_csv(SAIDA / "macro.csv", index=False, encoding="utf-8")
    partes.append(f"\n## Média macro entre as {len(pub)} ligas de pontos corridos publicáveis ({', '.join(pub)}): v0-corrigida completa (c6) contra cada referência\n" + md(macro))

    # com xG x sem xG (do jogo avaliado)
    xs = pd.read_csv(DADOS / "xg_status.csv").set_index("match_id")["xg_none"]
    sem = d.match_id.map(xs).to_numpy().astype(bool)
    for nome, mask in (("liga COM xG", ((d.tipo == "liga").to_numpy() & ~sem)), ("liga SEM xG", ((d.tipo == "liga").to_numpy() & sem))):
        if mask.sum() >= 30:
            t = tabela(D, mask, nome, ["v0", "c1_B1", "c6_B1_B2a_B2b_B3_B4_B5", "poisson_liga", "elo", "freq_liga", "igual"], D.finalizadas_tipo.get("liga", 0))
            partes.append(f"\n## {nome} (n = {int(mask.sum())}; jogo avaliado com/sem xG)\n" + md(t[["modelo", "n", "Brier 1X2", "RPS 1X2", "Brier Over2,5", "LogLoss placar", "viés λ total %", "ΔBrier 1X2 vs v0", "ΔBrier Over2,5 vs v0"]]))

    # calibração de v0 x c6 x c6+E_comp em ligas (Over 2,5 e 1X2-casa)
    mask = (d.tipo == "liga").to_numpy()
    cal = []
    for nome in ("v0", "c6_B1_B2a_B2b_B3_B4_B5", "c6+E_comp", "poisson_liga"):
        r = D.modelo(nome)
        for rot, p, y in (("Over 2,5", r["bin"][("total", 2.5)][mask], D.verd[("total", 2.5)][mask]), ("Ambos Marcam", r["bin"][("btts", 0.0)][mask], D.verd[("btts", 0.0)][mask]),
                          ("1X2 casa", r["p1"][mask, 0], (D.y1[mask] == 0).astype(float)), ("1X2 empate", r["p1"][mask, 1], (D.y1[mask] == 1).astype(float))):
            for f in M.curva_calibracao(p, y):
                cal.append({"modelo": nome, "mercado": rot, **f})
            cal.append({"modelo": nome, "mercado": rot, "faixa": "ECE", "n": len(p), "prob_media": M.erro_calibracao_esperado(p, y)})
    pd.DataFrame(cal).to_csv(SAIDA / "calibracao_b.csv", index=False, encoding="utf-8")
    ece = pd.DataFrame([c for c in cal if c["faixa"] == "ECE"])[["modelo", "mercado", "prob_media"]].rename(columns={"prob_media": "ECE (ligas)"})
    partes.append("\n## Erro de calibração esperado (ECE; menor é melhor) nas ligas\n" + md(ece.pivot(index="modelo", columns="mercado", values="ECE (ligas)").reset_index()))
    partes.append("\n## Escolhas online de hiperparâmetros\n```\n" + json.dumps(D.meta["escolhas"], ensure_ascii=False, indent=1) + "\n```\n")
    (SAIDA / "resumo_b.md").write_text("\n".join(partes), encoding="utf-8")
    print("resumo_b.md gravado")


if __name__ == "__main__":
    main()
