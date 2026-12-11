"""
Análises complementares da etapa (a) sobre as previsões do v0 (offline, sem banco):
  1. viés de gols: λ previsto x gols reais, por tipo de competição e por regra de xG do jogo;
  2. desempenho do 1X2 e do Over 2,5 separado por 'tem xG' x 'sem xG' (a pedido do usuário, regra de xG);
  3. média MACRO entre ligas (cada liga publicável pesa igual) com IC por bootstrap independente por liga.
Grava `resultados/etapa_a/complementares.md`. Rodar: python experimentos\analises_complementares.py
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import metricas as M

PASTA = Path(__file__).resolve().parent
D = PASTA / "dados"
S = PASTA / "resultados" / "etapa_a"
tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()


def md(df):
    df = df.round(4)
    cab = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "|".join("---" for _ in df.columns) + "|\n"
    return cab + "".join("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |\n" for r in df.itertuples(index=False))


def main():
    pa = pd.read_parquet(D / "partidas_avaliadas.parquet")
    d1 = pd.read_parquet(D / "previsoes_1x2.parquet")
    db = pd.read_parquet(D / "previsoes_binarios.parquet")
    pa["tipo"] = pa["competition"].map(tipos)
    d1["tipo"] = d1["competition"].map(tipos)
    out = ["# Análises complementares — etapa (a)\n"]

    # 1. viés de gols
    pa["gols_tot"] = pa.gols_casa + pa.gols_fora
    pa["lam_tot"] = pa.lambda_casa + pa.lambda_fora
    pa["ataque_medio"] = (pa.ataque_casa + pa.ataque_fora) / 2
    pa["defesa_media"] = (pa.defesa_casa + pa.defesa_fora) / 2
    def vies(g):
        return pd.Series({"n": len(g), "gols_reais_total": g.gols_tot.mean(), "lambda_total_previsto": g.lam_tot.mean(),
                          "vies_%": 100 * (g.lam_tot.mean() / g.gols_tot.mean() - 1),
                          "gols_casa_real": g.gols_casa.mean(), "lambda_casa": g.lambda_casa.mean(),
                          "gols_fora_real": g.gols_fora.mean(), "lambda_fora": g.lambda_fora.mean(),
                          "ataque_medio": g.ataque_medio.mean(), "defesa_media": g.defesa_media.mean()})
    out.append("## 1. Viés de gols (λ previsto vs gols reais)\n### Por tipo\n" + md(pa.groupby("tipo").apply(vies, include_groups=False).reset_index()))
    out.append("### Por regra de xG do próprio jogo (indica se a temporada tem xG)\n" + md(pa.groupby("xg_regra").apply(vies, include_groups=False).reset_index()))
    liga_pub = pa.groupby("competition").filter(lambda g: len(g) >= M.N_PUBLICAVEL)
    out.append("### Por competição (publicáveis, n >= 300)\n" + md(liga_pub.groupby("competition").apply(vies, include_groups=False).reset_index().sort_values("vies_%")))

    # 2. 1X2 e Over 2,5 por xG
    d1 = d1.merge(pa[["match_id", "xg_regra"]], on="match_id")
    d1["grupo_xg"] = np.where(d1.xg_regra == "com_xg", "com_xg", "sem_xg(" + d1.xg_regra + ")")
    linhas = []
    for g, x in d1[d1.tipo == "liga"].groupby("grupo_xg"):
        y = x.y.to_numpy()
        v0 = M.brier_1x2(x[["v0_c", "v0_e", "v0_f"]].to_numpy(), y); fr = M.brier_1x2(x[["fr_c", "fr_e", "fr_f"]].to_numpy(), y)
        idx = M.indices_bootstrap(len(x), M.rng_do_grupo(f"xg|{g}"))
        r = M.resumo_diferenca(v0, fr, idx)
        linhas.append({"grupo (ligas)": g, "n": len(x), "Brier v0": v0.mean(), "Brier freq": fr.mean(),
                       "ΔBrier v0-freq": r["media"], "IC95 baixo": r["ic_baixo"], "IC95 alto": r["ic_alto"]})
    out.append("## 2. 1X2 nas ligas, com xG x sem xG (no jogo avaliado)\n" + md(pd.DataFrame(linhas)))
    linhas = []
    b25 = db[(db.mercado == "total") & (db.linha == 2.5)].merge(pa[["match_id", "xg_regra", "tipo"]], on="match_id")
    b25["grupo_xg"] = np.where(b25.xg_regra == "com_xg", "com_xg", "sem_xg(" + b25.xg_regra + ")")
    for g, x in b25[b25.tipo == "liga"].groupby("grupo_xg"):
        y = x.y.to_numpy().astype(float)
        v0 = M.brier_bin(x.v0.to_numpy(), y); fr = M.brier_bin(x.fr.to_numpy(), y)
        idx = M.indices_bootstrap(len(x), M.rng_do_grupo(f"xg25|{g}"))
        r = M.resumo_diferenca(v0, fr, idx)
        linhas.append({"grupo (ligas)": g, "n": len(x), "Brier v0": v0.mean(), "Brier freq": fr.mean(), "freq real Over2.5": y.mean(),
                       "prob média v0": x.v0.mean(), "ΔBrier v0-freq": r["media"], "IC95 baixo": r["ic_baixo"], "IC95 alto": r["ic_alto"]})
    out.append("## 3. Over 2,5 nas ligas, com xG x sem xG\n" + md(pd.DataFrame(linhas)))

    # 4. macro entre ligas publicáveis (1X2 Brier, RPS, logloss; Over 2,5)
    def macro(df, perda_v0, perda_fr, titulo):
        dist_v0, dist_fr, nomes, ns = [], [], [], []
        for c, x in df[df.tipo == "liga"].groupby("competition"):
            if len(x) < M.N_PUBLICAVEL:
                continue
            idx = M.indices_bootstrap(len(x), M.rng_do_grupo(f"macro|{titulo}|{c}"))
            a, b = perda_v0(x), perda_fr(x)
            dist_v0.append(M.medias_bootstrap(a, idx)); dist_fr.append(M.medias_bootstrap(b, idx)); nomes.append(c); ns.append(len(x))
        if not nomes:
            return None
        dv, df_ = np.mean(dist_v0, axis=0), np.mean(dist_fr, axis=0)
        dd = dv - df_
        return {"métrica": titulo, "ligas": len(nomes), "macro v0": dv.mean(), "macro freq": df_.mean(),
                "Δ macro v0-freq": dd.mean(), "IC95 baixo": np.quantile(dd, .025), "IC95 alto": np.quantile(dd, .975)}
    L = []
    for nome, f in (("Brier 1X2", M.brier_1x2), ("LogLoss 1X2", M.logloss_1x2), ("RPS 1X2", M.rps_1x2)):
        L.append(macro(d1, lambda x, f=f: f(x[["v0_c", "v0_e", "v0_f"]].to_numpy(), x.y.to_numpy()),
                       lambda x, f=f: f(x[["fr_c", "fr_e", "fr_f"]].to_numpy(), x.y.to_numpy()), nome))
    b25 = db[(db.mercado == "total") & (db.linha == 2.5)].copy(); b25["tipo"] = b25.competition.map(tipos)
    L.append(macro(b25, lambda x: M.brier_bin(x.v0.to_numpy(), x.y.to_numpy().astype(float)), lambda x: M.brier_bin(x.fr.to_numpy(), x.y.to_numpy().astype(float)), "Brier Over 2,5"))
    bb = db[(db.mercado == "btts")].copy(); bb["tipo"] = bb.competition.map(tipos)
    L.append(macro(bb, lambda x: M.brier_bin(x.v0.to_numpy(), x.y.to_numpy().astype(float)), lambda x: M.brier_bin(x.fr.to_numpy(), x.y.to_numpy().astype(float)), "Brier Ambos Marcam"))
    out.append("## 4. Média MACRO entre ligas de pontos corridos publicáveis (cada liga pesa igual)\n" + md(pd.DataFrame([l for l in L if l])))
    (S / "complementares.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
