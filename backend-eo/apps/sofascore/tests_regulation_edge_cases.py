"""Regulation edge cases independent of the current production standings."""
import random
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.catalog import models as c
from . import qualification as q
from .live_overlay import provisional_standings
from .models import ApiCache, TrackedLeague
from .forecast_worker import process_season_forecasts


@patch('apps.sofascore.transform.team_logo_url', return_value=None)
class PointsDeductionPresentationTests(SimpleTestCase):
    def test_source_deduction_is_explained_without_subtracting_it_again(self, _logo):
        from .transform import standings
        raw = dict(team={'id': 45, 'name': 'Southampton'}, wins=10, draws=6, losses=4, matches=20, points=32,
                   descriptions=[{'text': '4 points deducted due to decision by the Federation'}])
        row = standings([{'rows': [raw]}])[0]
        self.assertEqual(row['points'], 32)
        self.assertEqual(row['points_adjustment'], -4)
        self.assertIn('4 pontos descontados', row['points_note'])

    def test_unexplained_difference_is_not_invented_as_a_federation_penalty(self, _logo):
        from .transform import standings
        row = standings([{'rows': [dict(team={'id': 45}, wins=10, draws=6, points=32)]}])[0]
        self.assertEqual(row['points_adjustment'], 0)
        self.assertIsNone(row['points_note'])


class LiveRegulationEdgeTests(TestCase):
    def setup_league(self, tournament, season):
        self.competition = c.Competition.objects.create(name='Audit league', sofascore_id=tournament)
        self.season = c.Season.objects.create(competition=self.competition, sofascore_id=season, year_start=2026, year_end=2027)
        self.league = TrackedLeague.objects.create(tournament_id=tournament, season_id=season, slug='audit')
        self.teams = [c.Team.objects.create(name=name, sofascore_id=i+1) for i, name in enumerate('ABC')]

    def game(self, h, a, hg, ag):
        home, away = self.teams[h], self.teams[a]
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=home, away_team=away,
                               home_team_name=home.name, away_team_name=away.name, home_score=hg, away_score=ag,
                               status='finished', date=timezone.now())

    def test_late_final_result_keeps_the_source_points_deduction_once(self):
        self.setup_league(999, 888)
        self.game(0, 1, 1, 0)
        rows = self.rows([0, 1])
        rows[0].update(points=-4, points_adjustment=-4, points_note='4 pontos descontados na classificação.')
        result = {row['team_id']: row for row in provisional_standings(rows, self.league)}
        self.assertEqual(result['1']['points'], -1)
        self.assertEqual(result['1']['played'], 1)
        self.assertEqual(result['1']['points_adjustment'], -4)
        self.assertIn('4 pontos descontados', result['1']['points_note'])

    def rows(self, order):
        return [dict(team_id=str(i+1), team_name=self.teams[i].name, played=0, wins=0, draws=0, losses=0,
                     goals_for=0, goals_against=0, goal_diff=0, points=0, position=p+1,
                     zone_color='#10b981' if p == 0 else '#ef4444', zone_description='Qualification' if p == 0 else 'Relegation')
                for p, i in enumerate(order)]

    def test_portuguese_three_team_tie_uses_mini_table_instead_of_pairwise_comparisons(self):
        self.setup_league(238, 97436)
        self.game(0, 1, 3, 0)
        self.game(1, 2, 2, 0)
        self.game(2, 0, 1, 0)
        result = provisional_standings(self.rows([1, 2, 0]), self.league)
        self.assertEqual([r['team_name'] for r in result], ['A', 'B', 'C'])

    def test_german_away_goals_in_completed_head_to_head_are_applied(self):
        self.setup_league(35, 97464)
        self.game(0, 1, 2, 1)
        self.game(1, 0, 1, 0)
        result = provisional_standings(self.rows([0, 1]), self.league)
        self.assertEqual([r['team_name'] for r in result], ['B', 'A'])

    def test_german_unfinished_head_to_head_keeps_a_shared_position(self):
        self.setup_league(35, 97464)
        self.game(0, 1, 1, 0)
        self.game(2, 0, 1, 0)
        self.game(2, 1, 0, 1)
        result = provisional_standings(self.rows([0, 1, 2]), self.league)
        self.assertEqual([r['position'] for r in result], [1, 1, 1])
        self.assertTrue(all(r['tied'] for r in result))
        self.assertTrue(all(r['zone_color'] is None for r in result))

    def test_unverified_tiebreakers_preserve_provider_order_instead_of_inventing_wins_priority(self):
        self.setup_league(999, 888)
        self.game(0, 2, 1, 0)
        self.game(2, 0, 2, 0)
        self.game(1, 2, 0, 0)
        self.game(2, 1, 0, 0)
        self.game(1, 2, 0, 0)
        result = provisional_standings(self.rows([1, 0, 2]), self.league)
        order = [r['team_name'] for r in result]
        self.assertLess(order.index('B'), order.index('A'))


class QualificationProofEdgeTests(SimpleTestCase):
    def test_duplicate_finalists_or_participants_are_rejected(self):
        with self.assertRaises(ValueError):
            q.QualificationPolicy(['1', '2', '3'], ['1', '1'])
        with self.assertRaises(ValueError):
            q.QualificationPolicy(['1', '1', '2'], ['1', '2'])

    def test_cup_finalists_are_not_assumed_to_have_a_direct_place_without_a_proof(self):
        policy = q.QualificationPolicy([str(i) for i in range(20)], ['15', '1'], finalista_desloca_sula=True)
        proofs = [{} for _ in range(20)]
        for finalist in policy.finalists:
            proofs[finalist] = {'aux-reb': dict(value=0, best_position=8, worst_position=12)}
        claims = q.policy_certainties([{} for _ in range(20)], proofs, policy)
        for finalist in policy.finalists:
            self.assertNotIn(q.GROUPS, claims[finalist])
            self.assertNotIn(q.PRE, claims[finalist])

    def test_complete_rank_proofs_agree_with_the_configured_allocation(self):
        rng = random.Random(20261211)
        ids = [str(i) for i in range(20)]
        for continental in (None, '1', '4'):
            for shift in (False, True):
                policy = q.QualificationPolicy(ids, ['15', '1'], libertadores_winner=continental,
                                               devolve_rebaixado=True, finalista_desloca_sula=shift)
                columns = [dict(id='aux-top4', positions=list(range(1, 5))),
                           dict(id='aux-gar', positions=list(range(1, policy.guaranteed_depth+1))),
                           dict(id='aux-s12', positions=list(range(1, policy.depth_sula_atual+1))),
                           dict(id='aux-grp', positions=list(range(1, policy.depth_grupos+1))),
                           dict(id='aux-lib', positions=list(range(1, policy.depth_libertadores+1))),
                           dict(id='aux-sula', positions=list(range(1, policy.depth_sula+1))),
                           dict(id='aux-reb', positions=[17, 18, 19, 20]), *q.champion_proof_columns(policy)]
                for _ in range(40):
                    order = rng.sample(range(20), 20)
                    ranks = {team: position for position, team in enumerate(order, 1)}
                    proofs = [{column['id']: dict(value=int(ranks[i] in column['positions']), best_position=ranks[i], worst_position=ranks[i])
                               for column in columns} for i in range(20)]
                    actual = policy(order)
                    claims = q.policy_certainties([{} for _ in ids], proofs, policy)
                    for i, claimed in enumerate(claims):
                        for column, proof in claimed.items():
                            self.assertEqual(proof['value'], int(i in actual[column]), (continental, shift, order, i, column, proof))


class ForecastRuleRevisionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.competition = c.Competition.objects.create(name='Audit league', sofascore_id=999)
        self.season = c.Season.objects.create(competition=self.competition, sofascore_id=888, year_start=2026, year_end=2027)
        self.league = TrackedLeague.objects.create(tournament_id=999, season_id=888, slug='audit')

    def test_worker_recalculates_when_rules_change_without_a_new_result(self):
        with patch('apps.sofascore.forecast_worker.forecast', return_value={'available': True}) as calculate:
            process_season_forecasts()
            self.season.format_config = {'tiebreak_criteria': ['points', 'goal_diff']}
            self.season.save()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 2)

    def test_worker_recalculates_when_elimination_tree_changes_without_a_new_score(self):
        with patch('apps.sofascore.forecast_worker.forecast', return_value={'available': True}) as calculate:
            process_season_forecasts()
            ApiCache.objects.create(cache_key='cuptrees:999:888', kind='cuptrees', payload=[], fetched_at=timezone.now())
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 2)
