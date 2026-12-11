"""
Decomposição do viés do ataque do v0 (item B2 da auditoria) — SOMENTE ANÁLISE, não altera o motor.

A força de ataque do motor atual (engine.py, linhas 286-312) é uma soma ponderada de 6 "fatores" que
deveriam valer 1,0 para um time exatamente médio, vezes um multiplicador de eficiência. Aqui recompomos cada parcela
para cada time de cada partida avaliada e mostramos a média de cada uma. Assim se vê DE ONDE vem o ataque médio ~0,75.

Conferência de fidelidade: a soma recomposta tem de bater com `attack_strength` do motor (diferença < 1e-9).
Rodar: python experimentos\decompor_vies_ataque.py
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v0_offline as v0
from apps.predictions import engine

PASTA = Path(__file__).resolve().parent
tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()


def componentes(stats, ctx, liga, cfg):
    """Mesmas contas de engine.calculate_team_strength (ataque). Devolve fatores, pesos e o ataque final."""
    w = engine.normalize_weights(cfg)
    mp = stats.matches_played or 1
    cmp_ = ctx.matches_played or 1
    lg_g = (liga.goals_per_game / 2) or 1.35
    lg_x = (liga.xg_per_game / 2) or 1.35
    lg_s = (liga.shots_per_game / 2) or 12
    gols = engine._safe_div(stats.goals_scored / mp, lg_g)
    chutes = engine._safe_div(stats.shots_total / mp, lg_s)
    contexto = engine._safe_div((ctx.goals_scored / cmp_ + ctx.xg_total / cmp_) / 2, lg_g)
    wsum = sum(cfg.decay_factor ** i for i in range(stats.matches_played)) or 1
    wxg = engine._safe_div((stats.weighted_xg / wsum) if stats.matches_played > 0 else stats.xg_total / mp, lg_x)
    forma = engine._compute_form_points(stats.recent_form) / 2.0
    posse = engine._safe_div(stats.possession_avg, 50)
    bcpg = stats.big_chances_total / mp
    conv = min((stats.big_chances_scored_total / mp) / bcpg, 1.0) if bcpg > 0 else 0
    efic = (0.8 + conv * 0.5) if bcpg > 0 else 1.0
    fatores = {"xG ponderado": (w.xg, wxg), "gols": (w.goals, gols), "finalizações": (w.shots, chutes),
               "forma (pontos/2)": (w.recent_form, forma), "contexto casa/fora": (w.home_advantage, contexto), "posse": (w.possession, posse)}
    soma = sum(p * f for p, f in fatores.values())
    return fatores, soma, efic, soma * efic


def main():
    partidas = v0.carregar_partidas()
    lados, gt = v0.carregar_lados(), v0.carregar_gols_por_tempo()
    motor = v0.MotorV0Offline(partidas, lados, gt)
    avaliadas = pd.read_parquet(v0.PASTA_DADOS / "partidas_avaliadas.parquet")
    alvo = set(avaliadas.loc[avaliadas.competition.map(tipos) == "liga", "match_id"])
    regra = dict(zip(avaliadas.match_id, avaliadas.xg_regra))
    linhas = []
    max_dif = 0.0
    for p in partidas:
        if p.id not in alvo:
            continue
        todas = motor.anteriores(p)
        casa = [m for m in todas if p.home_name in (m.home_name, m.away_name)]
        fora = [m for m in todas if p.away_name in (m.home_name, m.away_name)]
        cm = [m for m in casa if m.home_name == p.home_name] or casa
        fv = [m for m in fora if m.away_name == p.away_name] or fora
        liga = v0.medias_liga(todas)
        d = motor.config.decay_factor
        res = motor.prever(p)
        for lado, (jogos, ctx_j, nome, ataque_motor) in {"casa": (casa, cm, p.home_name, res.home_strength.attack_strength),
                                                         "fora": (fora, fv, p.away_name, res.away_strength.attack_strength)}.items():
            st = v0.agregar_time(jogos, nome, lados, gt, d)
            cx = v0.agregar_time(ctx_j, nome, lados, gt, d)
            fat, soma, efic, final = componentes(st, cx, liga, motor.config)
            max_dif = max(max_dif, abs(final - ataque_motor))
            linha = {"grupo_xg": "com_xg" if regra[p.id] == "com_xg" else "sem_xg", "eficiencia": efic, "soma_ponderada": soma, "ataque_final": final}
            for k, (peso, f) in fat.items():
                linha[f"fator: {k}"] = f
                linha[f"contrib: {k}"] = peso * f
            linhas.append(linha)
    df = pd.DataFrame(linhas)
    print(f"Conferência de fidelidade (recomposição x motor): diferença máxima = {max_dif:.2e}\n")
    pesos = {k: v[0] for k, v in componentes(v0.agregar_time([], "x", lados, gt), v0.agregar_time([], "x", lados, gt), engine.LeagueAverages(), motor.config)[0].items()}
    saida = ["# Decomposição do ataque do v0 (ligas de pontos corridos)\n",
             f"Conferência: recomposição x `attack_strength` do motor, diferença máxima = {max_dif:.2e}.\n",
             "Pesos normalizados do ataque: " + ", ".join(f"{k} {100*v:.1f}%" for k, v in pesos.items()) + "\n",
             "Para um time exatamente médio, cada FATOR deveria valer 1,0 e o multiplicador de eficiência também.\n"]
    for g, x in df.groupby("grupo_xg"):
        linhas = []
        for k, peso in pesos.items():
            m = x[f"fator: {k}"].mean()
            linhas.append({"parcela": k, "peso": peso, "fator médio (ideal 1,0)": m, "contribuição média": peso * m, "contribuição ideal": peso,
                           "desvio da contribuição": peso * (m - 1)})
        linhas.append({"parcela": "soma ponderada", "peso": 1.0, "fator médio (ideal 1,0)": x.soma_ponderada.mean(), "contribuição média": x.soma_ponderada.mean(),
                       "contribuição ideal": 1.0, "desvio da contribuição": x.soma_ponderada.mean() - 1})
        linhas.append({"parcela": "× eficiência (0,8+0,5·conversão)", "peso": np.nan, "fator médio (ideal 1,0)": x.eficiencia.mean(), "contribuição média": np.nan,
                       "contribuição ideal": np.nan, "desvio da contribuição": np.nan})
        linhas.append({"parcela": "ATAQUE FINAL", "peso": np.nan, "fator médio (ideal 1,0)": x.ataque_final.mean(), "contribuição média": np.nan,
                       "contribuição ideal": np.nan, "desvio da contribuição": x.ataque_final.mean() - 1})
        t = pd.DataFrame(linhas).round(4)
        cab = "| " + " | ".join(t.columns) + " |\n|" + "|".join("---" for _ in t.columns) + "|\n"
        saida.append(f"\n## Times em jogos {g} (n = {len(x)} times-jogo)\n" + cab + "".join("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |\n" for r in t.itertuples(index=False)))
    (PASTA / "resultados" / "etapa_a" / "decomposicao_ataque.md").write_text("\n".join(saida), encoding="utf-8")
    print("\n".join(saida))


if __name__ == "__main__":
    main()
