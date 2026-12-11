from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from . import ratelimit
from .catalog_sync import _SETTLED, _TEAM_MEMO, Projection
from .models import ApiCache, TrackedLeague
from .sync import Collector


class LazyParticipantsTests(SimpleTestCase):
    def test_raw_extras_do_not_load_all_leagues(self):
        with patch('apps.sofascore.catalog_sync.scope.team_ids') as participants:
            projection = Projection()
            projection.dispatch('event-extra:1:shotmap', {'shots': []})
            participants.assert_not_called()



@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
class ParticipantsMemoTests(TestCase):
    """Os participantes permitidos são lidos inteiros uma vez; depois só se consulta a hora de gravação (sem o conteúdo)."""

    def setUp(self):
        _TEAM_MEMO.clear()
        TrackedLeague.objects.create(tournament_id=17, season_id=96668, slug='memo')
        self.row = ApiCache.objects.create(cache_key='standings:17:96668', kind='test', fetched_at=timezone.now(),
                                           payload=[{'rows': [{'team': {'id': 1}}, {'team': {'id': 2}}]}])

    def test_participants_are_loaded_once_and_reused_by_later_projections(self):
        projection = Projection()
        self.assertEqual(projection.allowed_teams, {1, 2})
        self.assertEqual(projection.allowed_teams, {1, 2})
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(Projection().allowed_teams, {1, 2})
        self.assertFalse([q for q in queries if '"payload"' in q['sql']], 'não deve reler o conteúdo das tabelas')

    def test_changed_standings_are_picked_up(self):
        self.assertEqual(Projection().allowed_teams, {1, 2})
        ApiCache.objects.filter(pk=self.row.pk).update(payload=[{'rows': [{'team': {'id': 3}}]}], fetched_at=timezone.now())
        self.assertEqual(Projection().allowed_teams, {3})


class SettledReferencesTests(TestCase):
    """Competição, temporada, time e vínculo já conferidos com os mesmos dados não voltam a consultar o banco."""

    COMP = {'id': 17, 'name': 'Premier League', 'shortName': 'PL', 'category': {'name': 'England'}}
    SEASON = {'id': 96668, 'year': '26/27'}
    TEAM = {'id': 1, 'name': 'Arsenal', 'shortName': 'ARS', 'country': {'name': 'England'}}

    def setUp(self):
        _SETTLED.clear()
        self.addCleanup(_SETTLED.clear)

    def confirm(self, projection):
        # Os testes rodam dentro de uma transação; simula a confirmação da transação do item.
        with patch('apps.sofascore.catalog_sync.connection', SimpleNamespace(in_atomic_block=False)):
            projection.flush_settled()

    def run_all(self, projection):
        comp = projection.competition(self.COMP)
        season = projection.season(self.SEASON, comp)
        team = projection.team(self.TEAM)
        projection.membership(team, season, comp)
        return comp, season, team

    def test_second_projection_reuses_confirmed_references_without_queries(self):
        with patch('apps.sofascore.catalog_sync.scope.allows', return_value=True), \
                patch.object(Projection, 'allowed_teams', None):
            first = Projection()
            ids = [o.pk for o in self.run_all(first)]
            self.confirm(first)
            with CaptureQueriesContext(connection) as queries:
                again = [o.pk for o in self.run_all(Projection())]
            self.assertEqual(again, ids)
            self.assertEqual(len(queries), 0, [q['sql'][:80] for q in queries])

    def test_nothing_is_reused_before_the_transaction_confirms(self):
        with patch('apps.sofascore.catalog_sync.scope.allows', return_value=True), \
                patch.object(Projection, 'allowed_teams', None):
            self.run_all(Projection())          # sem flush: transação ainda aberta / desfeita
            self.assertFalse(_SETTLED)

    def test_changed_data_is_written_again(self):
        with patch('apps.sofascore.catalog_sync.scope.allows', return_value=True), \
                patch.object(Projection, 'allowed_teams', None):
            first = Projection()
            self.run_all(first)
            self.confirm(first)
            renamed = {**self.TEAM, 'name': 'Arsenal FC'}
            team = Projection().team(renamed)
            self.assertEqual(team.name, 'Arsenal FC')
            from apps.catalog import models as c
            self.assertEqual(c.Team.objects.get(sofascore_id=1).name, 'Arsenal FC')


class CalendarWritesTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(tournament_id=325, season_id=72034, slug='test-perf')
        self.collector = Collector(SimpleNamespace(league=self.league))
        self.event = {'id': 10, 'tournament': {'uniqueTournament': {'id': 325}}, 'season': {'id': 72034}, 'homeScore': {'current': 1}}
        self.other = {**self.event, 'id': 11}
        self.fixture = ApiCache.objects.create(cache_key='fixtures:325:72034', kind='fixtures',
            payload=[self.event, self.other], fetched_at=timezone.now() - timedelta(days=1))

    def test_unchanged_round_refreshes_timestamp_without_uploading_season_payload(self):
        before = self.fixture.fetched_at
        with patch('apps.sofascore.sync.client.load_round_events', return_value=[self.event]), patch('apps.sofascore.sync.project_cache'), CaptureQueriesContext(connection) as queries:
            self.collector.save_round(1)
        self.fixture.refresh_from_db()
        self.assertEqual(self.fixture.payload, [self.event, self.other])
        self.assertGreater(self.fixture.fetched_at, before)
        updates = [q['sql'] for q in queries if q['sql'].startswith('UPDATE') and self.fixture.pk.hex in q['sql']]
        self.assertEqual(len(updates), 1)
        self.assertNotIn('"payload"', updates[0])

    def test_changed_round_updates_scores_and_preserves_other_rounds(self):
        changed = {**self.event, 'homeScore': {'current': 3}}
        with patch('apps.sofascore.sync.client.load_round_events', return_value=[changed]), patch('apps.sofascore.sync.project_cache'):
            self.collector.save_round(1)
        self.fixture.refresh_from_db()
        self.assertEqual(self.fixture.payload, [changed, self.other])


class LiveRateControlTests(SimpleTestCase):
    def test_rate_can_change_without_restart_but_never_overrides_block_fallback(self):
        before = ratelimit._fallback
        self.addCleanup(setattr, ratelimit, '_fallback', before)
        ratelimit._fallback = False
        with TemporaryDirectory() as folder:
            control = Path(folder) / 'rate.json'
            with override_settings(SOFASCORE_RATE_CONTROL_FILE=str(control), SOFASCORE_REQUESTS_PER_SECOND=1):
                control.write_text('{"requests_per_second":1}', encoding='utf-8')
                self.assertEqual(ratelimit.interval(), 1)
                control.write_text('{"requests_per_second":2}', encoding='utf-8')
                self.assertEqual(ratelimit.interval(), 0.5)
                ratelimit._fallback = True
                self.assertEqual(ratelimit.interval(), 1)
                ratelimit._fallback = False
                for text in ('invalid', '{"requests_per_second":20}', '{"requests_per_second":true}'):
                    control.write_text(text, encoding='utf-8')
                    self.assertEqual(ratelimit.interval(), 1)
