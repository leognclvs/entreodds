import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from . import client, public_pages as pages
from .models import ApiCache, SyncRun, TrackedLeague
from .serializers import TrackedLeagueSerializer
from .sync import Collector, enqueue, process_next, schedule_due
from .views import FixtureDetailView, TrackedLeagueViewSet

URL = "https://www.sofascore.com/football/tournament/brazil/brasileirao-serie-a/325"
TEAM = {"id": 5981, "slug": "flamengo", "name": "Flamengo"}
TOURNAMENT = {"id": 325, "slug": "brasileirao-serie-a", "name": "Brasileirão", "category": {"slug": "brazil", "name": "Brazil"}}


def html(props):
    return '<html><script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": props}}) + '</script></html>'


class PublicPagesTests(TestCase):
    def setUp(self):
        pages._last_request = 0

    def test_api_external_and_non_page_urls_are_rejected_before_network(self):
        with patch.object(pages.requests, "get") as get:
            for url in (
                "https://api.sofascore.com/api/v1/event/1",
                "https://www.sofascore.com/api/v1/event/1",
                "https://img.sofascore.com/api/v1/team/1/image",
                "https://example.com/football/team/x/1",
                "https://www.sofascore.com/_next/data/anything.json",
                "http://www.sofascore.com/football/team/x/1",
                "https://www.sofascore.com:abc/football/team/x/1",
            ):
                with self.subTest(url=url), self.assertRaises(pages.Unavailable):
                    pages.read_page(url)
            get.assert_not_called()

    def test_public_html_retains_full_props_and_discovers_sources(self):
        props = {"uniqueTournament": TOURNAMENT, "seasons": [{"id": 1}], "extraUnknownData": {"value": 9}, "_sentryBaggage": "trace"}
        response = SimpleNamespace(status_code=200, headers={"content-type": "text/html"}, text=html(props))
        with patch.object(pages.requests, "get", return_value=response) as get:
            page = pages.read_page(URL)
            self.assertEqual(page["props"]["extraUnknownData"], {"value": 9})
            self.assertNotIn("_sentryBaggage", page["props"])
            self.assertEqual(pages.lookup_url("tournament", 325), URL)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            pages.read_page(URL)
            self.assertEqual(get.call_count, 1)

    def test_http_challenge_or_redirect_is_not_followed(self):
        for code in (301, 403, 429):
            ApiCache.objects.filter(kind="block").delete()  # cada volta simula um bloqueio novo
            with patch.object(pages.requests, "get", return_value=SimpleNamespace(status_code=code)) as get:
                with self.assertRaises(pages.Unavailable):
                    pages.read_page(URL)
                get.assert_called_once()
        self.assertFalse(ApiCache.objects.filter(kind="page").exists())

    def test_old_season_never_receives_current_season_data(self):
        with patch.object(pages, "lookup_url", return_value=URL), patch.object(pages, "read_page", return_value={"props": {"uniqueTournament": TOURNAMENT, "info": {"season": {"id": 2026}}}}):
            with self.assertRaisesMessage(pages.Unavailable, "temporada"):
                pages.tournament_page(325, 2025)

    def test_historical_event_identity_must_match(self):
        with patch.object(pages, "lookup_url", return_value=URL), patch.object(pages, "read_page", return_value={"props": {"event": {"id": 99}}}):
            with self.assertRaises(pages.Unavailable):
                pages.event_page(12)

    def test_image_api_is_disabled(self):
        with patch.object(pages.requests, "get") as get:
            with self.assertRaises(pages.Unavailable):
                client.fetch_image("/team/1/image")
            get.assert_not_called()

    def test_missing_optional_resource_raises_instead_of_caching_empty_success(self):
        with patch.object(pages, "read_resource", side_effect=pages.Unavailable("Ausente no HTML")):
            with self.assertRaises(pages.Unavailable):
                client.load_event_statistics(12)


class QueueTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(tournament_id=325, season_id=2026, slug="br-2026", source_url=URL)

    def test_queue_deduplicates_and_only_schedules_enabled_leagues(self):
        first = enqueue(self.league)
        self.assertEqual(enqueue(self.league).pk, first.pk)
        schedule_due()
        self.assertEqual(SyncRun.objects.count(), 1)
        SyncRun.objects.all().delete()
        self.league.sync_enabled = False
        self.league.save()
        schedule_due()
        self.assertFalse(SyncRun.objects.exists())

    def test_crashed_job_is_recoverable(self):
        run = enqueue(self.league)
        run.status = "running"
        run.heartbeat_at = timezone.now() - timedelta(hours=1)
        run.save()
        schedule_due()
        run.refresh_from_db()
        self.assertEqual(run.status, "failed")
        self.assertEqual(SyncRun.objects.filter(status="pending").count(), 1)

    def test_unavailable_does_not_overwrite_last_good_cache(self):
        ApiCache.objects.create(cache_key="event-stats:1", kind="event", payload=[{"good": True}], fetched_at=timezone.now())
        c = Collector(enqueue(self.league))
        def missing():
            raise pages.Unavailable("Só via JavaScript")
        c.resource("estatisticas", "event-stats:1", missing, "event")
        self.assertEqual(ApiCache.objects.get(cache_key="event-stats:1").payload, [{"good": True}])
        self.assertEqual(c.coverage["estatisticas"]["unavailable"], 1)

    def test_finished_game_refreshes_prematch_cache_and_rechecks_after_24h(self):
        ev = {"id": 12, "status": {"type": "finished"}}
        ApiCache.objects.create(cache_key="event:12", kind="event", payload={"id": 12, "status": {"type": "notstarted"}}, fetched_at=timezone.now())
        league_page = {"props": {"standings": []}}
        event_page = {"props": {"event": ev, "incidents": [{"incidentType": "period", "text": "FT"}]}}
        with patch.object(pages, "tournament_page", return_value=league_page), patch.object(pages, "discover_events", return_value=[ev]), patch.object(pages, "event_page", return_value=event_page), patch.object(client, "load_event", return_value=ev) as load:
            enqueue(self.league)
            process_next()
            self.assertEqual(ApiCache.objects.get(cache_key="event:12").payload["status"]["type"], "finished")
            marker = ApiCache.objects.get(cache_key="postmatch:12")
            self.assertFalse(marker.payload["complete"])
            marker.payload["first_seen"] = (timezone.now() - timedelta(hours=25)).isoformat()
            marker.save()
            enqueue(self.league)
            process_next()
            marker.refresh_from_db()
            self.assertTrue(marker.payload["complete"])
            self.assertEqual(load.call_count, 2)
            last = SyncRun.objects.latest("pk")
            self.assertEqual(last.status, "partial")
            self.assertEqual(last.coverage["estatisticas"]["unavailable"], 1)
            self.assertFalse(ApiCache.objects.filter(cache_key="event-stats:12").exists())
            enqueue(self.league)
            process_next()
            self.assertEqual(load.call_count, 2)

    def test_failed_source_is_reported_and_next_sync_is_scheduled(self):
        run = enqueue(self.league)
        with patch.object(pages, "tournament_page", side_effect=pages.Unavailable("Temporada indisponível")):
            process_next()
        run.refresh_from_db()
        self.league.refresh_from_db()
        self.assertEqual(run.status, "failed")
        self.assertIn("indisponível", run.error)
        self.assertIsNotNone(self.league.next_sync_at)

    def test_blocked_request_stops_job_instead_of_continuing_all_resources(self):
        run = enqueue(self.league)
        with patch.object(pages, "tournament_page", return_value={"props": {"standings": []}}), patch.object(pages, "discover_events", side_effect=pages.PageBlocked("HTTP 429")), patch.object(client, "load_team") as team:
            process_next()
            team.assert_not_called()
        run.refresh_from_db()
        self.assertIn("429", run.error)

    def test_multiple_seasons_can_be_created_from_the_public_page(self):
        view = TrackedLeagueViewSet.as_view({"post": "create"})
        factory = APIRequestFactory()
        props = {"uniqueTournament": TOURNAMENT, "seasons": [{"id": 2025, "year": "2025"}, {"id": 2024, "year": "2024"}]}
        with patch.object(pages, "read_page", return_value={"props": props}):
            for year in (2025, 2024):
                req = factory.post("/", {"tournament_id": 325, "season_id": year, "source_url": URL}, format="json")
                force_authenticate(req, user=SimpleNamespace(is_authenticated=True, is_staff=True))
                response = view(req)
                self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(TrackedLeague.objects.count(), 3)
        self.assertEqual(SyncRun.objects.count(), 2)

    @override_settings(SOFASCORE_OFFLINE=True)
    def test_match_header_remains_available_without_optional_stats(self):
        ApiCache.objects.create(cache_key="event:12", kind="event", payload={"id": 12, "homeTeam": {"id": 1}, "awayTeam": {"id": 2}}, fetched_at=timezone.now())
        response = FixtureDetailView.as_view()(APIRequestFactory().get("/"), rid=12)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["coverage"]["stats"], "unavailable")
        self.assertTrue(response.data["stale"])

    def test_serializer_validates_source_and_interval(self):
        for attrs in ({"source_url": "https://example.com"}, {"sync_interval_minutes": 1}, {"season_id": 2025}):
            serializer = TrackedLeagueSerializer(self.league, data=attrs, partial=True)
            self.assertFalse(serializer.is_valid())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_refresh_is_staff_only_and_returns_durable_job(self):
        view = TrackedLeagueViewSet.as_view({"post": "refresh"})
        factory = APIRequestFactory()
        req = factory.post("/")
        force_authenticate(req, user=SimpleNamespace(is_authenticated=True, is_staff=False))
        self.assertEqual(view(req, slug=self.league.slug).status_code, 403)
        req = factory.post("/")
        force_authenticate(req, user=SimpleNamespace(is_authenticated=True, is_staff=True))
        response = view(req, slug=self.league.slug)
        self.assertEqual(response.status_code, 202)
        self.assertTrue(SyncRun.objects.filter(pk=response.data["run_id"]).exists())
