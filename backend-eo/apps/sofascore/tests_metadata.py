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
