"""Repair missing match participants from existing scoped fixtures.

Dry run by default. --apply writes a JSON backup before changing only missing
team references/names; scores, dates and existing references remain intact.
--refresh-scorers refreshes outdated rankings through the configured transport.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.catalog import models as c
from apps.sofascore import client, scope
from apps.sofascore.catalog_sync import Projection
from apps.sofascore.models import ApiCache, TrackedLeague
from apps.sofascore.public_pages import NotProvided, PageBlocked


def repair_participants(output, apply=False):
    leagues = list(TrackedLeague.objects.all())
    keys = [f'fixtures:{lg.tournament_id}:{lg.season_id}' for lg in leagues]
    candidates = list(c.Match.objects.filter(Q(home_team=None) | Q(away_team=None)).only(
        'id', 'sofascore_id', 'competition_id', 'season_id', 'home_team_id', 'away_team_id', 'home_team_name', 'away_team_name'))
    ids = {m.sofascore_id for m in candidates}
    raw = {e['id']: e for row in ApiCache.objects.filter(cache_key__in=keys).only('payload') for e in row.payload if e.get('id') in ids and scope.event_allowed(e)}
    plan = []
    for match in candidates:
        event = raw.get(match.sofascore_id)
        if not event:
            continue
        for side in ('home', 'away'):
            team = event.get(f'{side}Team') or {}
            if not getattr(match, f'{side}_team_id') and team.get('id') and team.get('name'):
                plan.append(dict(match_id=str(match.pk), side=side, old_team_id=None,
                                 old_name=getattr(match, f'{side}_team_name'), provider_team=team))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(dict(created_at=timezone.now().isoformat(), apply=apply, changes=plan), ensure_ascii=False, indent=2), encoding='utf-8')
    if not apply:
        return dict(planned=len(plan), matches=len({p['match_id'] for p in plan}))
    projection = Projection()
    teams = {}
    # All team identities come from fixtures of explicitly selected seasons.
    for change in plan:
        raw_team = change['provider_team']
        if raw_team['id'] not in teams:
            with transaction.atomic():
                teams[raw_team['id']] = projection.team(raw_team)
            projection.flush_settled()
    memberships = {}
    changed = {}
    with transaction.atomic():
        by_id = {str(m.pk): m for m in c.Match.objects.select_for_update().filter(pk__in=[m.pk for m in candidates]).only('id', 'season_id', 'competition_id', 'home_team_id', 'away_team_id', 'home_team_name', 'away_team_name')}
        applied = []
        for change in plan:
            team = teams[change['provider_team']['id']]
            if not team:
                continue
            match = by_id[change['match_id']]
            if getattr(match, f"{change['side']}_team_id"):
                continue
            setattr(match, f"{change['side']}_team", team)
            setattr(match, f"{change['side']}_team_name", team.name)
            changed[match.pk] = match
            applied.append(change)
            if match.season_id and match.competition_id:
                memberships[(team.pk, match.season_id, match.competition_id)] = c.TeamSeason(team=team, season_id=match.season_id, competition_id=match.competition_id)
        # Restrict updates to the exact side to avoid overwriting concurrent changes.
        for side in ('home', 'away'):
            group = [by_id[p['match_id']] for p in applied if p['side'] == side]
            c.Match.objects.bulk_update(group, [f'{side}_team', f'{side}_team_name'], batch_size=200)
        c.TeamSeason.objects.bulk_create(list(memberships.values()), ignore_conflicts=True)
    return dict(repaired_matches=len(changed), participants=len(teams), backup=str(output))


def refresh_scorers(output):
    results = []
    for lg in TrackedLeague.objects.filter(is_active=True):
        fixtures = ApiCache.objects.filter(cache_key=f'fixtures:{lg.tournament_id}:{lg.season_id}').first()
        row = ApiCache.objects.filter(cache_key=f'topscorers:{lg.tournament_id}:{lg.season_id}').first()
        newer = fixtures and any(e.get('status', {}).get('type') == 'finished' and (e.get('startTimestamp') or 0) > (row.fetched_at.timestamp() if row else 0) for e in fixtures.payload)
        if not newer:
            continue
        try:
            payload = client.load_top_scorers(lg.tournament_id, lg.season_id)
            if not payload.get('goals'):
                results.append(dict(slug=lg.slug, status='unavailable'))
                continue
            # Preserve the previous snapshot before replacing it.
            backup = output.with_name(f'scorers-before-{lg.slug}.json')
            backup.write_text(json.dumps(dict(fetched_at=row.fetched_at.isoformat() if row else None, payload=row.payload if row else None), ensure_ascii=False), encoding='utf-8')
            saved, _ = ApiCache.objects.update_or_create(cache_key=f'topscorers:{lg.tournament_id}:{lg.season_id}', defaults=dict(kind='topscorers', payload=payload, fetched_at=timezone.now()))
            # Ranking reads use the snapshot directly. Import missing linked
            # players only; unrelated statistical rankings can contain hundreds
            # of repeats, and normal collection handles their projection.
            existing = set(c.Player.objects.filter(sofascore_id__in=[r.get('player', {}).get('id') for r in payload['goals']]).values_list('sofascore_id', flat=True))
            missing = [r for r in payload['goals'] if r.get('player', {}).get('id') not in existing]
            if missing:
                with transaction.atomic():
                    projection = Projection()
                    projection.top_players({'goals': missing}, lg.tournament_id, lg.season_id)
                projection.flush_settled()
            results.append(dict(slug=lg.slug, status='refreshed', players=len(payload['goals'])))
        except client.SofascoreError as exc:
            if isinstance(exc, NotProvided) and row is None:
                ApiCache.objects.create(cache_key=f'topscorers:{lg.tournament_id}:{lg.season_id}', kind='topscorers',
                                        payload={'goals': [], 'assists': [], 'not_provided': True}, fetched_at=timezone.now())
            results.append(dict(slug=lg.slug, status='blocked' if isinstance(exc, PageBlocked) else 'failed', error=str(exc)))
            if isinstance(exc, PageBlocked):
                break
        print(json.dumps(results[-1], ensure_ascii=True), flush=True)
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    return dict(Counter(r['status'] for r in results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--refresh-scorers', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.refresh_scorers:
        print(refresh_scorers(args.output))
    else:
        print(repair_participants(args.output, args.apply))
