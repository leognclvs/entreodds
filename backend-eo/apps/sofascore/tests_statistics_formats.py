from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from .formats import observed_format
from .models import ApiCache
from .public_pages import Unavailable
from .sync import Collector


class ObservedFormatsTests(TestCase):
    def table(self):
        ApiCache.objects.create(cache_key='standings:7:100', kind='standings', payload=[{'rows': [{'team': {'id': 1}}]}], fetched_at=timezone.now())

    def test_missing_data_does_not_guess_a_format(self):
        self.assertIsNone(observed_format(7, 100))

    def test_league_table_without_elimination_tree_is_league(self):
        self.table()
        self.assertEqual(observed_format(7, 100), 'liga')

    def test_table_and_main_elimination_tree_are_mixed(self):
        self.table()
        with patch('apps.sofascore.formats.transform.bracket', return_value={'trees': [{'kind': 'chave', 'rounds': [{'blocks': [1]}]}]}):
            self.assertEqual(observed_format(7, 100), 'misto')

    def test_elimination_tree_without_table_is_cup(self):
        with patch('apps.sofascore.formats.transform.bracket', return_value={'trees': [{'kind': 'chave', 'rounds': [{'blocks': [1]}]}]}):
            self.assertEqual(observed_format(7, 100), 'copa')

    def test_access_playoffs_do_not_turn_a_league_into_mixed_competition(self):
        self.table()
        with patch('apps.sofascore.formats.transform.bracket', return_value={'trees': [{'kind': 'playoffs', 'rounds': [{'blocks': [1]}]}]}):
            self.assertEqual(observed_format(7, 100), 'liga')


class SummaryCollectionTests(TestCase):
    def test_scorers_are_refreshed_before_calendar_discovery_can_fail(self):
        run = SimpleNamespace(league=SimpleNamespace(tournament_id=7, season_id=100), total=0)
        collector = Collector(run)
        calls = []
        def resource(category, key, loader, kind):
            calls.append(category)
            if category == 'rodadas':
                raise Unavailable('calendar unavailable')
            return []
        with patch.object(collector, 'resource', side_effect=resource):
            with self.assertRaises(Unavailable):
                collector.collect_json()
        self.assertEqual(calls[:3], ['classificacao', 'artilharia', 'rodadas'])
