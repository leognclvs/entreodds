"""Restore saved lineups skipped before missing cup teams were repaired.

Run after repair_statistics.py. Defaults to a dry run; --apply preserves a
backup and projects only resources that contain missing player identities.
"""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Q
from apps.catalog import models as c
from apps.sofascore.catalog_sync import Projection
from apps.sofascore.models import ApiCache


def repair_incidents(input_path, output):
    previous = json.loads(input_path.read_text(encoding='utf-8'))
    match_ids = {p['match_id'] for p in previous['changes']}
    events = list(c.MatchEvent.objects.filter(match_id__in=match_ids).filter(Q(player=None) | Q(player_name='')))
    output.write_text(json.dumps(list(c.MatchEvent.objects.filter(pk__in=[e.pk for e in events]).values()), cls=DjangoJSONEncoder, ensure_ascii=False), encoding='utf-8')
    eids = c.Match.objects.filter(pk__in=match_ids).values_list('sofascore_id', flat=True)
    players = dict(c.Player.objects.exclude(sofascore_id=None).values_list('sofascore_id', 'pk'))
    saved = {}
    for source in ApiCache.objects.filter(cache_key__in=[f'event-incidents:{eid}' for eid in eids]):
        eid = source.cache_key.split(':')[1]
        for raw in source.payload:
            player = raw.get('player') or raw.get('playerIn') or {}
            if raw.get('id') and player.get('id') in players:
                saved[f"sofascore:{eid}:incident:{raw['id']}"] = (players[player['id']], player.get('name') or '')
    changed = []
    for event in events:
        value = saved.get(event.source_key)
        if value:
            event.player_id = event.player_id or value[0]
            event.player_name = event.player_name or value[1]
            changed.append(event)
    c.MatchEvent.objects.bulk_update(changed, ['player', 'player_name'], batch_size=500)
    print(json.dumps(dict(incident_players_repaired=len(changed), unresolved=len(events)-len(changed))), flush=True)


def run(input_path, output, apply):
    previous = json.loads(input_path.read_text(encoding='utf-8'))
    match_ids = {p['match_id'] for p in previous['changes']}
    matches = list(c.Match.objects.filter(pk__in=match_ids).only('id', 'sofascore_id', 'home_team_id', 'away_team_id'))
    current = set(c.PlayerMatchStat.objects.filter(match_id__in=match_ids).values_list('match__sofascore_id', 'player__sofascore_id'))
    keys = [f'event-lineups:{m.sofascore_id}' for m in matches]
    sources = []
    new_players = {}
    existing = set(c.Player.objects.values_list('sofascore_id', flat=True))
    missing = 0
    for source in ApiCache.objects.filter(cache_key__in=keys):
        eid = int(source.cache_key.split(':')[1])
        rows = [r for side in ('home', 'away') for r in (source.payload.get(side) or {}).get('players', [])]
        absent = [r for r in rows if (eid, (r.get('player') or {}).get('id')) not in current]
        if not absent:
            continue
        sources.append(source)
        missing += len(absent)
        for row in absent:
            raw = row.get('player') or {}
            if raw.get('id') and raw.get('name') and raw['id'] not in existing:
                new_players[raw['id']] = c.Player(sofascore_id=raw['id'], name=raw['name'][:150], position=(raw.get('position') or '')[:30], nationality=((raw.get('country') or {}).get('name') or '')[:100])
    summary = dict(resources=len(sources), missing_stats=missing, new_players=len(new_players))
    print(json.dumps(summary), flush=True)
    if not apply:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8') as handle:
        json.dump(dict(summary=summary, matches=list(c.Match.objects.filter(pk__in=match_ids).values()), stats=list(c.PlayerMatchStat.objects.filter(match_id__in=match_ids).values())), handle, cls=DjangoJSONEncoder, ensure_ascii=False)
    c.Player.objects.bulk_create(list(new_players.values()), ignore_conflicts=True, batch_size=500)
    counts = {}
    # Restore historical statistics using known player identities. Profile
    # refresh belongs to the normal collector; avoid rewriting a player's
    # current profile from hundreds of historical lineup snapshots.
    player_ids = {r['player']['id'] for source in sources for side in ('home', 'away') for r in (source.payload.get(side) or {}).get('players', []) if (r.get('player') or {}).get('id')}
    known_players = {p.sofascore_id: p for p in c.Player.objects.filter(sofascore_id__in=player_ids).only('id', 'sofascore_id', 'name', 'position')}

    class StoredPlayerProjection(Projection):
        def player(self, raw, current_team=None, season_team=None):
            return known_players.get(raw.get('id')) if isinstance(raw, dict) else None

    # One transaction per resource; a retry sees already restored identities.
    for index, source in enumerate(sources, 1):
        projection = StoredPlayerProjection()
        with transaction.atomic():
            projection.lineups(int(source.cache_key.split(':')[1]), source.payload)
        projection.flush_settled()
        result = dict(projection.counts)
        for key, value in result.items():
            counts[key] = counts.get(key, 0) + value
        if index % 20 == 0 or index == len(sources):
            print(json.dumps(dict(processed=index, total=len(sources), counts=counts)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--incidents-only', action='store_true')
    args = parser.parse_args()
    if args.incidents_only and args.apply:
        repair_incidents(args.input, args.output)
    else:
        run(args.input, args.output, args.apply)
