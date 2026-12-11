"""
Regra de xG ausente (decisão do usuário, etapa b): xG 0 nos dois lados vira "sem dado" (None) SEMPRE,
porque toda finalização tem xG > 0. Exceção prevista na decisão: jogos com apenas 1 ou 2 finalizações no
total e nenhum chute no alvo, onde xG 0 seria plausível, ficam com o valor. A verificação nos dados
mostrou que NENHUM jogo se enquadra na exceção (mínimo de 12 finalizações), então a regra vale para todos.

Gera `dados/xg_status.csv` (usado pelo v0 corrigido) e `resultados/etapa_b/xg_regra.md`.
Rodar: python experimentos/xg_regra.py
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd

PASTA = Path(__file__).resolve().parent
#: Exceção da regra: 1 a 2 finalizações no jogo inteiro e nenhum chute no alvo => xG 0/0 plausível.
FINALIZACOES_MAX_EXCECAO = 2


def construir() -> pd.DataFrame:
    p = pd.read_csv(PASTA / "dados" / "partidas.csv", keep_default_na=False)
    for c in ["home_xg", "away_xg", "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target"]:
        p[c] = pd.to_numeric(p[c].replace("", 0))
    s = pd.DataFrame({"match_id": p["id"], "competition": p["competition_name"], "season": p["season_name"],
                      "xg_zero_ambos": (p.home_xg == 0) & (p.away_xg == 0),
                      "xg_zero_um_lado": ((p.home_xg == 0) ^ (p.away_xg == 0)),
                      "finalizacoes": p.home_shots + p.away_shots, "no_alvo": p.home_shots_on_target + p.away_shots_on_target,
                      "data": p["date"], "mandante": p.home_team_name, "visitante": p.away_team_name,
                      "xg_casa": p.home_xg, "xg_fora": p.away_xg, "finalizacoes_casa": p.home_shots, "finalizacoes_fora": p.away_shots})
    excecao = s.xg_zero_ambos & (s.finalizacoes >= 1) & (s.finalizacoes <= FINALIZACOES_MAX_EXCECAO) & (s.no_alvo == 0)
    s["excecao_plausivel"] = excecao
    s["xg_none"] = s.xg_zero_ambos & ~excecao
    s["classe_antiga"] = "xG tratado como valor (v0)"
    s["classe_nova"] = s.xg_none.map({True: "sem dado (None)", False: "xG usado"})
    return s


def main() -> None:
    s = construir()
    s[["match_id", "xg_none", "excecao_plausivel"]].to_csv(PASTA / "dados" / "xg_status.csv", index=False)
    certo = s.xg_none & (s.finalizacoes == 0)
    avisar = s.xg_none & (s.finalizacoes > 0)
    um_lado = s[s.xg_zero_um_lado]
    out = ["# Regra de xG ausente (etapa b)\n",
           "Regra: xG 0 nos dois lados ⇒ sem dado (`None`). Exceção: 1–2 finalizações no jogo e nenhum chute no alvo (xG 0 plausível).\n",
           f"- Jogos encerrados: {len(s)}",
           f"- xG 0/0: {int(s.xg_zero_ambos.sum())}  (finalizações = 0: {int(certo.sum())}; finalizações > 0: {int(avisar.sum())})",
           f"- **Casos na exceção plausível (mantêm o valor): {int(s.excecao_plausivel.sum())}**",
           f"- Finalizações totais nos {int(avisar.sum())} casos com finalizações: mín {int(s[avisar].finalizacoes.min())}, mediana {s[avisar].finalizacoes.median():.0f}, máx {int(s[avisar].finalizacoes.max())}; com chute no alvo > 0: {int((s[avisar].no_alvo > 0).sum())}",
           f"- **Jogos que MUDAM de classe (de 'xG = 0 como valor' para 'sem dado'): {int(avisar.sum())}** (os {int(certo.sum())} sem finalizações já eram sem dado de fato, mas o v0 também os tratava como zero)",
           f"- Total com xG = None após a regra: {int(s.xg_none.sum())} ({100*s.xg_none.mean():.1f}%)",
           f"- Jogos com xG 0 em **um só lado** (mantidos como valor): {len(um_lado)}\n",
           "## Os jogos com xG 0 em um só lado\n",
           "| competição | data | jogo | xG casa | xG fora | finalizações casa | finalizações fora |", "|---|---|---|---|---|---|---|"]
    for r in um_lado.itertuples():
        out.append(f"| {r.competition} {r.season} | {r.data[:10]} | {r.mandante} x {r.visitante} | {r.xg_casa} | {r.xg_fora} | {r.finalizacoes_casa:.0f} | {r.finalizacoes_fora:.0f} |")
    ex = s[s.excecao_plausivel]
    out.append("\n## Casos na exceção plausível (1–2 finalizações)\n" + ("Nenhum.\n" if ex.empty else ex[["competition", "data", "mandante", "visitante", "finalizacoes"]].to_string(index=False)))
    por = s[s.xg_none].groupby(["competition", "season"]).size().reset_index(name="jogos_sem_dado")
    tot = s.groupby(["competition", "season"]).size().reset_index(name="jogos")
    por = por.merge(tot, on=["competition", "season"])
    por["pct"] = (100 * por.jogos_sem_dado / por.jogos).round(1)
    out.append("\n## Jogos sem dado por competição e temporada\n| competição | temporada | sem dado | jogos | % |\n|---|---|---|---|---|")
    out += [f"| {r.competition} | {r.season} | {r.jogos_sem_dado} | {r.jogos} | {r.pct} |" for r in por.sort_values("jogos_sem_dado", ascending=False).itertuples()]
    (PASTA / "resultados" / "etapa_b" / "xg_regra.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:16]))


if __name__ == "__main__":
    main()
