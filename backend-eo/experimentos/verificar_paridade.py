"""
Prova de paridade: o motor v0 OFFLINE (`v0_offline.py`) dá o MESMO resultado que o motor real
(`predictions.services.gerar_previsao_partida`) rodando no banco?

Sorteia partidas (semente fixa), roda as duas versões e compara λ, forças e todos os mercados.
Também grava `dados/config_v0.json` com os pesos REAIS lidos de `PredictionSettings` no Neon,
que o backtest usa. Somente leitura (a linha de configuração já existe; nada é criado).

Rodar (de `backend-eo/`):   venv\\Scripts\\python experimentos\\verificar_paridade.py [N]
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from apps.catalog.models import Match  # noqa: E402
from apps.predictions.models import PredictionSettings  # noqa: E402
from apps.predictions.services import gerar_previsao_partida  # noqa: E402
from django.db import connection  # noqa: E402

import v0_offline as v0  # noqa: E402


def main(n_amostra: int = 80) -> int:
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    linha = PredictionSettings.objects.order_by("-updated_at").first()
    if linha is None:
        print("Não há PredictionSettings no banco; abortando (não vou criar linha).")
        return 2
    config = {c: (float(getattr(linha, c)) if c in ("decay_factor", "home_advantage_factor") else getattr(linha, c))
              for c in ("weight_xg", "weight_goals", "weight_recent_form", "weight_home_advantage", "weight_head_to_head",
                        "weight_defense", "weight_possession", "weight_shots", "decay_factor", "home_advantage_factor")}
    (v0.PASTA_DADOS / "config_v0.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print("Configuração real lida do banco:", config)

    partidas = v0.carregar_partidas()
    motor = v0.MotorV0Offline(partidas, v0.carregar_lados(), v0.carregar_gols_por_tempo(), v0.carregar_config_v0())
    aleatorio = random.Random(20261124)
    amostra = aleatorio.sample(partidas, n_amostra)

    maior_dif = 0.0
    divergencias = []
    ambos_none = so_um_none = comparadas = 0
    for p in amostra:
        off = motor.prever(p)
        real = gerar_previsao_partida(Match.objects.get(pk=p.id))
        if off is None and real is None:
            ambos_none += 1
            continue
        if (off is None) != (real is None):
            so_um_none += 1
            divergencias.append((p.id, p.competition_name, "um dos lados devolveu None", off is None, real is None))
            continue
        comparadas += 1
        difs = [abs(off.lambda_home - real.lambda_home), abs(off.lambda_away - real.lambda_away),
                abs(off.home_strength.attack_strength - real.home_strength.attack_strength),
                abs(off.away_strength.defense_strength - real.away_strength.defense_strength)]
        real_mercados = {m.id: m for m in real.markets}
        for mid, m_off in off.markets.items():
            m_real = real_mercados[mid]
            for o1, o2 in zip(m_off.outcomes, m_real.outcomes):
                difs.append(abs(o1.probability - o2.probability))
        d = max(difs)
        maior_dif = max(maior_dif, d)
        if d > 1e-9:
            divergencias.append((p.id, p.competition_name, f"dif máx {d:.3e}"))
    print(f"Amostra: {n_amostra} | comparadas: {comparadas} | ambos None: {ambos_none} | só um None: {so_um_none}")
    print(f"Maior diferença absoluta (λ, forças e TODAS as probabilidades de TODOS os mercados): {maior_dif:.3e}")
    for d in divergencias[:10]:
        print("  divergência:", d)
    ok = not divergencias and comparadas > 0
    print("PARIDADE OK" if ok else "PARIDADE COM DIVERGÊNCIAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 80))
