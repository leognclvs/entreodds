"""Diagnóstico SOMENTE LEITURA: últimas execuções de coleta, erros, execuções 'running' antigas, rodadas por liga."""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402
from django.db.models import Count  # noqa: E402

from apps.catalog import models as c  # noqa: E402
from apps.sofascore.models import ApiCache, SyncRun  # noqa: E402

with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

print("== Execuções 'running' (possivelmente órfãs) e 'failed'")
for r in SyncRun.objects.filter(status__in=["running", "failed"]).select_related("league").order_by("-created_at"):
    print(" ", r.status, r.league.name, r.league.season_label, "criada", r.created_at.isoformat()[:16], "heartbeat", (r.heartbeat_at.isoformat()[:16] if r.heartbeat_at else None), "|", (r.error or "")[:160].replace("\n", " "))

print("\n== Últimas 12 execuções (qualquer status)")
for r in SyncRun.objects.select_related("league").order_by("-created_at")[:12]:
    cov = r.coverage or {}
    indisp = {k: v.get("detail", "")[:90] for k, v in cov.items() if isinstance(v, dict) and v.get("unavailable")}
    print(" ", r.created_at.isoformat()[:16], r.league.name, r.league.season_label, r.status, f"{r.progress}/{r.total}", "| erro:", (r.error or "")[:140].replace("\n", " "), "| indisponível:", indisp)

print("\n== Mensagens de erro/indisponível mais frequentes nas execuções 'partial' (cobertura)")
cont = {}
for r in SyncRun.objects.filter(status="partial"):
    for k, v in (r.coverage or {}).items():
        if isinstance(v, dict) and v.get("unavailable"):
            chave = (k, (v.get("detail") or "")[:100])
            cont[chave] = cont.get(chave, 0) + v["unavailable"]
for (k, d), n in sorted(cont.items(), key=lambda x: -x[1])[:10]:
    print(f"  {n:6d}  {k}: {d}")

print("\n== Rodadas por liga-temporada ativa (nº de pedidos de calendário por coleta completa) e jogos pendentes")
total_pend = 0
for rr in ApiCache.objects.filter(kind="rounds"):
    pass
from apps.sofascore.models import TrackedLeague  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

agora = datetime.now(timezone.utc)
linhas = []
for tl in TrackedLeague.objects.filter(is_active=True).order_by("sort_order"):
    row = ApiCache.objects.filter(cache_key=f"rounds:{tl.tournament_id}:{tl.season_id}").first()
    n_rod = len((row.payload or {}).get("rounds", [])) if row else None
    ms = c.Match.objects.filter(competition__sofascore_id=tl.tournament_id, season__sofascore_id=tl.season_id)
    pend = ms.exclude(status="finished").filter(date__lt=agora).count()
    prox3h = ms.exclude(status="finished").filter(date__gte=agora).count()
    linhas.append((tl.name, tl.season_label, n_rod, pend, prox3h))
for l in linhas:
    print("  ", l)
print("TOTAL agendadas com data passada (a verificar):", sum(l[3] for l in linhas), "| agendadas futuras:", sum(l[4] for l in linhas), "| rodadas (soma):", sum(l[2] or 0 for l in linhas))
print("\n== Partida 'finished' com data 2026-11-22 (Regionalliga Nord)")
for m in c.Match.objects.filter(status="finished", date__gte=datetime(2026, 11, 8, tzinfo=timezone.utc)).values("sofascore_id", "date", "status", "created_at", "finished_at", "home_score", "away_score"):
    print(" ", m)
