from types import SimpleNamespace
from unittest.mock import patch
from django.test import TestCase, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate
from apps.catalog.models import Competition, Season, Team
from .models import ApiCache, SyncRun, TrackedLeague
from .scope import allows, team_ids
from .sync import Collector, process_next
from .views import TrackedLeagueViewSet


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),), SOFASCORE_JSON_ENABLED=True)
class AdminRegistrationTests(TestCase):
    def test_staff_selection_authorizes_only_selected_pair_and_queue_accepts_it(self):
        meta = {"tournament_id": 325, "name": "Campeonato Brasileiro Série A", "country": "Brazil", "logo": "", "seasons": [{"id": 87678, "name": "2026", "year": "2026"}, {"id": 72034, "year": "2025"}]}
        request = APIRequestFactory().post("/", {"tournament_id": 325, "season_id": 87678, "source_url": "https://www.sofascore.com/pt/football/tournament/brazil/brasileirao-serie-a/325", "slug": "serie-a"}, format="json")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=True))
        with patch("apps.sofascore.client.tournament_meta", return_value=meta):
            response = TrackedLeagueViewSet.as_view({"post": "create"})(request)
        self.assertEqual(response.status_code, 201, response.data)
        league = TrackedLeague.objects.get(tournament_id=325)
        self.assertTrue(allows(325, 87678))
        self.assertFalse(allows(325, 72034))
        self.assertFalse(allows(999, 1))
        self.assertEqual(SyncRun.objects.get().league, league)
        self.assertFalse(Competition.objects.exists())
        self.assertFalse(Season.objects.exists())
        self.assertFalse(Team.objects.exists())
        with patch.object(Collector, "collect", autospec=True) as collect:
            self.assertTrue(process_next())
        collect.assert_called_once()
        self.assertEqual(SyncRun.objects.get().status, "success")

    def test_participants_fallback_is_computed_per_selected_league(self):
        from django.utils import timezone
        TrackedLeague.objects.create(tournament_id=325, season_id=87678, name="Brazil", slug="brazil")
        ApiCache.objects.create(cache_key="standings:17:96668", kind="standings", fetched_at=timezone.now(), payload=[{"rows": [{"team": {"id": 1}}]}])
        ApiCache.objects.create(cache_key="fixtures:325:87678", kind="fixtures", fetched_at=timezone.now(), payload=[{"season": {"id": 87678}, "tournament": {"uniqueTournament": {"id": 325}}, "homeTeam": {"id": 2}, "awayTeam": {"id": 3}}])
        self.assertEqual(team_ids(), {1, 2, 3})
        self.assertEqual(team_ids(325, 87678), {2, 3})

    def test_json_collector_uses_selected_league_before_network(self):
        league = TrackedLeague.objects.create(tournament_id=325, season_id=87678, name="Brazil", slug="brazil")
        collector = Collector(SyncRun.objects.create(league=league))
        from .public_pages import PageBlocked
        with patch("apps.sofascore.client.load_standings", side_effect=PageBlocked("HTTP 403")) as get:
            with self.assertRaises(PageBlocked):
                collector.collect_json()
        get.assert_called_once_with(325, 87678)
