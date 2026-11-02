import base64
import json
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.catalog import models as c
from .importer import importar_pacote, normalize_browser_file
from .models import ApiCache
from .public_pages import PageBlocked
from .views import TrackedLeagueViewSet


def entry(url, body, encoding=None):
    text = body if isinstance(body, str) else json.dumps(body)
    if encoding == "base64":
        text = base64.b64encode(text.encode()).decode()
    return {"request": {"url": url, "headers": [{"name": "Cookie", "value": "PRIVATE"}]},
            "response": {"status": 200, "cookies": [{"value": "PRIVATE"}], "content": {"text": text, "encoding": encoding}}}


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
class BrowserImportTests(TestCase):
    def setUp(self):
        self.comp = c.Competition.objects.create(name="Premier League", sofascore_id=17)
        self.season = c.Season.objects.create(name="26/27", competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        self.teams = [c.Team.objects.create(name=name, sofascore_id=pk) for pk, name in ((1, "Home"), (2, "Away"))]
        ApiCache.objects.create(cache_key="standings:17:96668", kind="standings", fetched_at=timezone.now(), payload=[{"rows": [{"team": {"id": t.sofascore_id}} for t in self.teams]}])
        self.event = {"id": 16363904, "startTimestamp": int(timezone.now().timestamp()), "status": {"type": "finished"}, "season": {"id": 96668, "year": "26/27"},
                      "tournament": {"uniqueTournament": {"id": 17, "name": "Premier League"}}, "homeTeam": {"id": 1, "name": "Home"}, "awayTeam": {"id": 2, "name": "Away"}, "homeScore": {"current": 2}, "awayScore": {"current": 0}}
        self.stats = {"statistics": [{"period": "ALL", "groups": [{"groupName": "Shots", "statisticsItems": [{"key": "totalShotsOnGoal", "homeValue": 19, "awayValue": 12}]}]}]}

    def test_har_imports_responses_and_public_header_without_cookies_or_network_calls(self):
        html = '<script id="__NEXT_DATA__">' + json.dumps({"props": {"pageProps": {"event": self.event}}}) + '</script>'
        document = {"log": {"entries": [entry("https://www.sofascore.com/api/v1/event/16363904/statistics", self.stats, "base64"),
                                          entry("https://www.sofascore.com/football/match/home-away/abc", html),
                                          entry("https://ads.example/api/v1/event/16363904/statistics", {"private": True})]}}
        with patch("apps.sofascore.public_pages.requests.get") as get:
            result = importar_pacote(document)
            get.assert_not_called()
        self.assertEqual(result["importados"], 2)
        match = c.Match.objects.get(sofascore_id=16363904)
        self.assertEqual(match.home_shots, 19)
        payloads = list(ApiCache.objects.values_list("payload", flat=True))
        self.assertNotIn("PRIVATE", json.dumps(payloads))
        self.assertNotIn("private", json.dumps(payloads))

    def test_other_season_is_rejected_before_cache_write(self):
        foreign = {**self.event, "season": {"id": 1, "year": "25/26"}}
        result = importar_pacote({"log": {"entries": [entry("https://www.sofascore.com/api/v1/event/16363904", {"event": foreign}), entry("https://www.sofascore.com/api/v1/event/16363904/statistics", self.stats)]}})
        self.assertEqual(result["importados"], 0)
        self.assertFalse(ApiCache.objects.filter(cache_key__startswith="event:").exists())
        self.assertFalse(c.Match.objects.exists())

    def test_missing_bodies_and_malformed_packages_have_clear_errors(self):
        with self.assertRaisesMessage(ValueError, "conteúdo"):
            normalize_browser_file({"log": {"entries": []}})
        with self.assertRaises(ValueError):
            normalize_browser_file(["not an object"])


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=["backend.example"])
class ServerProbeTests(SimpleTestCase):
    def setUp(self):
        cache.delete("sofascore:connection-test-lock")
        self.addCleanup(cache.delete, "sofascore:connection-test-lock")

    def request(self, staff=True):
        request = APIRequestFactory().post("/api/sofascore/leagues/test-connection/", HTTP_HOST="backend.example")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=staff))
        return TrackedLeagueViewSet.as_view({"post": "test_connection"})(request)

    def test_staff_probe_reports_backend_and_source_block_without_writing_sporting_data(self):
        with patch("apps.sofascore.json_client.read", side_effect=PageBlocked("JSON do Sofascore: HTTP 403.")) as read:
            response = self.request()
        read.assert_called_once_with("/unique-tournament/17/season/96668/standings/total")
        self.assertEqual(response.data["backend_host"], "backend.example")
        self.assertEqual(response.data["source_http_status"], 403)
        self.assertFalse(response.data["accessible"])

    def test_probe_is_staff_only_and_repeated_tests_are_throttled(self):
        with patch("apps.sofascore.json_client.read", return_value={"standings": [{"rows": []}]}) as read:
            self.assertEqual(self.request(staff=False).status_code, 403)
            self.assertEqual(self.request().status_code, 200)
            self.assertEqual(self.request().status_code, 429)
        self.assertEqual(read.call_count, 1)
