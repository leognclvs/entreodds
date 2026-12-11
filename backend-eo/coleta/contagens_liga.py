"""Contagens somente leitura de uma liga (partidas, eventos, estatísticas, ApiCache, SyncRun). Uso: python coleta\contagens_liga.py <slug>"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django; django.setup()
from django.db import connection
from apps.catalog import models as c
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague
with connection.cursor() as cur: cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
l = TrackedLeague.objects.get(slug=sys.argv[1]); t, s = l.tournament_id, l.season_id
m = c.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s)
out = {"partidas": m.count(), "encerradas": m.filter(status="finished").count(),
       "eventos": c.MatchEvent.objects.filter(match__in=m).count(), "estatisticas_jogador": c.PlayerMatchStat.objects.filter(match__in=m).count(),
       "apicache_liga": ApiCache.objects.filter(cache_key__regex=rf"^(standings|rounds|fixtures|json-round):{t}:{s}").count(),
       "apicache_total": ApiCache.objects.count(), "apicache_event_partidas_liga": sum(ApiCache.objects.filter(cache_key__in=[f"event:{x}" for x in m.values_list("sofascore_id", flat=True)]).values_list("pk", flat=True).__len__() for _ in [0]),
       "syncrun_total": SyncRun.objects.count(), "syncrun_liga": SyncRun.objects.filter(league=l).count(), "team": c.Team.objects.count(), "player": c.Player.objects.count(), "match_total": c.Match.objects.count()}
print(json.dumps(out)); Path(__file__).parent.joinpath("verificacoes", f"contagens_{sys.argv[1]}_{sys.argv[2]}.json").write_text(json.dumps(out), encoding="utf-8") if len(sys.argv) > 2 else None
