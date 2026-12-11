from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from . import models as c
from .metrics import aggregate, metric, periods
from apps.sofascore.models import ApiCache


class MetricsTests(SimpleTestCase):
    def test_means_exclude_missing_values_and_keep_explicit_zero(self):
        result = aggregate([[metric("totalPass", 10)], [], [metric("totalPass", 0)]])
        self.assertEqual(result[0]["average"], 5)
        self.assertEqual(result[0]["samples"], 2)

    def test_ratings_and_percentages_are_never_summed(self):
        result = {m["key"]: m for m in aggregate([[metric("avgRating", 7), metric("wonTacklePercent", 80)], [metric("avgRating", 9), metric("wonTacklePercent", 60)]])}
        self.assertIsNone(result["avgRating"]["total"])
        self.assertEqual(result["avgRating"]["average"], 8)
        self.assertEqual(result["wonTacklePercent"]["average"], 70)
        self.assertIsNone(result["wonTacklePercent"]["total"])


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),), SECURE_SSL_REDIRECT=False)
class ProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.comp = c.Competition.objects.create(name="Premier League", sofascore_id=17)
        self.season = c.Season.objects.create(name="26/27", competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        self.home = c.Team.objects.create(name="Home", sofascore_id=1)
        self.away = c.Team.objects.create(name="Away", sofascore_id=2)
        self.player = c.Player.objects.create(name="Player", team=self.home, sofascore_id=101)
        c.PlayerSeason.objects.create(player=self.player, team=self.home, season=self.season)
        c.TeamSeason.objects.create(team=self.home, season=self.season, competition=self.comp)
        self.match = c.Match.objects.create(competition=self.comp, season=self.season, home_team=self.home, away_team=self.away, date=timezone.now(), status="finished", home_score=2, away_score=1, referee_name="Referee", sofascore_id=111)
        ApiCache.objects.create(cache_key="event-stats:111", kind="event", fetched_at=timezone.now(), payload=[{"period": "ALL", "groups": [{"groupName": "Defending", "statisticsItems": [{"key": "yellowCards", "homeValue": 2, "awayValue": 3}, {"key": "unmappedMetric", "name": "New metric", "homeValue": 4, "awayValue": 5}]}]}])

    def test_readable_slug_resolves_and_is_reported_as_canonical(self):
        twin = c.Player.objects.create(name="Player", team=self.away, sofascore_id=102)  # nome repetido
        ok = self.client.get("/api/catalog/profiles/teams/home/")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["entity"]["slug"], "home")
        self.assertEqual({p["slug"] for p in ok.data["squad"]}, {"player-101"})
        by_slug = self.client.get("/api/catalog/profiles/players/player-102/")
        self.assertEqual(by_slug.data["entity"]["id"], str(twin.pk))
        self.assertEqual(self.client.get("/api/catalog/profiles/players/player-101/").data["entity"]["team_route"], "home")
        self.assertEqual(self.client.get("/api/catalog/profiles/teams/nao-existe/").status_code, 404)

    def test_player_uuid_and_provider_id_resolve_to_same_profile(self):
        c.PlayerMatchStat.objects.create(player=self.player, match=self.match, player_name=self.player.name, team="home", minutes_played=90, extra_stats={"minutesPlayed": 90, "totalPass": 20, "newProviderMetric": 3}, source_key="sofascore:111:player:101")
        for identifier in (str(self.player.pk), "101"):
            response = self.client.get(f"/api/catalog/profiles/players/{identifier}/")
            self.assertEqual(response.status_code, 200)
            metrics = {m["key"]: m for m in response.data["groups"][0]["metrics"]}
            self.assertEqual(metrics["totalPass"]["average"], 20)
            self.assertEqual(metrics["newProviderMetric"]["average"], 3)
            self.assertEqual((metrics["goals"]["samples"], metrics["goals"]["total"]), (1, 0.0))   # contagem validada ausente em linha com estatísticas = 0 (CALCULOS 9.10)
            self.assertNotIn("rating", metrics)                                                    # nota ausente continua "sem dado"

    def test_squad_member_without_match_statistics_has_empty_metrics(self):
        response = self.client.get("/api/catalog/profiles/players/101/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["groups"][0]["matches"], 0)
        self.assertEqual(response.data["groups"][0]["metrics"], [])

    def test_referee_summary_uses_combined_cards_and_only_finished_games(self):
        response = self.client.get("/api/catalog/profiles/referees/Referee/")
        self.assertEqual(response.status_code, 200)
        metrics = {m["key"]: m for m in response.data["groups"][0]["metrics"]}
        self.assertEqual(metrics["yellowCards"]["average"], 5)
        self.assertEqual(metrics["home_wins"]["total"], 1)
        self.assertNotIn("redCards", metrics)

    def test_all_period_metrics_survive_even_without_catalog_column(self):
        result = periods(self.match)
        self.assertEqual(result[0]["groups"][0]["items"][1]["key"], "unmappedMetric")
        self.assertEqual(result[0]["groups"][0]["items"][1]["home_value"], 4)

    def test_invalid_filter_returns_400_and_never_blends_other_season(self):
        self.assertEqual(self.client.get("/api/catalog/profiles/players/101/?season=bad").status_code, 400)
        response = self.client.get(f"/api/catalog/profiles/players/101/?season=00000000-0000-0000-0000-000000000001")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["groups"], [])
