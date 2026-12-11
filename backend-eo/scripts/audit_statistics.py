"""Audit every tracked season and catalog record, without network calls or DB writes.

Run from backend-eo: python scripts/audit_statistics.py --output data/statistics-audit.json
The JSON contains record IDs so findings can be reproduced and repaired.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from django.utils import timezone
from apps.catalog import models as c
from apps.sofascore import transform
from apps.sofascore.client import TTL
from apps.sofascore.models import ApiCache, TrackedLeague


def audit(verify_images=False):
    findings = []
    def issue(kind, entity, **details):
        findings.append(dict(kind=kind, entity=str(entity), **details))

    now = timezone.now()
    leagues = list(TrackedLeague.objects.filter(is_active=True))
    keys = [f'{kind}:{lg.tournament_id}:{lg.season_id}' for lg in leagues for kind in ('standings', 'fixtures', 'topscorers', 'cuptrees')]
    cache = {row.cache_key: row for row in ApiCache.objects.filter(cache_key__in=keys)}
    teams = {t.pk: t for t in c.Team.objects.only('id', 'name', 'logo', 'sofascore_id')}
    players = {p.pk: p for p in c.Player.objects.only('id', 'name', 'photo', 'sofascore_id')}
    matches = {m.pk: m for m in c.Match.objects.only('id', 'season_id', 'competition_id', 'home_team_id', 'away_team_id', 'date', 'status', 'home_score', 'away_score')}
    provider_teams = {t.sofascore_id for t in teams.values() if t.sofascore_id}
    provider_players = {p.sofascore_id for p in players.values() if p.sofascore_id}
    seasons = {s.pk: s for s in c.Season.objects.all()}
    by_provider_season = {s.sofascore_id: s for s in seasons.values()}
    summary = []
    for lg in leagues:
        item = dict(slug=lg.slug, tournament_id=lg.tournament_id, season_id=lg.season_id, resources={})
        for kind in ('standings', 'fixtures', 'topscorers', 'cuptrees'):
            row = cache.get(f'{kind}:{lg.tournament_id}:{lg.season_id}')
            if not row:
                item['resources'][kind] = None
                season = by_provider_season.get(lg.season_id)
                optional = kind == 'cuptrees' or (kind == 'standings' and season and season.format == 'copa')
                issue('optional_resource_unavailable' if optional else 'missing_resource', lg.slug, resource=kind)
                continue
            item['resources'][kind] = dict(fetched_at=row.fetched_at.isoformat(), stale=now >= row.fetched_at + TTL[kind])
            try:
                data = getattr(transform, {'topscorers': 'top_scorers', 'cuptrees': 'bracket'}.get(kind, kind))(row.payload)
            except Exception as exc:
                issue('transform_error', lg.slug, resource=kind, error=str(exc))
                continue
            if kind == 'cuptrees':
                continue
            item['resources'][kind]['records'] = len(data)
            seen = set()
            for record in data:
                rid = record.get('id') if kind == 'fixtures' else record.get('player_id') if kind == 'topscorers' else (record.get('phase'), record.get('group'), record.get('team_id'))
                if str(rid) in seen:
                    issue('duplicate_presentation', lg.slug, resource=kind, record=rid)
                seen.add(str(rid))
                if kind == 'standings':
                    if record['played'] != record['wins'] + record['draws'] + record['losses'] or record['goal_diff'] != record['goals_for'] - record['goals_against']:
                        issue('invalid_standing_totals', lg.slug, record=record)
                    if record.get('zone_description') and not record.get('zone_color'):
                        issue('zone_without_color', lg.slug, record=record)
                    if record.get('zone_color') and not re.fullmatch(r'#[0-9a-fA-F]{6}', record['zone_color']):
                        issue('invalid_zone_color', lg.slug, record=record)
                    if int(record['team_id']) not in provider_teams:
                        issue('team_link_without_catalog', lg.slug, team_id=record['team_id'])
                elif kind == 'topscorers':
                    if record.get('player_id') not in provider_players:
                        issue('player_link_without_catalog', lg.slug, player_id=record.get('player_id'))
                    if record['goals'] < 0 or (record['assists'] is not None and record['assists'] < 0) or not record['player_name']:
                        issue('invalid_scorer', lg.slug, record=record)
        f, s = (cache.get(f'{kind}:{lg.tournament_id}:{lg.season_id}') for kind in ('fixtures', 'topscorers'))
        if f and s:
            newer = [e['id'] for e in f.payload if e.get('status', {}).get('type') == 'finished' and (e.get('startTimestamp') or 0) > s.fetched_at.timestamp()]
            if newer:
                issue('scorers_older_than_results', lg.slug, matches=len(newer), latest_source=s.fetched_at.isoformat())
        summary.append(item)

    pairs = defaultdict(list)
    for m in matches.values():
        if not m.home_team_id or not m.away_team_id:
            issue('match_missing_team', m.pk)
        if m.home_team_id and m.home_team_id == m.away_team_id:
            issue('match_same_team', m.pk)
        if m.home_score < 0 or m.away_score < 0:
            issue('negative_score', m.pk)
        if m.status == 'finished' and m.date > now:
            issue('finished_in_future', m.pk)
        if m.season_id and seasons[m.season_id].competition_id != m.competition_id:
            issue('match_season_competition_mismatch', m.pk)
        if m.home_team_id and m.away_team_id:
            pairs[(m.season_id, m.home_team_id, m.away_team_id, m.date)].append(str(m.pk))
    for key, ids in pairs.items():
        if len(ids) > 1:
            from apps.catalog.visibility import hide_superseded
            visible = list(hide_superseded(c.Match.objects.filter(pk__in=ids)).values_list('pk', flat=True))
            issue('retained_provider_duplicate' if len(visible) == 1 else 'duplicate_match_at_kickoff', ids[0], ids=ids, public_records=len(visible))
    checked_assets = set()
    for model, records, asset in [('team', teams.values(), 'logo'), ('player', players.values(), 'photo'), ('competition', c.Competition.objects.all(), 'logo')]:
        for obj in records:
            if not obj.name.strip() or '\ufffd' in obj.name:
                issue('invalid_name', obj.pk, model=model)
            image = getattr(obj, asset)
            if image and image.name not in checked_assets:
                checked_assets.add(image.name)
                if not image.storage.exists(image.name):
                    issue('missing_image_file', obj.pk, model=model, path=image.name)
                elif verify_images:
                    try:
                        if image.name.lower().endswith('.svg'):
                            from xml.etree import ElementTree
                            with image.storage.open(image.name, 'rb') as handle:
                                ElementTree.parse(handle)
                        else:
                            from PIL import Image
                            with image.storage.open(image.name, 'rb') as handle, Image.open(handle) as picture:
                                picture.verify()
                    except Exception as exc:
                        issue('invalid_image_file', obj.pk, model=model, path=image.name, error=str(exc))
    stats_count = 0
    stat_keys = set()
    for stat in c.PlayerMatchStat.objects.only('id', 'match_id', 'player_id', 'team', 'minutes_played', 'rating').iterator(chunk_size=4000):
        stats_count += 1
        key = (stat.match_id, stat.player_id, stat.team)
        if stat.player_id and key in stat_keys:
            issue('duplicate_player_match_stat', stat.pk, match_id=str(stat.match_id), player_id=str(stat.player_id))
        stat_keys.add(key)
        if stat.team not in ('home', 'away') or stat.minutes_played > 130 or not 0 <= stat.rating <= 10:
            issue('invalid_player_match_stat', stat.pk, match_id=str(stat.match_id), minutes=stat.minutes_played, rating=str(stat.rating), team=stat.team)
        if not stat.player_id:
            issue('stat_missing_player', stat.pk, match_id=str(stat.match_id))
    return dict(checked_at=now.isoformat(), scope='Internal consistency of every catalog row and active season; this is not an independent verification of every sporting fact against official sources.', counts=dict(leagues=len(leagues), matches=len(matches), teams=len(teams), players=len(players), player_match_stats=stats_count, image_files=len(checked_assets), teams_with_logo=sum(bool(t.logo) for t in teams.values()), players_with_photo=sum(bool(p.photo) for p in players.values())), finding_counts=dict(Counter(f['kind'] for f in findings)), leagues=summary, findings=findings)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-images', action='store_true', help='Validate image contents, including SVG syntax.')
    args = parser.parse_args()
    result = audit(args.verify_images)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('checked_at', 'counts', 'finding_counts')}, ensure_ascii=False))
