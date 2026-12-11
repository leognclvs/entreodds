"""Passo 2 (SOMENTE LEITURA): volume real de pedidos que `sync_sofascore --league` faria por liga, replicando a lógica de
`Collector.collect_json` (partidas a revisar = não 'complete' e sem leitura nas últimas 24 h; 7 pedidos por encerrada)."""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402

from apps.catalog import models as catalog  # noqa: E402
from apps.sofascore import scope  # noqa: E402
from apps.sofascore.models import ApiCache, TrackedLeague  # noqa: E402

with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

ESCOLHIDAS = {  # nomes (temporada corrente) dos grupos aprovados: 1, 3, 4, 5 e 6
    "Brasileirão Série A", "Brasileirão Série B", "Brasileirão Série C", "Brasileirão Série D",
    "Premier League", "Bundesliga", "LaLiga", "Serie A", "Ligue 1", "Primeira Liga",
    "EFL Championship", "EFL League One", "EFL League Two", "2. Bundesliga", "3. Liga", "LaLiga 2", "Serie B", "Ligue 2", "Segunda Liga",
    "FA Cup", "EFL Cup", "DFB Pokal", "Copa del Rey", "Coppa Italia", "Coupe de France", "Taça de Portugal", "Copa do Brasil", "Supercopa do Brasil", "Franz Beckenbauer Supercup",
    "Champions League", "Europa League", "Conference League", "Libertadores", "Sudamericana", "CONMEBOL Recopa",
}
now = datetime.now(timezone.utc)
reviewed_all = {r.cache_key: r for r in ApiCache.objects.filter(cache_key__startswith="postmatch-json:")}
fresh_teams = set(ApiCache.objects.filter(cache_key__startswith="team-players:", fetched_at__gte=now - timedelta(hours=24)).values_list("cache_key", flat=True))
tot = {"rodadas": 0, "partidas": 0, "times": 0, "base": 0}
print("liga | temp | slug | rodadas | encerradas a revisar | (das quais nunca lidas) | agend. <=3h | times | pedidos estimados")
for tl in TrackedLeague.objects.filter(is_active=True, season_label__in=["2026", "26/27"]).order_by("sort_order"):
    if tl.name.strip() not in ESCOLHIDAS:
        continue
    t, s = tl.tournament_id, tl.season_id
    rr = ApiCache.objects.filter(cache_key=f"rounds:{t}:{s}").first()
    n_rod = len((rr.payload or {}).get("rounds", [])) if rr else 0
    calendario_velho = not ApiCache.objects.filter(cache_key=f"json-calendar:{t}:{s}", fetched_at__gte=now - timedelta(days=1)).exists()
    pedidos_cal = (1 + n_rod) if calendario_velho else 0
    ms = catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s, sofascore_id__isnull=False)
    rev, nunca, prox = 0, 0, 0
    for m in ms:
        if m.status == "scheduled" and m.date > now + timedelta(hours=3):
            continue
        r = reviewed_all.get(f"postmatch-json:{m.sofascore_id}")
        if r and (r.payload.get("complete") or r.fetched_at > now - timedelta(hours=24)):
            continue
        if m.status == "finished":
            rev += 1
            nunca += r is None
        else:
            prox += 1
    ids_times = scope.team_ids(t, s) or set()
    n_times = len([x for x in ids_times if f"team-players:{x}" not in fresh_teams])
    est = 2 + pedidos_cal + 7 * rev + prox + 2 * n_times
    for k, v in (("rodadas", pedidos_cal), ("partidas", 7 * rev + prox), ("times", 2 * n_times), ("base", 2)):
        tot[k] += v
    print(f"{tl.name} | {tl.season_label} | {tl.slug} | {n_rod} | {rev} | {nunca} | {prox} | {n_times} | {est}")
print("\nTOTAL por componente:", tot, "| soma:", sum(tot.values()))
