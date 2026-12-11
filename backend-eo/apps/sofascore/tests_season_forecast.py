from django.core.cache import cache
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory
from apps.catalog import models as c
from .models import TrackedLeague, ApiCache
from .season_forecast import forecast, zone_columns
from .views import TrackedLeagueViewSet
from unittest.mock import patch
from .forecast_worker import process_season_forecasts


class SeasonForecastTests(TestCase):
    def setUp(self):
        cache.clear()
        self.competition = c.Competition.objects.create(name='Test league', sofascore_id=999, format_config={'round_robin_legs': 2, 'tiebreak_criteria': ['points', 'goal_diff']})
        self.season = c.Season.objects.create(name='2026', year_start=2026, year_end=2026, competition=self.competition, sofascore_id=888)
        self.league = TrackedLeague.objects.create(name='Test league', tournament_id=999, season_id=888, slug='test')
        self.teams = [c.Team.objects.create(name=f'Team {i}', sofascore_id=i+100) for i in range(2)]
        self.source = ApiCache.objects.create(cache_key='standings:999:888', kind='standings', fetched_at=timezone.now(), payload=[{'rows': [dict(position=i+1, team={'id': t.sofascore_id, 'name': t.name}, matches=0, points=0, wins=0, scoresFor=0, scoresAgainst=0, promotion={'text': 'Promotion' if i == 0 else 'Relegation'}) for i, t in enumerate(self.teams)]}])

    def live_snapshot(self, home=1, away=0, minute=85):
        event = dict(id=123, homeTeam={'id': 100}, awayTeam={'id': 101}, homeScore={'current': home}, awayScore={'current': away},
                     tournament={'uniqueTournament': {'id': 999}}, season={'id': 888}, status={'type': 'inprogress', 'code': 7}, time={'played': minute}, startTimestamp=timezone.now().timestamp()-minute*60)
        return ApiCache.objects.update_or_create(cache_key='live', defaults={'kind': 'live', 'fetched_at': timezone.now(), 'payload': [event]})[0]

    def test_live_goal_and_clock_invalidate_shared_forecast(self):
        self.live_snapshot(home=1, away=0, minute=50)
        first = forecast(self.league)
        self.assertEqual(first['live_matches'], 1)
        self.assertEqual(first['remaining_matches'], 2)
        self.assertEqual(first['teams'][0]['points_current'], 0)
        self.assertNotIn('champion', first['teams'][0]['certainties'])
        self.live_snapshot(home=1, away=0, minute=89)
        later = forecast(self.league)
        self.assertGreater(later['teams'][0]['probabilities']['champion'], first['teams'][0]['probabilities']['champion'])
        self.live_snapshot(home=1, away=2, minute=89)
        goal = forecast(self.league)
        self.assertLess(goal['teams'][0]['probabilities']['champion'], later['teams'][0]['probabilities']['champion'])

    def test_repeated_score_confirmation_reuses_simulations(self):
        self.live_snapshot()
        first = forecast(self.league)
        self.live_snapshot()
        with patch('apps.sofascore.season_forecast.simulate', side_effect=AssertionError('Same live context must reuse the result')):
            again = forecast(self.league)
        self.assertEqual(first['generated_at'], again['generated_at'])
        self.assertNotEqual(first['live_updated_at'], again['live_updated_at'])

    def test_table_that_already_includes_live_points_does_not_double_count(self):
        self.live_snapshot()
        home, away = self.source.payload[0]['rows']
        home.update(matches=1, points=3, wins=1, scoresFor=1)
        away.update(matches=1, losses=1, scoresAgainst=1)
        self.source.save()
        data = forecast(self.league)
        self.assertTrue(data['available'])
        self.assertEqual(data['teams'][0]['points_current'], 0)
        self.assertEqual(data['teams'][0]['games_remaining'], 2)
        self.assertEqual(data['remaining_matches'], 2)

    def test_new_final_result_uses_catalog_while_table_snapshot_catches_up(self):
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1],
                               home_score=1, away_score=0, date=timezone.now(), status='finished')
        result = forecast(self.league)
        self.assertTrue(result['available'])
        self.assertEqual(result['remaining_matches'], 1)
        self.assertEqual(result['teams'][0]['points_current'], 3)

    def test_playoff_result_is_not_counted_again_in_regular_season(self):
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1],
                               home_score=4, away_score=0, date=timezone.now(), status='finished',
                               source_coverage={'round_info': {'slug': 'final', 'name': 'Final'}})
        result = forecast(self.league)
        self.assertTrue(result['available'])
        self.assertEqual(result['remaining_matches'], 2)
        self.assertEqual(result['teams'][0]['points_current'], 0)

    def test_empty_regular_round_slug_is_not_mistaken_for_knockout(self):
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1],
                               home_score=1, away_score=0, date=timezone.now(), status='finished', source_coverage={'round_info': {'slug': ''}})
        self.assertEqual(forecast(self.league)['remaining_matches'], 1)

    def test_null_regular_round_slug_is_not_mistaken_for_knockout(self):
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1],
                               home_score=1, away_score=0, date=timezone.now(), status='finished', source_coverage={'round_info': {'slug': None}})
        self.assertEqual(forecast(self.league)['remaining_matches'], 1)

    def test_live_game_does_not_hide_missing_historical_results(self):
        self.live_snapshot()
        for row in self.source.payload[0]['rows']:
            row['matches'] = 2
        self.source.save()
        self.assertFalse(forecast(self.league)['available'])

    def test_table_from_before_kickoff_cannot_be_mistaken_for_live_points(self):
        self.live_snapshot()
        self.source.fetched_at = timezone.now() - timedelta(hours=3)
        for row in self.source.payload[0]['rows']:
            row['matches'] = 1
        self.source.save()
        self.assertFalse(forecast(self.league)['available'])

    def test_worker_recalculates_for_goals_and_time_without_waiting_for_final_whistle(self):
        self.live_snapshot()
        with patch('apps.sofascore.forecast_worker.forecast', return_value={'available': True}) as calculate:
            process_season_forecasts()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 1)
            self.live_snapshot(home=2)
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 2)
            self.live_snapshot(home=2, minute=89)
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 3)
            self.live_snapshot(home=2, minute=89)
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 3)

    def test_turn_and_return_leg_are_simulated_once_with_source_zones(self):
        data = forecast(self.league)
        self.assertTrue(data['available'])
        self.assertEqual(data['remaining_matches'], 2)
        self.assertEqual([x['label'] for x in data['columns']], ['Campeão', 'Acesso direto', 'Rebaixamento direto'])
        self.assertAlmostEqual(sum(t['probabilities']['champion'] for t in data['teams']), 1)
        self.assertTrue(data['experimental'])
        self.assertEqual(data['sample_games_min'], 0)
        self.assertEqual(data['season_games_per_team'], 2)
        self.assertEqual(data['teams'][0]['games_remaining'], 2)
        self.assertEqual(data['teams'][0]['points_remaining'], 6)
        self.assertEqual(data['teams'][0]['points_maximum'], 6)
        self.assertEqual(data['league_points_remaining_min'], 4)
        self.assertEqual(data['league_points_remaining_max'], 6)

    def test_duplicate_participant_ids_do_not_produce_probabilities(self):
        self.source.payload[0]['rows'][1]['team'] = self.source.payload[0]['rows'][0]['team']
        self.source.save()
        result = forecast(self.league)
        self.assertFalse(result['available'])
        self.assertIn('duplicados', result['reason'])

    def test_official_regulations_source_is_exposed_when_no_direct_url_is_set(self):
        self.competition.format_config['sources'] = {'regulations': 'https://example.com/official-regulations.pdf'}
        self.competition.save()
        self.assertEqual(forecast(self.league)['regulation_url'], 'https://example.com/official-regulations.pdf')

    def test_worker_refresh_rechecks_rules_changed_outside_this_process(self):
        from . import season_forecast as module
        forecast(self.league, persist=False)
        # QuerySet.update does not send the local signal, as when a different
        # process updates the shared database while this cache remains warm.
        c.Season.objects.filter(pk=self.season.pk).update(format_config={'tiebreak_criteria': ['points', 'wins']})
        with patch('apps.sofascore.season_forecast.simulate', wraps=module.simulate) as calculate:
            result = forecast(self.league, persist=False, refresh=True)
        self.assertTrue(result['available'])
        self.assertEqual(calculate.call_count, 1)

    def test_incomplete_history_cannot_generate_a_forecast(self):
        self.source.payload[0]['rows'][0]['matches'] = 1
        self.source.save()
        self.assertFalse(forecast(self.league)['available'])

    def test_finished_match_is_not_simulated_again(self):
        c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1], home_score=1, away_score=0, date=timezone.now(), status='finished')
        for r in self.source.payload[0]['rows']:
            r['matches'] = 1
        self.source.payload[0]['rows'][0].update(scoresFor=1, wins=1)
        self.source.payload[0]['rows'][1].update(scoresAgainst=1)
        self.source.save()
        self.assertEqual(forecast(self.league)['remaining_matches'], 1)

    def test_season_rule_overrides_matching_default_and_keeps_other_zones(self):
        for season, label in ((None, 'Default'), (self.season, 'Season access')):
            c.CompetitionRule.objects.create(competition=self.competition, season=season, rule_type='promotion', position_from=1, position_to=1, description=label)
        c.CompetitionRule.objects.create(competition=self.competition, rule_type='relegation', position_from=2, position_to=2, description='Drop')
        columns = zone_columns(self.competition, self.season, self.source.payload, 2)
        self.assertEqual({x['label'] for x in columns}, {'Campeão', 'Season access', 'Drop'})

    def test_cup_and_group_stage_do_not_use_league_forecasts(self):
        self.season.format = 'copa'
        self.season.save()
        self.assertFalse(forecast(self.league)['supported'])
        self.season.format = 'liga'
        self.season.save()
        self.source.payload *= 2
        self.source.save()
        self.assertFalse(forecast(self.league)['supported'])

    def test_inactive_league_is_not_public(self):
        self.league.is_active = False
        self.league.save()
        response = TrackedLeagueViewSet.as_view({'get': 'season_probabilities'})(APIRequestFactory().get('/'), slug='test')
        self.assertEqual(response.status_code, 404)

    def test_public_endpoint_returns_calculated_probabilities(self):
        response = self.client.get('/api/sofascore/leagues/test/season-probabilities/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['available'])
        self.assertEqual(len(response.json()['teams']), 2)

    def test_rule_edit_invalidates_forecast_cache(self):
        before = forecast(self.league)
        c.CompetitionRule.objects.create(competition=self.competition, season=self.season, rule_type='promotion_playoff', position_from=1, position_to=1, description='New playoff')
        after = forecast(self.league)
        self.assertNotEqual(before['columns'], after['columns'])

    def test_worker_recalculates_on_final_whistle_and_score_corrections(self):
        game = c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1], date=timezone.now(), status='live')
        with patch('apps.sofascore.forecast_worker.forecast', return_value={'available': True}) as calculate:
            process_season_forecasts()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 1)
            game.status = 'finished'
            game.home_score = 1
            game.save()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 2)
            game.home_score = 2
            game.save()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 3)
            game.status = 'scheduled'
            game.save()
            process_season_forecasts()
            self.assertEqual(calculate.call_count, 4)

    def test_worker_refreshes_table_after_a_new_final_result(self):
        with patch('apps.sofascore.forecast_worker.forecast', side_effect=[{'available': False, 'reason': 'O histórico de jogos e a classificação ainda não estão sincronizados.'}, {'available': True}]) as calculate, patch('apps.sofascore.forecast_worker.client.load_standings', return_value=self.source.payload) as load:
            process_season_forecasts()
        self.assertEqual(calculate.call_count, 2)
        load.assert_called_once_with(999, 888)
        self.assertTrue(ApiCache.objects.get(cache_key='forecast-job:999:888').payload['ok'])

    def test_worker_preserves_forecast_and_retries_after_source_failure(self):
        from .client import SofascoreError
        with patch('apps.sofascore.forecast_worker.forecast', return_value={'available': False, 'reason': 'O histórico de jogos está pendente.'}), patch('apps.sofascore.forecast_worker.client.load_standings', side_effect=SofascoreError('HTTP 403')) as load:
            process_season_forecasts()
            process_season_forecasts()
        self.assertEqual(load.call_count, 1)
        self.assertFalse(ApiCache.objects.get(cache_key='forecast-job:999:888').payload['ok'])

    def test_mathematical_proof_is_persisted_separately_from_simulation(self):
        for h, a in [(0, 1), (1, 0)]:
            c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[h], away_team=self.teams[a], home_score=int(h == 0), away_score=int(a == 0), date=timezone.now(), status='finished')
        self.source.payload[0]['rows'][0].update(matches=2, points=6, wins=2, scoresFor=2)
        self.source.payload[0]['rows'][1].update(matches=2, points=0, scoresAgainst=2)
        self.source.save()
        result = forecast(self.league)
        self.assertEqual(result['teams'][0]['certainties']['champion']['value'], 1)
        self.assertEqual(result['teams'][1]['certainties']['champion']['value'], 0)
        cache.clear()
        with patch('apps.sofascore.season_forecast.simulate', side_effect=AssertionError('Should reuse the shared Neon result')):
            self.assertEqual(forecast(self.league)['teams'], result['teams'])


class FastCacheTests(SeasonForecastTests):
    """Cache rápido do resultado (chave barata, consultada antes das consultas pesadas). Herdar a classe repete os testes antigos com a chave nova."""

    def test_explanatory_points_note_does_not_change_the_probability_sample(self):
        from . import season_forecast as module
        first = forecast(self.league)
        original = module.present_standings
        def annotated(payload):
            return [dict(row, points_note='Nota de apresentação') for row in original(payload)]
        with patch.object(module, 'present_standings', side_effect=annotated), patch.object(module, 'simulate', wraps=module.simulate) as calculate:
            again = forecast(self.league, refresh=True)
        self.assertEqual(calculate.call_count, 0)
        self.assertEqual(first['generated_at'], again['generated_at'])
        self.assertEqual(first['teams'], again['teams'])

    def calls(self, **kwargs):
        from apps.sofascore import season_forecast as module
        with patch('apps.sofascore.season_forecast.simulate', side_effect=module.simulate) as sim:
            result = forecast(self.league, **kwargs)
        return result, sim.call_count

    def finished(self, hg=1, ag=0):
        return c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1], home_team_name='Team 0',
                                      away_team_name='Team 1', home_score=hg, away_score=ag, status='finished', date=timezone.now() - timedelta(days=2), sofascore_id=5001)

    def test_offsetting_score_corrections_do_not_reuse_fast_cache(self):
        from .season_forecast import fast_cache_key
        first = self.finished(hg=1, ag=0)
        second = c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[1], away_team=self.teams[0],
                                        home_score=2, away_score=0, status='finished', date=timezone.now())
        before = fast_cache_key(self.league, None)[0]
        c.Match.objects.filter(pk=first.pk).update(home_score=2)
        c.Match.objects.filter(pk=second.pk).update(home_score=1)
        self.assertNotEqual(fast_cache_key(self.league, None)[0], before)

    def test_identical_call_is_served_from_cache_with_few_queries(self):
        _, first = self.calls()
        self.assertEqual(first, 1)
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:   # jogos encerrados, carimbos da fonte e jogo ao vivo: sem as consultas pesadas
            result, again = self.calls()
        self.assertLessEqual(len(queries), 4, [q['sql'][:70] for q in queries.captured_queries])
        self.assertEqual(again, 0)
        self.assertTrue(result['available'])

    def test_new_final_result_invalidates_and_recalculates(self):
        before, _ = self.calls()
        self.assertEqual(before['remaining_matches'], 2)
        self.finished()
        after, recalculated = self.calls()
        self.assertEqual(recalculated, 1)
        self.assertEqual(after['remaining_matches'], 1)

    def test_corrected_score_with_same_count_invalidates(self):
        game = self.finished(1, 0)
        _, first = self.calls()
        self.assertEqual(first, 1)
        game.home_score = 3
        game.save()
        _, again = self.calls()
        self.assertEqual(again, 1)                           # mesmo nº de jogos e mesma data, mas a soma de gols mudou

    def test_changed_live_game_invalidates_but_same_score_does_not(self):
        self.live_snapshot(home=1, away=0, minute=50)
        _, first = self.calls()
        self.assertEqual(first, 1)
        self.live_snapshot(home=1, away=0, minute=50)        # mesma confirmação do mesmo placar
        _, same = self.calls()
        self.assertEqual(same, 0)
        self.live_snapshot(home=1, away=1, minute=50)        # gol
        _, goal = self.calls()
        self.assertEqual(goal, 1)

    def test_new_standings_fetch_invalidates_the_fast_key_and_refreshes_the_stamp(self):
        from apps.sofascore.season_forecast import fast_cache_key
        first, _ = self.calls()
        key_before = fast_cache_key(self.league, None)[0]
        self.source.fetched_at = timezone.now() + timedelta(seconds=5)
        self.source.save()
        self.assertNotEqual(fast_cache_key(self.league, None)[0], key_before)       # a chave rápida muda
        again, simulated = self.calls()
        self.assertEqual(simulated, 0)                                              # mesmos dados: a simulação do cache lento é reaproveitada
        self.assertNotEqual(again['fetched_at'], first['fetched_at'])               # e o carimbo da fonte é o novo

    def test_rule_edit_invalidates_the_fast_cache(self):
        self.calls()
        c.CompetitionRule.objects.create(competition=self.competition, season=self.season, rule_type='promotion_playoff', position_from=1, position_to=1, description='Novo')
        _, again = self.calls()
        self.assertEqual(again, 1)

    def test_scenario_scores_have_their_own_cache_entries(self):
        scheduled = c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.teams[0], away_team=self.teams[1], home_team_name='Team 0',
                                           away_team_name='Team 1', status='scheduled', date=timezone.now() + timedelta(days=2), sofascore_id=5002)
        base, n0 = self.calls(scenario_scores={}, persist=False)
        _, n1 = self.calls(scenario_scores={str(scheduled.pk): [2, 0]}, persist=False)
        _, n2 = self.calls(scenario_scores={str(scheduled.pk): [2, 0]}, persist=False)
        _, n3 = self.calls(scenario_scores={str(scheduled.pk): [0, 3]}, persist=False)
        self.assertEqual((n0, n1, n2, n3), (1, 1, 0, 1))

    def test_validity_is_300_seconds(self):
        self.calls()
        key, _ = __import__('apps.sofascore.season_forecast', fromlist=['x']).fast_cache_key(self.league, None)
        self.assertIsNotNone(cache.get(key))
        from apps.sofascore.season_forecast import FAST_CACHE_SECONDS
        self.assertEqual(FAST_CACHE_SECONDS, 300)


class SimulationCountTests(SeasonForecastTests):
    """Cenários do Studio usam 10.000 simulações; a projeção pública segue em 3.000; as chaves de cache distinguem os dois (nenhum resultado antigo é servido)."""

    def test_scenario_uses_10000_and_public_forecast_keeps_3000(self):
        from apps.sofascore.season_forecast import SCENARIO_SIMULATIONS, DEFAULT_SIMULATIONS
        self.assertEqual((SCENARIO_SIMULATIONS, DEFAULT_SIMULATIONS), (10000, 3000))
        scenario = forecast(self.league, scenario_scores={}, persist=False)
        public = forecast(self.league)
        self.assertEqual((scenario['simulations'], public['simulations']), (10000, 3000))

    def test_cache_keys_distinguish_3000_from_10000(self):
        from apps.sofascore.season_forecast import fast_cache_key
        self.assertNotEqual(fast_cache_key(self.league, {}, 3000)[0], fast_cache_key(self.league, {}, 10000)[0])
        self.assertNotEqual(fast_cache_key(self.league, None)[0], fast_cache_key(self.league, {})[0])      # padrões: 3.000 x 10.000

    def test_old_3000_result_is_not_served_for_a_10000_request(self):
        from apps.sofascore import season_forecast as module
        with patch.object(module, 'SCENARIO_SIMULATIONS', 3000):
            old = forecast(self.league, scenario_scores={}, persist=False)
        self.assertEqual(old['simulations'], 3000)
        new = forecast(self.league, scenario_scores={}, persist=False)         # constante de volta a 10.000: precisa recalcular
        self.assertEqual(new['simulations'], 10000)
