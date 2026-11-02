import json
from types import SimpleNamespace
from unittest.mock import patch
from django.test import TestCase, override_settings
from apps.catalog.models import Competition, Season, Team
from .models import ApiCache
from . import public_pages as pages, client

URL = "https://www.sofascore.com/pt/football/tournament/brazil/brasileirao-serie-a/325"


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
class MetadataLookupTests(TestCase):
    def test_railway_redirect_to_canonical_page_is_followed_without_catalog_writes(self):
        props = {"uniqueTournament": {"id": 325, "name": "Brasileirão"}, "seasons": [{"id": 87678, "year": "2026"}]}
        response = SimpleNamespace(status_code=200, headers={"content-type": "text/html"}, text='<script id="__NEXT_DATA__">' + json.dumps({"props": {"pageProps": props}}) + '</script>')
        location = "/pt/football/tournament/brazil/brasileirao-betano/325"
        with patch.object(pages.requests, "get", side_effect=[SimpleNamespace(status_code=302, headers={"location": location}), response]) as get, patch.object(pages.time, "sleep"):
            page = pages.read_page(URL, metadata_only=True)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.args[0], "https://www.sofascore.com" + location)
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        self.assertEqual(page["props"]["seasons"][0]["id"], 87678)
        self.assertFalse(ApiCache.objects.exists())
        self.assertFalse(Competition.objects.exists())

    def test_redirect_host_is_preserved_to_avoid_www_canonicalization_loops(self):
        location = URL.replace("www.sofascore.com", "sofascore.com")
        response = SimpleNamespace(status_code=200, headers={"content-type": "text/html"}, text="<html>ok</html>")
        with patch.object(pages.requests, "get", side_effect=[SimpleNamespace(status_code=302, headers={"location": location}), response]) as get, patch.object(pages.time, "sleep"):
            _, final = pages.fetch_public_html(URL)
        self.assertEqual(final, location)
        self.assertEqual(get.call_args.args[0], location)

    def test_redirects_to_other_hosts_entities_or_non_page_paths_are_not_requested(self):
        for location in ("https://example.com/football/tournament/brazil/x/325", "http://www.sofascore.com/football/tournament/brazil/x/325", "/cdn-cgi/challenge-platform/x", "/api/v1/unique-tournament/325/seasons", "/football/tournament/england/premier-league/17"):
            with self.subTest(location=location), patch.object(pages.requests, "get", return_value=SimpleNamespace(status_code=302, headers={"location": location})) as get, patch.object(pages.time, "sleep"):
                with self.assertRaises(pages.Unavailable):
                    pages.fetch_public_html(URL)
                self.assertEqual(get.call_count, 1)

    def test_redirect_loops_and_missing_locations_are_reported(self):
        for location in (URL, None):
            headers = {"location": location} if location else {}
            with self.subTest(location=location), patch.object(pages.requests, "get", return_value=SimpleNamespace(status_code=302, headers=headers)) as get, patch.object(pages.time, "sleep"):
                with self.assertRaises(pages.Unavailable):
                    pages.fetch_public_html(URL)
                self.assertEqual(get.call_count, 1)

    def test_a_real_block_after_a_valid_redirect_is_not_reported_as_a_302(self):
        with patch.object(pages.requests, "get", side_effect=[SimpleNamespace(status_code=302, headers={"location": "/football/tournament/brazil/new-slug/325"}), SimpleNamespace(status_code=403)]) as get, patch.object(pages.time, "sleep"):
            with self.assertRaisesMessage(pages.PageBlocked, "HTTP 403"):
                pages.fetch_public_html(URL)
        self.assertEqual(get.call_count, 2)

    def test_redirect_chain_is_limited_to_three_hops(self):
        responses = [SimpleNamespace(status_code=302, headers={"location": f"/football/tournament/brazil/slug-{i}/325"}) for i in range(4)]
        with patch.object(pages.requests, "get", side_effect=responses) as get, patch.object(pages.time, "sleep"):
            with self.assertRaisesMessage(pages.Unavailable, "três redirecionamentos"):
                pages.fetch_public_html(URL)
        self.assertEqual(get.call_count, 4)

    def test_lookup_lists_other_tournament_seasons_without_importing_or_caching_it(self):
        props = {"uniqueTournament": {"id": 325, "name": "Brasileirão Série A", "category": {"name": "Brazil"}},
                 "seasons": [{"id": 2, "name": "2026", "year": "2026"}, {"id": 1, "name": "2025", "year": "2025"}],
                 "info": {"season": {"id": 2}}, "standings": [{"rows": [{"team": {"id": 99, "name": "Other team"}}]}]}
        response = SimpleNamespace(status_code=200, headers={"content-type": "text/html"}, text='<script id="__NEXT_DATA__">' + json.dumps({"props": {"pageProps": props}}) + '</script>')
        with patch.object(pages.requests, "get", return_value=response) as get:
            meta = client.tournament_meta(0, URL)
        self.assertEqual(meta["tournament_id"], 325)
        self.assertEqual([s["id"] for s in meta["seasons"]], [2, 1])
        self.assertEqual(get.call_count, 1)
        self.assertFalse(ApiCache.objects.exists())
        self.assertFalse(Competition.objects.exists())
        self.assertFalse(Season.objects.exists())
        self.assertFalse(Team.objects.exists())

    def test_lookup_preserves_collection_scope_and_rejects_other_types_of_page(self):
        with patch.object(pages.requests, "get") as get:
            with self.assertRaisesMessage(pages.Unavailable, "escopo"):
                pages.read_page(URL)
            with self.assertRaises(pages.Unavailable):
                pages.read_page("https://www.sofascore.com/football/team/other/99", metadata_only=True)
        get.assert_not_called()
