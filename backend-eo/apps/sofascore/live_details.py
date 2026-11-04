"""Refresh game resources in the worker; public requests read the Neon snapshot."""
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from . import client
from .catalog_sync import project_cache
from .models import ApiCache
from .public_pages import Unavailable, PageBlocked

RESOURCES = (
    ("statistics", "event-stats", client.load_event_statistics, 30),
    ("lineups", "event-lineups", client.load_event_lineups, 60),
    ("incidents", "event-incidents", client.load_event_incidents, 30),
)


def refresh_fixture_resources(eid, *, force=False):
    coverage = {}
    for name, key, loader, ttl in RESOURCES:
        previous = ApiCache.objects.filter(cache_key=f"{key}:{eid}").first()
        if previous and not force and previous.fetched_at > timezone.now() - timedelta(seconds=ttl):
            coverage[name] = {"available": True, "fetched_at": previous.fetched_at.isoformat()}
            continue
        try:
            data = loader(eid)
            if name == "statistics" and (not isinstance(data, list) or not data):
                raise Unavailable("Estatísticas ainda não publicadas.")
            if name == "lineups" and (not isinstance(data, dict) or not any((data.get(side) or {}).get("players") for side in ("home", "away"))):
                raise Unavailable("Escalação ainda não publicada.")
            if name == "incidents" and not isinstance(data, list):
                raise Unavailable("Eventos não publicados.")
            with transaction.atomic():
                row, _ = ApiCache.objects.update_or_create(cache_key=f"{key}:{eid}", defaults={"kind": "event", "payload": data, "fetched_at": timezone.now()})
                project_cache(row)
            coverage[name] = {"available": True, "fetched_at": row.fetched_at.isoformat()}
        except Exception as exc:
            coverage[name] = {"available": bool(previous), "fetched_at": previous.fetched_at.isoformat() if previous else None, "error": str(exc)[:300]}
            if isinstance(exc, PageBlocked):
                break
    ApiCache.objects.update_or_create(cache_key=f"live-detail:{eid}", defaults={"kind": "live_status", "payload": coverage, "fetched_at": timezone.now()})
    return coverage


def fixture_freshness(match):
    header = ApiCache.objects.filter(cache_key=f"event:{match.sofascore_id}").first() if match.sofascore_id else None
    fetched_at = header.fetched_at if header else None
    from .live_overlay import LiveOverlay
    update = LiveOverlay([match.sofascore_id] if match.sofascore_id else []).updates.get(str(match.sofascore_id))
    event = update[0] if update else {'status': {'type': 'inprogress' if match.status == 'live' else match.status}}
    if update:
        fetched_at = update[1]
    stale = bool(event.get('status', {}).get('type') == 'inprogress' and (not fetched_at or fetched_at < timezone.now() - timedelta(seconds=90)))
    details = ApiCache.objects.filter(cache_key=f"live-detail:{match.sofascore_id}").first() if match.sofascore_id else None
    resources = details.payload if details else {}
    return fetched_at, stale, resources
