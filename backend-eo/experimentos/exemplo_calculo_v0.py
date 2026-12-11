"""Imprime, passo a passo, o cálculo do v0 para UM jogo real (usado em docs/CALCULOS.md). Offline, só leitura de arquivos locais."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v0_offline as v0
from decompor_vies_ataque import componentes
from apps.predictions import engine

partidas = v0.carregar_partidas(); lados = v0.carregar_lados(); gt = v0.carregar_gols_por_tempo()
motor = v0.MotorV0Offline(partidas, lados, gt)
jogos = [p for p in partidas if p.competition_name == "Bundesliga" and p.season_name == "25/26"]
p = jogos[150]
todas = motor.anteriores(p)
casa = [m for m in todas if p.home_name in (m.home_name, m.away_name)]
fora = [m for m in todas if p.away_name in (m.home_name, m.away_name)]
cm = [m for m in casa if m.home_name == p.home_name] or casa
fv = [m for m in fora if m.away_name == p.away_name] or fora
liga = v0.medias_liga(todas); cfg = motor.config
print(f"JOGO: {p.home_name} x {p.away_name} — {p.competition_name} {p.season_name} — {p.date:%d/%m/%Y} — placar real {p.home_score} x {p.away_score}")
print(f"Jogos anteriores usados: liga={len(todas)} | {p.home_name}={len(casa)} (em casa {len(cm)}) | {p.away_name}={len(fora)} (fora {len(fv)})")
print(f"Média da liga (por jogo, dois times): gols={liga.goals_per_game} xG={liga.xg_per_game} finalizações={liga.shots_per_game}")
for rot, jogos_t, ctx, nome in (("MANDANTE", casa, cm, p.home_name), ("VISITANTE", fora, fv, p.away_name)):
    st = v0.agregar_time(jogos_t, nome, lados, gt, cfg.decay_factor); cx = v0.agregar_time(ctx, nome, lados, gt, cfg.decay_factor)
    fat, soma, efic, final = componentes(st, cx, liga, cfg)
    print(f"\n{rot} {nome}: forma(5 últimos)={''.join(st.recent_form)} | gols/jogo={st.goals_scored/st.matches_played:.2f} | xG ponderado/jogo={st.weighted_xg/sum(cfg.decay_factor**i for i in range(st.matches_played)):.2f}")
    for k, (peso, f) in fat.items():
        print(f"   {k:20s} peso {peso:.4f} × fator {f:.4f} = {peso*f:.4f}")
    print(f"   soma ponderada = {soma:.4f} | eficiência = {efic:.4f} | ATAQUE = {soma:.4f} × {efic:.4f} = {final:.4f}")
res = motor.prever(p)
print(f"\nDEFESA: mandante={res.home_strength.defense_strength:.4f} visitante={res.away_strength.defense_strength:.4f} (peso de defesa = 5%)")
lg = liga.goals_per_game / 2
fa = min(3.0, max(0.3, 1 / res.away_strength.defense_strength)); fh = min(3.0, max(0.3, 1 / res.home_strength.defense_strength))
print(f"λ_casa = {res.home_strength.attack_strength:.4f} × (1/{res.away_strength.defense_strength:.4f}={fa:.4f}) × {lg:.3f} × {cfg.home_advantage_factor} = {res.lambda_home:.4f}")
print(f"λ_fora = {res.away_strength.attack_strength:.4f} × (1/{res.home_strength.defense_strength:.4f}={fh:.4f}) × {lg:.3f} = {res.lambda_away:.4f}")
x = [o.probability for o in res.markets['1x2'].outcomes]
print(f"1X2: casa {x[0]:.3f} | empate {x[1]:.3f} | fora {x[2]:.3f}  (soma {sum(x):.6f})")
print(f"Over 2.5 = {v0.p_over_total(res.matrix, 2.5):.3f} | BTTS sim = {res.markets['btts'].outcomes[0].probability:.3f}")
print(f"P(placar real {p.home_score}x{p.away_score}) = {res.matrix.matrix[p.home_score][p.away_score]:.4f}")
print(f"Massa total da matriz 0..10 gols = {sum(sum(r) for r in res.matrix.matrix):.8f}")
