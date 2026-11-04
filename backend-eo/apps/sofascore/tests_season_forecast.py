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
