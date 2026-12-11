"""
Retrato SOMENTE LEITURA do banco (coleta do Sofascore e catálogo). Sessão em modo READ ONLY: só SELECT.
Uso: python coleta\\retrato_banco.py <rotulo>   ->   grava coleta\\retratos\\retrato_<rotulo>_<AAAA-MM-DD_HHMMZ>.json
Nada é gravado no banco. Os retratos ficam em arquivos NOVOS (nunca sobrescreve).
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402
from django.db.models import Count, Max, Min  # noqa: E402

from apps.catalog import models as c  # noqa: E402
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague  # noqa: E402


def main(rotulo: str) -> None:
    agora = datetime.now(timezone.utc)
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    out = {"gerado_em_utc": agora.isoformat(), "rotulo": rotulo, "somente_leitura": True}
    out["configuracao"] = {
        "CATALOG_ALLOWED_SEASONS": [list(x) for x in settings.CATALOG_ALLOWED_SEASONS],
        "SOFASCORE_OFFLINE": settings.SOFASCORE_OFFLINE,
        "SOFASCORE_JSON_ENABLED": settings.SOFASCORE_JSON_ENABLED,
        "SOFASCORE_REQUESTS_PER_SECOND": getattr(settings, "SOFASCORE_REQUESTS_PER_SECOND", None),
    }
    out["contagens_tabelas"] = {m._meta.label: m.objects.count() for m in (
        c.Competition, c.Season, c.Team, c.Player, c.Match, c.MatchEvent, c.PlayerMatchStat)}
    out["contagens_tabelas"].update({"sofascore.TrackedLeague": TrackedLeague.objects.count(),
                                     "sofascore.SyncRun": SyncRun.objects.count(), "sofascore.ApiCache": ApiCache.objects.count()})
    out["partidas_por_status"] = dict(c.Match.objects.values_list("status").annotate(n=Count("pk")).order_by("status"))
    out["apicache_por_tipo"] = {k: {"n": n, "ultima_busca": (u.isoformat() if u else None)}
                                for k, n, u in ApiCache.objects.values_list("kind").annotate(n=Count("pk"), u=Max("fetched_at")).order_by("kind")}
    out["syncrun_por_status"] = dict(SyncRun.objects.values_list("status").annotate(n=Count("pk")))
    out["bloqueio_registrado"] = list(ApiCache.objects.filter(kind="block").values_list("cache_key", "payload", "fetched_at").order_by("-fetched_at")[:3])
    out["bloqueio_registrado"] = [[a, b, d.isoformat()] for a, b, d in out["bloqueio_registrado"]]
    ligas = []
    for tl in TrackedLeague.objects.order_by("sort_order", "name"):
        ult_ok = SyncRun.objects.filter(league=tl, status__in=["success", "partial"]).order_by("-finished_at").first()
        ult = SyncRun.objects.filter(league=tl).order_by("-created_at").first()
        ms = c.Match.objects.filter(competition__sofascore_id=tl.tournament_id, season__sofascore_id=tl.season_id)
        agg = ms.aggregate(n=Count("pk"), primeiro=Min("date"), ultimo=Max("date"))
        fin = ms.filter(status="finished")
        ligas.append({
            "liga": tl.name, "temporada": tl.season_label, "tournament_id": tl.tournament_id, "season_id": tl.season_id,
            "slug": tl.slug, "ativa": tl.is_active, "sync_enabled": tl.sync_enabled, "next_sync_at": tl.next_sync_at.isoformat() if tl.next_sync_at else None,
            "sync_daily_time": str(tl.sync_daily_time) if tl.sync_daily_time else None,
            "ultima_sync_ok": ({"status": ult_ok.status, "fim": ult_ok.finished_at.isoformat() if ult_ok.finished_at else None} if ult_ok else None),
            "ultima_sync": ({"status": ult.status, "criada": ult.created_at.isoformat(), "erro": (ult.error or "")[:200]} if ult else None),
            "partidas": agg["n"], "primeira_data": agg["primeiro"].isoformat() if agg["primeiro"] else None,
            "ultima_data": agg["ultimo"].isoformat() if agg["ultimo"] else None,
            "finalizadas": fin.count(), "ultima_finalizada": (fin.aggregate(m=Max("date"))["m"].isoformat() if fin.exists() else None),
            "agendadas_com_data_passada": ms.exclude(status="finished").filter(date__lt=agora).count(),
            "agendadas_futuras": ms.exclude(status="finished").filter(date__gte=agora).count(),
            "finalizadas_desde_2026_11_08": fin.filter(date__gte=datetime(2026, 11, 8, tzinfo=timezone.utc)).count(),
        })
    out["ligas"] = ligas
    pasta = Path(__file__).resolve().parent / "retratos"
    pasta.mkdir(exist_ok=True)
    arq = pasta / f"retrato_{rotulo}_{agora.strftime('%Y-%m-%d_%H%MZ')}.json"
    assert not arq.exists()
    arq.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("gravado:", arq)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "antes")
