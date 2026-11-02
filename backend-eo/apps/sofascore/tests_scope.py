from io import StringIO
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from apps.catalog import models as c
from .catalog_sync import project_cache
from .models import ApiCache, TrackedLeague
from .scope import restrict_page


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
class ScopeTests(TestCase):
    def test_stored_profile_has_no_unrelated_history(self):
        cleaned = restrict_page({"url": "profile", "props": {"player": {"id": 101}, "transfers": [{"team": 999}], "lastYearSummary": {}, "seasons": [{"id": 96668}, {"id": 1}], "uniqueTournamentWinners": [{"id": 1}]}, "links": ["other league"]})
        self.assertEqual(cleaned["props"], {"player": {"id": 101}, "seasons": [{"id": 96668}]})
        self.assertEqual(cleaned["links"], [])

    def setUp(self):
        self.comp = c.Competition.objects.create(name="Premier League", sofascore_id=17, country="England")
        self.season = c.Season.objects.create(name="26/27", competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        self.teams = [c.Team.objects.create(name=f"Team {i}", sofascore_id=i, country="England") for i in range(1, 21)]
        ApiCache.objects.create(cache_key="standings:17:96668", kind="standings", payload=[{"rows": [{"team": {"id": t.sofascore_id, "name": t.name}} for t in self.teams]}], fetched_at=timezone.now())
        self.player = c.Player.objects.create(name="Current player", sofascore_id=101, team=self.teams[0])
        ApiCache.objects.create(cache_key="page:roster", kind="page", payload={"props": {"teamDetails": {"id": 1, "name": "Team 1"}, "players": {"players": [{"player": {"id": 101, "name": "Current player"}}]}}}, fetched_at=timezone.now())
        TrackedLeague.objects.create(tournament_id=17, season_id=96668, name="Premier League", season_label="26/27", slug="premier-league-2627")

    def test_cleanup_keeps_only_requested_entities_and_cannot_be_reversed_by_old_transfer_cache(self):
        other = c.Team.objects.create(name="Other club", sofascore_id=999)
        outside_player = c.Player.objects.create(name="Other player", sofascore_id=999, team=other)
        other_comp = c.Competition.objects.create(name="Other championship", sofascore_id=325)
        other_season = c.Season.objects.create(name="2025", competition=other_comp, sofascore_id=72034, year_start=2025, year_end=2025)
        c.Match.objects.create(competition=other_comp, season=other_season, home_team=other, date=timezone.now())
        c.PlayerTransfer.objects.create(player=self.player, from_team=other, to_team=self.teams[0])
        row = ApiCache.objects.create(cache_key="player-transfers:101", kind="player", payload=[{"id": 99, "player": {"id": 101, "name": "Current player"}, "transferFrom": {"id": 999, "name": "Other club"}, "transferTo": {"id": 1, "name": "Team 1"}}], fetched_at=timezone.now())
        project_cache(row)
        self.assertEqual(c.Team.objects.count(), 21)
        call_command("restrict_premier_league", apply=True, stdout=StringIO())
        self.assertEqual(c.Team.objects.count(), 20)
        self.assertEqual(c.Competition.objects.count(), 1)
        self.assertEqual(c.Season.objects.count(), 1)
        self.assertFalse(c.Player.objects.filter(pk=outside_player.pk).exists())
        self.assertTrue(c.Player.objects.filter(pk=self.player.pk).exists())
        self.assertFalse(c.PlayerTransfer.objects.exists())
        self.assertFalse(ApiCache.objects.filter(pk=row.pk).exists())

    def test_projection_never_creates_other_competitions_or_teams(self):
        for key, data in (("team:999", {"id": 999, "name": "Outside FC"}),
                          ("event:999", {"id": 999, "startTimestamp": 1793487600, "tournament": {"uniqueTournament": {"id": 325, "name": "Other league"}}, "season": {"id": 87678, "year": "2026"}, "homeTeam": {"id": 999, "name": "Outside FC"}})):
            row = ApiCache.objects.create(cache_key=key, kind="test", payload=data, fetched_at=timezone.now())
            project_cache(row)
        self.assertFalse(c.Team.objects.filter(sofascore_id=999).exists())
        self.assertFalse(c.Competition.objects.filter(sofascore_id=325).exists())
        self.assertFalse(c.Match.objects.exists())
