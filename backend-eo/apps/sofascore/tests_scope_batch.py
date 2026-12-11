from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from . import scope
from .models import ApiCache


class TeamScopeBatchTests(TestCase):
    def cache(self, key, payload):
        return ApiCache.objects.create(cache_key=key, kind='test', payload=payload, fetched_at=timezone.now())

    def event(self, tid, sid, home, away):
        return {'tournament': {'uniqueTournament': {'id': tid}}, 'season': {'id': sid},
                'homeTeam': {'id': home}, 'awayTeam': {'id': away}}

    def test_many_seasons_use_two_queries_without_expanding_scope(self):
        pairs = {(i, i * 100) for i in range(1, 69)}
        self.cache('standings:1:100', [{'rows': [{'team': {'id': 11}}]}])
        self.cache('fixtures:1:100', [self.event(1, 100, 99, 100)])
        self.cache('standings:2:200', [])
        self.cache('fixtures:2:200', [self.event(2, 200, 21, 22), self.event(999, 999, 98, 99)])
        self.cache('standings:999:999', [{'rows': [{'team': {'id': 999}}]}])
        with patch.object(scope, 'allowed_pairs', return_value=pairs), self.assertNumQueries(2):
            self.assertEqual(scope.team_ids(), {11, 21, 22, 99, 100})

    def test_eliminated_participants_remain_allowed_when_standings_exist(self):
        self.cache('standings:7:100', [{'rows': [{'team': {'id': 11}}]}])
        self.cache('fixtures:7:100', [self.event(7, 100, 11, 22), self.event(7, 999, 98, 99)])
        with patch.object(scope, 'allowed_pairs', return_value={(7, 100)}):
            self.assertEqual(scope.team_ids(7, 100), {11, 22})

    def test_season_filter_and_newly_saved_fixtures_are_respected(self):
        with patch.object(scope, 'allowed_pairs', return_value={(1, 100), (1, 101)}):
            self.assertEqual(scope.team_ids(1, 100), set())
            self.cache('fixtures:1:100', [self.event(1, 100, 10, 11)])
            self.cache('fixtures:1:101', [self.event(1, 101, 20, 21)])
            self.assertEqual(scope.team_ids(1, 100), {10, 11})
            self.assertEqual(scope.team_ids(1), {10, 11, 20, 21})

    def test_unrestricted_scope_needs_no_database_read(self):
        with patch.object(scope, 'allowed_pairs', return_value=None), self.assertNumQueries(0):
            self.assertIsNone(scope.team_ids())
