"""
Gera `resultados/etapa_a/resumo.md`: tabelas legíveis (Markdown) a partir de `metricas.csv`/`calibracao.csv`.
Rodar depois de `avaliar_v0.py`:   python experimentos\\resumo_etapa_a.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

SAIDA = Path(__file__).resolve().parent / "resultados" / "etapa_a"
MODELOS = ("v0", "freq_liga", "igual")


def _fmt_diff(r) -> str:
    """Diferença pareada v0-baseline com IC e um selo: ✔ v0 melhor (IC<0), ✘ v0 pior (IC>0), ~ sem evidência."""
    selo = "✔" if r.ic_alto < 0 else "✘" if r.ic_baixo > 0 else "~"
    return f"{r.media:+.4f} [{r.ic_baixo:+.4f}; {r.ic_alto:+.4f}] {selo}"


def tabela_1x2(m: pd.DataFrame, nivel: str, sub: str) -> pd.DataFrame:
    d = m[(m.nivel == nivel) & (m.subconjunto == sub) & (m.mercado == "1x2")]
    linhas = []
    for g, x in d.groupby("grupo"):
        def v(modelo, met):
            return x[(x.modelo == modelo) & (x.metrica == met)].iloc[0]
        linhas.append({
            "grupo": g, "n": int(x.n.iloc[0]), "amostra": x.classe_amostra.iloc[0],
            "Brier v0": v("v0", "brier").media, "Brier freq": v("freq_liga", "brier").media, "Brier igual": v("igual", "brier").media,
            "RPS v0": v("v0", "rps").media, "RPS freq": v("freq_liga", "rps").media,
            "LogLoss v0": v("v0", "logloss").media, "LogLoss freq": v("freq_liga", "logloss").media,
            "acerto v0": v("v0", "acerto").media,
            "ΔBrier v0-freq [IC95]": _fmt_diff(v("v0_menos_freq", "brier")),
            "ΔRPS v0-freq [IC95]": _fmt_diff(v("v0_menos_freq", "rps")),
            "ΔLogLoss v0-freq [IC95]": _fmt_diff(v("v0_menos_freq", "logloss")),
        })
    return pd.DataFrame(linhas)


def tabela_bin(m: pd.DataFrame, nivel: str, sub: str, mercado: str, linha: float) -> pd.DataFrame:
    d = m[(m.nivel == nivel) & (m.subconjunto == sub) & (m.mercado == mercado) & (m.linha == linha)]
    linhas = []
    for g, x in d.groupby("grupo"):
        def v(modelo, met):
            return x[(x.modelo == modelo) & (x.metrica == met)].iloc[0]
        a = v("v0", "acerto")
        linhas.append({"grupo": g, "n": int(x.n.iloc[0]), "amostra": x.classe_amostra.iloc[0],
                       "Brier v0": v("v0", "brier").media, "Brier freq": v("freq_liga", "brier").media, "Brier igual": v("igual", "brier").media,
                       "acerto v0": f"{a.media:.3f} [{a.ic_baixo:.3f}; {a.ic_alto:.3f}]",
                       "ΔBrier v0-freq [IC95]": _fmt_diff(v("v0_menos_freq", "brier")),
                       "ΔLogLoss v0-freq [IC95]": _fmt_diff(v("v0_menos_freq", "logloss"))})
    return pd.DataFrame(linhas)


def md(df: pd.DataFrame) -> str:
    if df.empty:
        return "_(sem dados)_\n"
    df = df.round(4)
    cab = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "|".join("---" for _ in df.columns) + "|\n"
    corpo = "".join("| " + " | ".join("" if pd.isna(v) else str(v) for v in linha) + " |\n" for linha in df.itertuples(index=False))
    return cab + corpo


def main() -> None:
    m = pd.read_csv(SAIDA / "metricas.csv")
    cal = pd.read_csv(SAIDA / "calibracao.csv")
    partes = ["# Resumo numérico da Etapa (a) — backtest do v0\n",
              "Selos: ✔ v0 melhor que o baseline com evidência (IC95 da diferença < 0) · ✘ v0 pior com evidência (IC > 0) · ~ sem evidência.\n"
              "Menor é melhor em Brier, RPS e log loss. Δ = v0 − baseline.\n"]
    for sub, rotulo in (("todas", "TODAS as partidas que o v0 consegue prever (≥ 2 jogos anteriores de cada time)"),
                        ("estavel", "SUBCONJUNTO ESTÁVEL (≥ 6 jogos anteriores de cada time)")):
        partes.append(f"\n## 1X2 — {rotulo}\n")
        partes.append("### Geral e por tipo de competição\n" + md(pd.concat([tabela_1x2(m, "geral", sub), tabela_1x2(m, "tipo", sub)])))
        partes.append("### Por competição\n" + md(tabela_1x2(m, "competicao", sub).sort_values("n", ascending=False)))
    for mercado, linha, nome in (("total", 2.5, "Over/Under 2,5"), ("btts", 0.0, "Ambos Marcam")):
        for sub in ("todas",):
            partes.append(f"\n## {nome} — todas as partidas previstas\n")
            partes.append("### Geral e por tipo\n" + md(pd.concat([tabela_bin(m, "geral", sub, mercado, linha), tabela_bin(m, "tipo", sub, mercado, linha)])))
            partes.append("### Por competição\n" + md(tabela_bin(m, "competicao", sub, mercado, linha).sort_values("n", ascending=False)))
    for mercado, linha in (("total", 0.5), ("total", 1.5), ("total", 3.5), ("casa", 0.5), ("casa", 1.5), ("fora", 0.5), ("fora", 1.5), ("escanteios", 9.5), ("cartoes", 3.5)):
        partes.append(f"\n## Mercado {mercado} linha {linha} — geral e por tipo (todas as partidas previstas)\n")
        partes.append(md(pd.concat([tabela_bin(m, "geral", "todas", mercado, linha), tabela_bin(m, "tipo", "todas", mercado, linha)])))
    # Placar exato
    pe = m[(m.mercado == "placar_exato") & (m.nivel.isin(["geral", "tipo"])) & (m.subconjunto == "todas")]
    linhas = []
    for g, x in pe.groupby("grupo"):
        ll = lambda mod: x[(x.modelo == mod) & (x.metrica == "logloss")].iloc[0]
        linhas.append({"grupo": g, "n": int(x.n.iloc[0]), "LogLoss v0": ll("v0").media, "LogLoss freq": ll("freq_liga").media, "LogLoss igual": ll("igual").media,
                       "ΔLogLoss v0-freq [IC95]": _fmt_diff(ll("v0_menos_freq")),
                       "acerto top1": x[(x.metrica == "v0_top1")].media.iloc[0], "acerto top3": x[(x.metrica == "v0_top3")].media.iloc[0]})
    partes.append("\n## Placar exato\n" + md(pd.DataFrame(linhas)))
    # Calibração (tipo liga, v0): resumo por faixa
    for mercado, linha, nome in (("1x2", 0.0, "1X2 — casa vs resto"), ("1x2", 1.0, "1X2 — empate vs resto"), ("1x2", 2.0, "1X2 — fora vs resto"),
                                 ("total", 2.5, "Over 2,5"), ("btts", 0.0, "Ambos Marcam")):
        c = cal[(cal.nivel == "tipo") & (cal.grupo == "liga") & (cal.subconjunto == "todas") & (cal.mercado == mercado) & (cal.linha == linha)]
        c = c[c.modelo == "v0"][["de", "ate", "n", "prob_media", "freq_observada", "wilson_baixo", "wilson_alto"]]
        c = c[c.n > 0]
        partes.append(f"\n## Calibração do v0 — {nome} (ligas de pontos corridos)\n" + md(c))
    (SAIDA / "resumo.md").write_text("\n".join(partes), encoding="utf-8")
    print("resumo.md gravado")


if __name__ == "__main__":
    main()
