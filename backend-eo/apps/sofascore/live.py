"""Short live-score snapshots shared by the header and collection workers."""
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from . import client
from .catalog_sync import project_cache
from .models import ApiCache, TrackedLeague

FRESH_SECONDS = 90


def active_events(events):
    pairs = set(TrackedLeague.objects.filter(is_active=True).values_list("tournament_id", "season_id"))
    return [e for e in events if (e.get("tournament", {}).get("uniqueTournament", {}).get("id"), e.get("season", {}).get("id")) in pairs and e.get("status", {}).get("type") == "inprogress"]


def refresh_live_scores():
    if not TrackedLeague.objects.filter(is_active=True).exists():
        return []
    previous = ApiCache.objects.filter(cache_key="live").first()
    previous_ids = {e["id"] for e in previous.payload if e.get("id")} if previous else set()
    pending = ApiCache.objects.filter(cache_key="live:pending-finish").first()
    pending_ids = set(pending.payload.get("ids", [])) if pending else set()
    events = active_events(client.load_live_events())
    now = timezone.now()
    ApiCache.objects.update_or_create(cache_key="live", defaults={"kind": "live", "payload": events, "fetched_at": now})
    for event in events:
        row, _ = ApiCache.objects.update_or_create(cache_key=f"event:{event['id']}", defaults={"kind": "event", "payload": event, "fetched_at": now})
        project_cache(row)
    from .live_details import refresh_fixture_resources
    for event in events:
        refresh_fixture_resources(event["id"])
    current_ids = {e["id"] for e in events}
    remaining = []
    for eid in sorted((previous_ids | pending_ids) - current_ids):
        try:
            event = client.load_event(eid)
            row, _ = ApiCache.objects.update_or_create(cache_key=f"event:{eid}", defaults={"kind": "event", "payload": event, "fetched_at": timezone.now()})
            project_cache(row)
            if event.get("status", {}).get("type") == "finished":
                coverage = refresh_fixture_resources(eid, force=True)
                if any(value.get("error") for value in coverage.values()):
                    remaining.append(eid)
            elif event.get("status", {}).get("type") == "inprogress":
                remaining.append(eid)
        except client.SofascoreError:
            remaining.append(eid)
    ApiCache.objects.update_or_create(cache_key="live:pending-finish", defaults={"kind": "live_status", "payload": {"ids": remaining}, "fetched_at": timezone.now()})
    return events


def refresh_live_if_due():
    previous = ApiCache.objects.filter(cache_key="live:attempt").first()
    if previous and previous.fetched_at > timezone.now() - timedelta(seconds=30):
        return
    try:
        events = refresh_live_scores()
        result = {"ok": True, "matches": len(events)}
    except client.SofascoreError as exc:
        result = {"ok": False, "detail": str(exc)}
    ApiCache.objects.update_or_create(cache_key="live:attempt", defaults={"kind": "live_status", "payload": result, "fetched_at": timezone.now()})


def read_live_scores():
    # The public site reads Neon only in offline mode; workers refresh the source.
    if not getattr(settings, "SOFASCORE_OFFLINE", True):
        refresh_live_if_due()
    row = ApiCache.objects.filter(cache_key="live").first()
    stale = not row or row.fetched_at < timezone.now() - timedelta(seconds=FRESH_SECONDS)
    return (active_events(row.payload) if row and not stale else []), row.fetched_at if row else None, stale
