"""Set formats from stored competition structures; --apply saves a backup first."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from django.db import transaction
from apps.catalog import models as c
from apps.sofascore.formats import observed_format
from apps.sofascore.models import TrackedLeague


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    changes = []
    for league in TrackedLeague.objects.filter(is_active=True):
        season = c.Season.objects.filter(sofascore_id=league.season_id).select_related('competition').first()
        if not season or season.format:
            continue  # Preserve explicit season regulations.
        kind = observed_format(league.tournament_id, league.season_id)
        if kind and kind != season.competition.format:
            changes.append(dict(slug=league.slug, season=str(season.pk), competition=str(season.competition_id), previous_season=season.format, previous_competition=season.competition.format, observed=kind))
    args.output.write_text(json.dumps(changes, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(changes, ensure_ascii=True), flush=True)
    if args.apply:
        with transaction.atomic():
            for change in changes:
                c.Season.objects.filter(pk=change['season'], format__isnull=True).update(format=change['observed'])
                c.Competition.objects.filter(pk=change['competition']).update(format=change['observed'])
