from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog import models as c
from .catalog_sync import ProjectionDeferred, backfill, project_cache, season_years
from .models import ApiCache, CatalogImportState, TrackedLeague
from .views import TrackedLeagueViewSet
from rest_framework.test import APIRequestFactory, force_authenticate
from types import SimpleNamespace

COMP = {"id": 17, "name": "Premier League", "category": {"name": "England"}}
HOME = {"id": 1, "name": "Home FC", "country": {"name": "England"}, "shortName": "HFC"}
AWAY = {"id": 2, "name": "Away FC", "country": {"name": "England"}}
SEASON = {"id": 96668, "year": "26/27"}
EVENT = {"id": 50, "startTimestamp": 1793487600, "status": {"type": "finished"},
         "tournament": {"uniqueTournament": COMP}, "season": SEASON,
         "homeTeam": HOME, "awayTeam": AWAY, "homeScore": {"current": 2}, "awayScore": {"current": 1}}
PLAYER = {"id": 100, "name": "A Player", "position": "F", "country": {"name": "Brazil"}}


class CatalogProjectionTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(tournament_id=17, season_id=96668, season_label="26/27", name="Premier League", country="England", slug="pl-2627")

    def cache(self, key, payload, *, project=True):
        row, _ = ApiCache.objects.update_or_create(cache_key=key, defaults={"kind": "test", "payload": payload, "fetched_at": timezone.now()})
        if project:
            project_cache(row)
        return row

    def test_event_populates_relations_and_second_pass_does_not_duplicate(self):
        row = self.cache("event:50", EVENT)
        match = c.Match.objects.get(sofascore_id=50)
        self.assertEqual(match.competition.sofascore_id, 17)
        self.assertEqual(match.season.year_start, 2026)
        self.assertEqual(match.season.year_end, 2027)
        self.assertEqual(match.home_team.sofascore_id, 1)
        self.assertEqual(match.home_score, 2)
        self.assertEqual(c.TeamSeason.objects.count(), 2)
        self.assertEqual(c.CompetitionSeason.objects.count(), 1)
        self.assertEqual(project_cache(row), {})
        project_cache(row, force=True)
        self.assertEqual(c.Match.objects.count(), 1)
        self.assertEqual(c.Team.objects.count(), 2)
        self.assertEqual(c.Season.objects.count(), 1)

    def test_corrected_final_score_updates_existing_match(self):
        self.cache("event:50", EVENT)
        raw = deepcopy(EVENT)
        raw["homeScore"]["current"] = 3
        self.cache("event:50", raw)
        self.assertEqual(c.Match.objects.get().home_score, 3)
        self.assertEqual(c.Match.objects.count(), 1)

    def test_historical_season_labels_are_not_assigned_to_the_future(self):
        self.assertEqual(season_years("53/54"), (1953, 1954))
        self.assertEqual(season_years("1888/89"), (1888, 1889))
        self.assertEqual(season_years("26/27"), (2026, 2027))

    def test_partial_team_does_not_clear_manual_image_or_rich_profile(self):
        richer = {**HOME, "venue": {"name": "Home Stadium"}}
        self.cache("team:1", richer)
        c.Team.objects.filter(sofascore_id=1).update(logo="teams/manual.png")
        self.cache("team:1", {"id": 1, "name": "Home FC"})
        team = c.Team.objects.get()
        self.assertEqual(team.stadium, "Home Stadium")
        self.assertEqual(team.short_name, "HFC")
        self.assertEqual(team.logo.name, "teams/manual.png")

    def test_legacy_competition_and_season_are_adopted_without_duplicates(self):
        comp = c.Competition.objects.create(name="Premier League", country="England")
        season = c.Season.objects.create(name="26/27", competition=comp, year_start=2026, year_end=2027)
        self.cache("event:50", EVENT)
        self.assertEqual(c.Match.objects.get().competition_id, comp.pk)
        self.assertEqual(c.Match.objects.get().season_id, season.pk)
        self.assertEqual(c.Competition.objects.count(), 1)

    def test_equal_competition_names_from_other_countries_remain_separate(self):
        self.cache("event:50", EVENT)
        raw = deepcopy(EVENT)
        raw["id"] = 51
        raw["tournament"]["uniqueTournament"] = {"id": 18, "name": "Premier League", "category": {"name": "Other Country"}}
        raw["season"] = {"id": 90, "year": "2026"}
        self.cache("event:51", raw)
        self.assertEqual(c.Competition.objects.count(), 2)
        self.assertNotEqual(c.Match.objects.get(sofascore_id=50).competition_id, c.Match.objects.get(sofascore_id=51).competition_id)

    def test_stats_map_zero_percent_and_periods_without_resetting_missing_values(self):
        self.cache("event:50", EVENT)
        data = [{"period": "ALL", "groups": [{"statisticsItems": [
            {"key": "ballPossession", "home": "60%", "away": "40%"},
            {"key": "totalShotsOnGoal", "homeValue": 0, "awayValue": 8},
            {"key": "passes", "homeValue": 100, "awayValue": 200},
            {"key": "accuratePasses", "homeValue": 80, "awayValue": 150},
            {"key": "unknownMetric", "homeValue": 7, "awayValue": 2},
        ]}]}, {"period": "1ST", "groups": []}]
        self.cache("event-stats:50", data)
        match = c.Match.objects.get()
        self.assertEqual(match.home_possession, 60)
        self.assertEqual(match.home_shots, 0)
        self.assertEqual(match.away_shots, 8)
        self.assertEqual(match.home_pass_accuracy, 80)
        self.assertEqual(match.stats_first_half["period"], "1ST")
        self.assertTrue(match.source_coverage["statistics"])
        self.assertIn("unknownMetric", str(match.stats_total))
        self.cache("event-stats:50", [{"period": "ALL", "groups": []}])
        match.refresh_from_db()
        self.assertEqual(match.away_shots, 8)

    def test_roster_sets_current_team_without_inventing_historical_membership(self):
        self.cache("event:50", EVENT)
        self.cache("team-players:1", [{"player": PLAYER}])
        self.assertEqual(c.Player.objects.get().team.sofascore_id, 1)
        self.assertEqual(c.PlayerSeason.objects.count(), 0)

    def test_lineup_creates_player_stats_and_historical_membership(self):
        self.cache("event:50", EVENT)
        self.cache("team-players:2", [{"player": PLAYER}])
        data = {"home": {"formation": "4-3-3", "players": [{"player": PLAYER, "jerseyNumber": "9", "statistics": {"minutesPlayed": 90, "rating": 7.7, "goals": 2, "extraMetric": 33}}]}}
        row = self.cache("event-lineups:50", data)
        project_cache(row, force=True)
        stat = c.PlayerMatchStat.objects.get()
        self.assertEqual(stat.goals, 2)
        self.assertEqual(stat.extra_stats["extraMetric"], 33)
        self.assertEqual(c.Player.objects.get().team.sofascore_id, 2)
        self.assertEqual(c.PlayerSeason.objects.get().team.sofascore_id, 1)
        self.assertEqual(c.Match.objects.get().home_formation, "4-3-3")

    def test_incidents_ignore_periods_map_second_yellow_and_do_not_duplicate_on_reorder(self):
        self.cache("event:50", EVENT)
        data = [{"incidentType": "goal", "time": 30, "isHome": True, "player": PLAYER},
                {"id": 12, "incidentType": "card", "incidentClass": "yellowRed", "time": 80, "isHome": False, "player": PLAYER}]
        self.cache("event-incidents:50", data)
        self.cache("event-incidents:50", [{"incidentType": "period", "time": 90}] + list(reversed(data)))
        self.assertEqual(c.MatchEvent.objects.count(), 2)
        self.assertEqual(c.MatchEvent.objects.get(source_key="sofascore:50:incident:12").type, "red_card")

    def test_transfer_is_not_duplicated_between_team_and_player_pages(self):
        raw = {"id": 11, "player": PLAYER, "transferFrom": HOME, "transferTo": AWAY, "transferDateTimestamp": 1780000000}
        self.cache("team-transfers:1", {"transfersIn": [raw], "transfersOut": []})
        self.cache("player-transfers:100", [raw])
        self.assertEqual(c.PlayerTransfer.objects.count(), 1)
        self.assertIsNotNone(c.PlayerTransfer.objects.get().transfer_date)

    def test_correction_removes_source_owned_incident_but_keeps_manual_event(self):
        self.cache("event:50", EVENT)
        self.cache("event-incidents:50", [{"id": 8, "incidentType": "goal", "time": 40, "isHome": True, "player": PLAYER}])
        c.MatchEvent.objects.create(match=c.Match.objects.get(), type="yellow_card", minute=10, team="home", player_name="Manual")
        self.cache("event-incidents:50", [])
        self.assertEqual(c.MatchEvent.objects.count(), 1)
        self.assertEqual(c.MatchEvent.objects.get().player_name, "Manual")

    def test_deferred_dependency_is_retried_when_header_arrives(self):
        row = self.cache("event-incidents:50", [], project=False)
        with self.assertRaises(ProjectionDeferred):
            project_cache(row)
        self.assertFalse(CatalogImportState.objects.filter(cache=row).exists())
        self.cache("event:50", EVENT)
        project_cache(row)
        self.assertTrue(CatalogImportState.objects.filter(cache=row).exists())

    def test_mismatched_season_rolls_back_instead_of_reassigning_records(self):
        self.cache("event:50", EVENT)
        raw = deepcopy(EVENT)
        raw["tournament"]["uniqueTournament"] = {"id": 9, "name": "Other League"}
        row = self.cache("event:50", raw, project=False)
        with self.assertRaises(ValueError):
            project_cache(row)
        self.assertFalse(c.Competition.objects.filter(sofascore_id=9).exists())
        self.assertEqual(c.Match.objects.get().competition.sofascore_id, 17)

    def test_backfill_handles_dependencies_and_repeated_runs_without_network(self):
        self.cache("event-lineups:50", {"home": {"players": [{"player": PLAYER}]}}, project=False)
        self.cache("fixtures:17:96668", [EVENT], project=False)
        with patch("apps.sofascore.public_pages.requests.get", side_effect=AssertionError("No HTTP allowed")):
            first = backfill()
            second = backfill()
        self.assertFalse(first["failures"])
        self.assertFalse(second["failures"])
        self.assertEqual(c.Match.objects.count(), 1)
        self.assertEqual(c.PlayerMatchStat.objects.count(), 1)
        self.assertFalse(second["counts"])

    def test_status_shows_catalog_counts_and_admin_link(self):
        self.cache("event:50", EVENT)
        request = APIRequestFactory().get("/")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=True))
        response = TrackedLeagueViewSet.as_view({"get": "status"})(request)
        self.assertEqual(response.status_code, 200)
        info = response.data["leagues"][0]["catalog"]
        self.assertEqual(info["teams"], 2)
        self.assertEqual(info["matches"], 1)
        self.assertIn("/admin/catalog/season/", info["admin_url"])
