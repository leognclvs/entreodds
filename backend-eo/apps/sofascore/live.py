"""Short live-score snapshots shared by the header and collection workers."""
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from . import client
from .catalog_sync import project_cache
from .models import ApiCache, TrackedLeague

FRESH_SECONDS = 30
REFRESH_SECONDS = 10
TERMINAL_STATES = {'finished', 'canceled', 'cancelled', 'postponed'}


def _confirmed_at(event, fallback):
    value = event.get('_live_confirmed_at')
    try:
        parsed = parse_datetime(value) if value else None
        return parsed if parsed and timezone.is_aware(parsed) else fallback
    except (TypeError, ValueError):
        return fallback


def _apply_confirmation(event, stamp):
    """Update/remove a retained capsule only after an explicit event response."""
    state = event.get('status', {}).get('type')
    if state not in TERMINAL_STATES and state != 'inprogress':
        return
    with transaction.atomic():
        snapshot = ApiCache.objects.select_for_update().filter(cache_key='live').first()
        if not snapshot:
            return
        payload = []
        for previous in snapshot.payload:
            if previous.get('id') != event.get('id'):
                payload.append(previous)
            elif state == 'inprogress' and _confirmed_at(previous, snapshot.fetched_at) <= stamp:
                payload.append({**event, '_live_confirmed_at': stamp.isoformat(), '_live_missing': False})
            elif state == 'inprogress':
                payload.append(previous)
        snapshot.payload = payload
        snapshot.save(update_fields=['payload'])


def _store_header(event, stamp):
    """A delayed detail sweep must not overwrite a newer score/final whistle."""
    with transaction.atomic():
        row, _ = ApiCache.objects.get_or_create(cache_key=f"event:{event['id']}", defaults={'kind': 'event', 'payload': event, 'fetched_at': stamp})
        row = ApiCache.objects.select_for_update().get(pk=row.pk)
        if row.fetched_at > stamp:
            return row, False
        row.payload, row.fetched_at = event, stamp
        row.save(update_fields=['payload', 'fetched_at'])
        return row, True


def refresh_live_statuses():
    snapshot = ApiCache.objects.filter(cache_key='live').first()
    if not snapshot:
        return
    now = timezone.now()
    for event in active_events(snapshot.payload):
        if not event.get('_live_missing') and _confirmed_at(event, snapshot.fetched_at) > now - timedelta(seconds=FRESH_SECONDS):
            continue
        try:
            confirmed = client.load_event(event['id'])
            stamp = timezone.now()
            row, changed = _store_header(confirmed, stamp)
            if not changed:
                continue
            _apply_confirmation(confirmed, stamp)
            if confirmed.get('status', {}).get('type') in TERMINAL_STATES:
                _pending_update(add={event['id']})
            project_cache(row)
        except client.SofascoreError:
            break


def active_events(events):
    pairs = set(TrackedLeague.objects.filter(is_active=True).values_list("tournament_id", "season_id"))
    return [e for e in events if (e.get("tournament", {}).get("uniqueTournament", {}).get("id"), e.get("season", {}).get("id")) in pairs and e.get("status", {}).get("type") == "inprogress"]


def _pending_update(*, add=(), remove=()):
    with transaction.atomic():
        row, _ = ApiCache.objects.get_or_create(cache_key="live:pending-finish", defaults={"kind": "live_status", "payload": {"ids": []}, "fetched_at": timezone.now()})
        row = ApiCache.objects.select_for_update().get(pk=row.pk)
        ids = (set(row.payload.get("ids", [])) | set(add)) - set(remove)
        row.payload = {"ids": sorted(ids)}
        row.fetched_at = timezone.now()
        row.save(update_fields=["payload", "fetched_at"])


def refresh_live_scores(*, include_details=True):
    if not TrackedLeague.objects.filter(is_active=True).exists():
        return []
    events = active_events(client.load_live_events())
    now = timezone.now()
    current = {event['id'] for event in events}
    with transaction.atomic():
        snapshot, _ = ApiCache.objects.get_or_create(cache_key='live', defaults={'kind': 'live', 'payload': [], 'fetched_at': now})
        snapshot = ApiCache.objects.select_for_update().get(pk=snapshot.pk)
        previous = active_events(snapshot.payload)
        missing = {event['id'] for event in previous} - current
        retained = [{**event, '_live_confirmed_at': _confirmed_at(event, snapshot.fetched_at).isoformat(), '_live_missing': True} for event in previous if event['id'] in missing]
        snapshot.payload = [{**event, '_live_confirmed_at': now.isoformat(), '_live_missing': False} for event in events] + retained
        snapshot.fetched_at = now
        snapshot.save(update_fields=['payload', 'fetched_at'])
    _pending_update(add=missing)
    if include_details:
        refresh_live_details()
    return events


def refresh_live_details():
    refresh_live_statuses()
    snapshot = ApiCache.objects.filter(cache_key="live").first()
    if not snapshot:
        return
    events = active_events(snapshot.payload)
    pending = ApiCache.objects.filter(cache_key="live:pending-finish").first()
    pending_ids = set(pending.payload.get("ids", [])) if pending else set()
    for event in events:
        if event.get('_live_missing') or _confirmed_at(event, snapshot.fetched_at) < timezone.now() - timedelta(seconds=FRESH_SECONDS):
            continue
        # Preserve the provider timestamp even if projecting many games is slow.
        row, changed = _store_header(event, _confirmed_at(event, snapshot.fetched_at))
        if changed:
            project_cache(row)
    from .live_details import refresh_fixture_resources
    for event in events:
        if not event.get('_live_missing'):
            refresh_fixture_resources(event["id"])
    current_ids = {e["id"] for e in events if not e.get('_live_missing')}
    completed = set()
    for eid in sorted(pending_ids - current_ids):
        try:
            cached = ApiCache.objects.filter(cache_key=f'event:{eid}').first()
            if any(event['id'] == eid for event in events) and (not cached or cached.payload.get('status', {}).get('type') not in TERMINAL_STATES):
                continue
            event = cached.payload if cached and cached.payload.get('status', {}).get('type') in TERMINAL_STATES else client.load_event(eid)
            row, _ = ApiCache.objects.update_or_create(cache_key=f"event:{eid}", defaults={"kind": "event", "payload": event, "fetched_at": timezone.now()})
            _apply_confirmation(event, row.fetched_at)
            project_cache(row)
            if event.get("status", {}).get("type") == "finished":
                coverage = refresh_fixture_resources(eid, force=True)
                if not any(value.get("error") for value in coverage.values()):
                    completed.add(eid)
            elif event.get("status", {}).get("type") != "inprogress":
                completed.add(eid)
        except client.SofascoreError:
            pass
    _pending_update(remove=completed)


def refresh_live_if_due(*, include_details=True):
    previous = ApiCache.objects.filter(cache_key="live:attempt").first()
    if previous and previous.fetched_at > timezone.now() - timedelta(seconds=REFRESH_SECONDS):
        return
    try:
        events = refresh_live_scores(include_details=include_details)
        result = {"ok": True, "matches": len(events)}
    except client.SofascoreError as exc:
        result = {"ok": False, "detail": str(exc)}
    ApiCache.objects.update_or_create(cache_key="live:attempt", defaults={"kind": "live_status", "payload": result, "fetched_at": timezone.now()})


def read_live_scores():
    # The public site reads Neon only in offline mode; workers refresh the source.
    if not getattr(settings, "SOFASCORE_OFFLINE", True):
        refresh_live_if_due(include_details=False)
    row = ApiCache.objects.filter(cache_key="live").first()
    events = active_events(row.payload) if row else []
    now = timezone.now()
    payload = [{**event, '_live_stale': _confirmed_at(event, row.fetched_at) < now - timedelta(seconds=FRESH_SECONDS),
                '_live_confirmed_at': _confirmed_at(event, row.fetched_at).isoformat()} for event in events]
    stale = not row or row.fetched_at < now - timedelta(seconds=FRESH_SECONDS) or any(event['_live_stale'] for event in payload)
    return payload, row.fetched_at if row else None, stale
