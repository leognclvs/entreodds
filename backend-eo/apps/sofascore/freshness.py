"""Collection timestamps for catalog-derived season data, without network access."""
import hashlib
import json

from django.db.models import Q

from apps.catalog.models import Match
from .models import ApiCache


def catalog_results_timestamp(league):
    """Use successfully imported result sources, rather than the initial calendar.

    A fetched resource whose projection is pending must not make the catalog
    appear current. The official import remains a valid fallback.
    """
    ids = Match.objects.filter(
        competition__sofascore_id=league.tournament_id,
        season__sofascore_id=league.season_id,
    ).exclude(sofascore_id=None).values_list('sofascore_id', flat=True)
    keys = [f'event:{eid}' for eid in ids]
    keys.append(f'fixtures:{league.tournament_id}:{league.season_id}')
    sources = ApiCache.objects.filter(
        Q(cache_key__in=keys, catalog_import__isnull=False)
        | Q(cache_key=f'premier-official:{league.season_id}')
    )
    for source in sources.order_by('-fetched_at').values('pk', 'cache_key', 'fetched_at', 'catalog_import__synced_at', 'catalog_import__fingerprint'):
        stamp = source['fetched_at']
        synced = source['catalog_import__synced_at']
        if source['cache_key'].startswith('premier-official:') or (synced and synced >= stamp):
            return stamp
        # An unchanged snapshot can be fetched again without reimporting it.
        # Compare the import fingerprint before using that newer collection date.
        from .catalog_sync import VERSION
        payload = ApiCache.objects.values_list('payload', flat=True).get(pk=source['pk'])
        digest = hashlib.sha256(json.dumps([VERSION, payload], sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        if digest == source['catalog_import__fingerprint']:
            return stamp
    return None
