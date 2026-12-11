"""Compare public fixture snapshots with catalog records without changing either."""
import json
import os
from pathlib import Path
import sys
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from django.utils import timezone
from apps.catalog.models import Match
from apps.catalog.visibility import hide_superseded_events
from apps.sofascore.models import ApiCache, TrackedLeague
from apps.sofascore.transform import regular_goals


def audit():
    games = {str(m.sofascore_id): m for m in Match.objects.exclude(sofascore_id=None)
             .select_related('home_team', 'away_team')
             .only('sofascore_id', 'home_score', 'away_score', 'status', 'home_team__sofascore_id', 'away_team__sofascore_id').iterator()}
    findings, seasons, checked = [], [], 0
    leagues = list(TrackedLeague.objects.filter(is_active=True))
    keys = [f'fixtures:{league.tournament_id}:{league.season_id}' for league in leagues]
    sources = {row.cache_key: row for row in ApiCache.objects.filter(cache_key__in=keys)}
    for league in leagues:
        source = sources.get(f'fixtures:{league.tournament_id}:{league.season_id}')
        count = 0
        for event in hide_superseded_events(source.payload if source else []):
            eid = str(event.get('id'))
            # The official Premier calendar also uses catalog UUID identifiers.
            if not eid.isdigit():
                continue
            checked += 1
            count += 1
            game = games.get(eid)
            entry = dict(slug=league.slug, event=eid)
            if not game:
                findings.append(dict(entry, kind='fixture_without_catalog_match'))
                continue
            for side in ('home', 'away'):
                team = getattr(game, f'{side}_team')
                provider = (event.get(f'{side}Team') or {}).get('id')
                if provider and (not team or team.sofascore_id != provider):
                    findings.append(dict(entry, kind='fixture_team_mismatch', side=side))
            if (event.get('status') or {}).get('type') != 'finished':
                continue
            score = [regular_goals(event.get(f'{s}Score')) for s in ('home', 'away')]
            if None not in score and (score != [game.home_score, game.away_score] or game.status != 'finished'):
                findings.append(dict(entry, kind='finished_fixture_result_mismatch', snapshot=score,
                                     catalog=[game.home_score, game.away_score], catalog_status=game.status))
        seasons.append(dict(slug=league.slug, fixtures_checked=count))
    result = dict(checked_at=timezone.now().isoformat(), seasons=seasons, fixtures_checked=checked,
                  finding_counts=dict(Counter(f['kind'] for f in findings)), findings=findings,
                  scope='Snapshot/catalog agreement only; differences require checking source freshness and result verification before repair.')
    path = Path(__file__).resolve().parents[1] / 'data/statistics-reconciliation.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(fixtures_checked=checked, finding_counts=result['finding_counts'])))


if __name__ == '__main__':
    audit()
