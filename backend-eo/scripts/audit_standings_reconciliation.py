"""Read-only comparison of single-table leagues with their finished catalog games."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from apps.catalog.models import Season
from apps.catalog.decreed import standings_score
from apps.catalog.premier_league import standings_data
from apps.sofascore.models import TrackedLeague, ApiCache
from apps.sofascore.season_forecast import league_matches
from apps.sofascore.transform import standings


def audit():
    seasons = {s.sofascore_id: s for s in Season.objects.select_related('competition')}
    sources = {a.cache_key: a for a in ApiCache.objects.filter(cache_key__startswith='standings:')}
    records = []
    for league in TrackedLeague.objects.filter(is_active=True):
        season = seasons.get(league.season_id)
        if not season or (season.format or season.competition.format) != 'liga':
            continue
        source = sources.get(f'standings:{league.tournament_id}:{league.season_id}')
        if not source or not isinstance(source.payload, list) or len(source.payload) != 1:
            continue
        rows = (standings_data(season, provider_ids=True) if (league.tournament_id, league.season_id) == (17, 96668)
                else standings(source.payload))
        counters = {str(row['team_id']): Counter() for row in rows}
        for game in league_matches(league).filter(status='finished').select_related('home_team', 'away_team'):
            if not game.home_team or not game.away_team or game.home_score is None or game.away_score is None:
                continue
            ids = [str(game.home_team.sofascore_id), str(game.away_team.sofascore_id)]
            if any(team not in counters for team in ids):
                continue
            home, away = standings_score(game)
            for team, gf, ga in [(ids[0], home, away), (ids[1], away, home)]:
                counters[team].update(played=1, wins=int(gf > ga), draws=int(gf == ga), losses=int(gf < ga),
                                      goals_for=gf, goals_against=ga, points=3 if gf > ga else 1 if gf == ga else 0)
        differences = []
        for row in rows:
            counters[str(row['team_id'])]['points'] += row.get('points_adjustment', 0)
            fields = {key: dict(table=row[key], matches=counters[str(row['team_id'])][key])
                      for key in ('played', 'wins', 'draws', 'losses', 'goals_for', 'goals_against', 'points')
                      if row[key] != counters[str(row['team_id'])][key]}
            if fields:
                differences.append(dict(team_id=row['team_id'], fields=fields))
        records.append(dict(slug=league.slug, teams=len(rows), differences=differences,
                            source_deductions=[dict(team_id=row['team_id'], points_delta=row['points_adjustment'])
                                               for row in rows if row.get('points_adjustment')]))
    output = Path(__file__).resolve().parents[1] / 'data/statistics-standings-reconciliation.json'
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(seasons_checked=len(records), mismatches=[r for r in records if r['differences']])))


if __name__ == '__main__':
    audit()
