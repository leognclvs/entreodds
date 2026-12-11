from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog import models as c
from .freshness import catalog_results_timestamp
from .models import ApiCache, CatalogImportState, TrackedLeague


@override_settings(SOFASCORE_OFFLINE=True, SECURE_SSL_REDIRECT=False)
class CatalogFreshnessTests(TestCase):
    def setUp(self):
        self.old = timezone.now() - timedelta(days=30)
        self.current = timezone.now() - timedelta(minutes=10)
        self.league = TrackedLeague.objects.create(tournament_id=17, season_id=96668, slug='premier')
        self.comp = c.Competition.objects.create(name='Premier League', sofascore_id=17)
        self.season = c.Season.objects.create(name='26/27', competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        self.home = c.Team.objects.create(name='Home', sofascore_id=1)
        self.away = c.Team.objects.create(name='Away', sofascore_id=2)
        for team in (self.home, self.away):
            c.TeamSeason.objects.create(team=team, season=self.season, competition=self.comp)
        c.Match.objects.create(competition=self.comp, season=self.season, sofascore_id=123,
                               home_team=self.home, away_team=self.away, home_team_name='Home', away_team_name='Away',
                               home_score=2, away_score=1, status='finished', date=self.current - timedelta(days=1))
        ApiCache.objects.create(cache_key='premier-official:96668', kind='official', fetched_at=self.old)

    def source(self, key='fixtures:17:96668', *, imported=True):
        row = ApiCache.objects.create(cache_key=key, kind='fixtures', payload=[], fetched_at=self.current)
        if imported:
            CatalogImportState.objects.create(cache=row, fingerprint='test')
        return row

    def test_imported_results_replace_old_calendar_date_on_both_routes(self):
        self.source()
        client = APIClient()
        for resource in ('standings', 'fixtures'):
            response = client.get(f'/api/sofascore/leagues/premier/{resource}/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data['fetched_at'], self.current.isoformat())
            self.assertFalse(response.data['stale'])
        self.assertEqual(client.get('/api/sofascore/leagues/premier/standings/').data['data'][0]['points'], 3)

    def test_pending_projection_does_not_claim_catalog_is_fresh(self):
        self.source(imported=False)
        self.assertEqual(catalog_results_timestamp(self.league), self.old)

    def test_new_fetch_after_import_is_not_used_until_projected(self):
        row = self.source()
        ApiCache.objects.filter(pk=row.pk).update(fetched_at=timezone.now() + timedelta(minutes=1))
        self.assertEqual(catalog_results_timestamp(self.league), self.old)

    def test_unchanged_snapshot_can_have_a_newer_collection_date(self):
        import hashlib
        import json
        from .catalog_sync import VERSION
        row = self.source()
        digest = hashlib.sha256(json.dumps([VERSION, row.payload], sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        CatalogImportState.objects.filter(cache=row).update(fingerprint=digest)
        later = timezone.now() + timedelta(seconds=1)
        ApiCache.objects.filter(pk=row.pk).update(fetched_at=later)
        self.assertEqual(catalog_results_timestamp(self.league), later)

    def test_individual_match_import_is_used_and_other_seasons_are_ignored(self):
        self.source('event:123')
        self.source('event:999')
        ApiCache.objects.filter(cache_key='event:999').update(fetched_at=timezone.now())
        self.assertEqual(catalog_results_timestamp(self.league), self.current)

    def test_missing_sources_do_not_invent_a_timestamp(self):
        ApiCache.objects.all().delete()
        self.assertIsNone(catalog_results_timestamp(self.league))
