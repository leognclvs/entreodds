"""Read-only audit of the configured catalog and its public application routes."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

from django.test import override_settings
from rest_framework.test import APIClient
from apps.catalog import models as c
from apps.sofascore.models import ApiCache, TrackedLeague
from apps.catalog.premier_league import standings_data

assert list(c.Competition.objects.values_list("sofascore_id", flat=True)) == [17]
assert list(c.Season.objects.values_list("sofascore_id", flat=True)) == [96668]
teams = list(c.Team.objects.all())
matches = list(c.Match.objects.select_related("home_team", "away_team"))
assert len(teams) == 20 and len(matches) == 380
assert len({(m.home_team_id, m.away_team_id) for m in matches}) == 380
for team in teams:
    assert sum(m.home_team_id == team.pk for m in matches) == 19
    assert sum(m.away_team_id == team.pk for m in matches) == 19
    assert team.logo and team.logo.storage.exists(team.logo.name)
assert not c.PlayerTransfer.objects.exists()
assert c.Player.objects.exclude(team__in=teams).count() == 0
assert c.TeamSeason.objects.count() == 20
assert c.PlayerSeason.objects.count() == c.Player.objects.count()
assert c.Competition.objects.get().logo
for page in ApiCache.objects.filter(kind="page").values_list("payload", flat=True):
    assert not {"transfers", "lastYearSummary", "teamTransfers", "uniqueTournamentWinners"}.intersection(page.get("props", {}))

league = TrackedLeague.objects.get(tournament_id=17, season_id=96668)
client = APIClient()
with override_settings(ALLOWED_HOSTS=["testserver"], SOFASCORE_OFFLINE=True, SECURE_SSL_REDIRECT=False):
    fixtures = client.get(f"/api/sofascore/leagues/{league.slug}/fixtures/")
    assert fixtures.status_code == 200, fixtures.status_code
    assert len(fixtures.data["data"]) == 380
    standings = client.get(f"/api/sofascore/leagues/{league.slug}/standings/")
    assert standings.status_code == 200 and len(standings.data["data"]) == 20
    finished = next(m for m in matches if m.status == "finished" and not m.sofascore_id)
    future = next(m for m in matches if m.status == "scheduled" and not m.sofascore_id)
    for match in (finished, future):
        response = client.get(f"/api/sofascore/fixtures/{match.pk}/")
        assert response.status_code == 200, response.data
    response = client.get(f"/api/sofascore/teams/{teams[0].sofascore_id}/")
    assert response.status_code == 200, response.data
    assert len(response.data["data"]["matches"]) == 38, len(response.data["data"]["matches"])
    response = client.get(f"/api/sofascore/fixtures/{future.pk}/head-to-head/")
    assert response.status_code == 200, response.data

print({"competitions": 1, "seasons": 1, "teams": 20, "players": c.Player.objects.count(), "matches": 380,
       "finished": sum(m.status == "finished" for m in matches), "scheduled": sum(m.status == "scheduled" for m in matches),
       "logos": 21, "transfers": 0, "public_routes": "OK"})
print("Top 5:", [(r["team_name"], r["points"], r["played"]) for r in standings_data(c.Season.objects.get())[:5]])
