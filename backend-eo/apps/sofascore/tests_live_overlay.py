from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.utils import timezone
from apps.catalog import models as c
from .models import ApiCache, TrackedLeague
from .live_overlay import provisional_standings, match_header
from .transform import standings


@override_settings(SOFASCORE_OFFLINE=True, CATALOG_ALLOWED_SEASONS=((325, 87678),))
class LiveOverlayTests(TestCase):
    def setUp(self):
        self.logo_patch = patch('apps.sofascore.transform.team_logo_url', return_value='')
        self.logo_patch.start()
        self.addCleanup(self.logo_patch.stop)
        self.competition = c.Competition.objects.create(name='Brasileirão', sofascore_id=325, format_config={'tiebreak_criteria': ['points', 'wins', 'goal_diff', 'goals_for']})
        self.season = c.Season.objects.create(name='2026', year_start=2026, year_end=2026, competition=self.competition, sofascore_id=87678)
        self.league = TrackedLeague.objects.create(name='Brasileirão', tournament_id=325, season_id=87678, slug='brasil')
        self.home = c.Team.objects.create(name='Chapecoense', sofascore_id=21845)
        self.away = c.Team.objects.create(name='Mirassol', sofascore_id=21982)
        self.other = c.Team.objects.create(name='Outro', sofascore_id=999)
        self.game(self.home, self.other, 2, 0, 10)
        self.game(self.other, self.away, 0, 1, 11)
        self.current = self.game(self.home, self.away, 0, 0, 12, 'scheduled')
        now = timezone.now()
        self.event = {'id': 12, 'homeTeam': {'id': 21845, 'name': 'Chapecoense'}, 'awayTeam': {'id': 21982, 'name': 'Mirassol'}, 'homeScore': {'current': 1}, 'awayScore': {'current': 0}, 'status': {'type': 'inprogress', 'code': 6}, 'time': {'initial': 0, 'currentPeriodStartTimestamp': now.timestamp()-28*60}, 'season': {'id': 87678}, 'tournament': {'uniqueTournament': {'id': 325}}, 'roundInfo': {'round': 3}, '_live_confirmed_at': now.isoformat()}
        self.live = ApiCache.objects.create(cache_key='live', kind='live', fetched_at=now, payload=[self.event])
        self.raw_rows = [dict(position=i+1, team={'id': team.sofascore_id, 'name': team.name}, matches=played, wins=wins, draws=0, losses=played-wins, points=wins*3, scoresFor=gf, scoresAgainst=ga) for i, (team, played, wins, gf, ga) in enumerate([(self.home, 1, 1, 2, 0), (self.away, 1, 1, 1, 0), (self.other, 2, 0, 0, 3)])]
        self.table = ApiCache.objects.create(cache_key='standings:325:87678', kind='standings', fetched_at=now-timedelta(minutes=30), payload=[{'rows': self.raw_rows}])
        scheduled = deepcopy(self.event)
        scheduled['status'] = {'type': 'notstarted'}
        scheduled['homeScore'], scheduled['awayScore'] = {'current': 0}, {'current': 0}
        ApiCache.objects.create(cache_key='fixtures:325:87678', kind='fixtures', fetched_at=now-timedelta(minutes=30), payload=[scheduled])

    def game(self, home, away, hg, ag, eid, status='finished'):
        return c.Match.objects.create(competition=self.competition, season=self.season, home_team=home, away_team=away, home_team_name=home.name, away_team_name=away.name, home_score=hg, away_score=ag, sofascore_id=eid, date=timezone.now()-timedelta(days=3), status=status)

    def test_live_table_adds_current_result_without_changing_saved_history(self):
        rows = provisional_standings(standings(self.table.payload), self.league)
        home, away = [next(r for r in rows if r['team_id'] == str(t.sofascore_id)) for t in (self.home, self.away)]
        self.assertEqual((home['played'], home['wins'], home['points'], home['goals_for']), (2, 2, 6, 3))
        self.assertEqual((away['played'], away['losses'], away['points'], away['goals_against']), (2, 1, 3, 1))
        self.assertEqual(home['live']['result'], 'win')
        self.assertEqual(away['live']['result'], 'loss')
        self.table.refresh_from_db()
        self.current.refresh_from_db()
        self.assertEqual(self.table.payload[0]['rows'][0]['points'], 3)
        self.assertEqual(self.current.status, 'scheduled')

    def test_knockout_matches_never_count_in_the_points_table(self):
        # Quartas de final (rodada nomeada) entre os mesmos times não podem somar na tabela da primeira fase.
        self.game(self.home, self.away, 3, 0, 50)
        ApiCache.objects.create(cache_key='json-round:325:87678:27:quarterfinals', kind='json-round', fetched_at=timezone.now(), payload=[{'id': 50}])
        rows = provisional_standings(standings(self.table.payload), self.league)
        home = next(r for r in rows if r['team_id'] == str(self.home.sofascore_id))
        self.assertEqual((home['played'], home['wins'], home['goals_for']), (2, 2, 3))  # 1 do provedor + o jogo ao vivo; sem as quartas

    def test_provider_live_values_are_replaced_instead_of_counted_twice(self):
        data = standings(self.table.payload)
        data[0].update(played=2, wins=2, goals_for=3, points=6)
        data[1].update(played=2, losses=1, goals_against=1, points=3)
        rows = provisional_standings(data, self.league)
        home = next(r for r in rows if r['team_id'] == '21845')
        self.assertEqual((home['played'], home['wins'], home['points']), (2, 2, 6))
        self.event['awayScore']['current'] = 1
        self.live.payload = [self.event]
        self.live.save()
        corrected = provisional_standings(data, self.league)
        home = next(r for r in corrected if r['team_id'] == '21845')
        self.assertEqual((home['played'], home['wins'], home['draws'], home['points']), (2, 1, 1, 4))
        self.assertEqual(home['live']['result'], 'draw')

    def test_fixture_list_and_catalog_detail_share_the_live_snapshot(self):
        listing = self.client.get('/api/sofascore/leagues/brasil/fixtures/').json()['data'][0]
        detail = self.client.get('/api/sofascore/fixtures/12/').json()['data']['match']
        uuid_detail = self.client.get(f'/api/sofascore/fixtures/{self.current.pk}/').json()['data']['match']
        for item in (listing, detail, uuid_detail):
            self.assertEqual((item['status'], item['home_score'], item['away_score']), ('live', 1, 0))
            self.assertEqual(item['live_time'], '28′')

    def test_scheduled_catalog_entry_gets_live_prediction(self):
        from apps.predictions.tests_inplay import base
        from .match_predictions import prediction_for_match
        with patch('apps.sofascore.match_predictions.gerar_previsao_partida', return_value=base()):
            prediction = prediction_for_match(self.current)
        self.assertEqual(prediction['mode'], 'live')
        self.assertEqual(prediction['live_context']['home_score'], 1)

    def test_new_live_match_opens_before_catalog_projection_finishes(self):
        self.current.delete()
        response = self.client.get('/api/sofascore/fixtures/12/')
        self.assertEqual(response.status_code, 200)
        match = response.json()['data']['match']
        self.assertEqual((match['status'], match['home_score'], match['away_score']), ('live', 1, 0))

    def test_finished_header_updates_stale_fixture_list_and_detail(self):
        self.live.payload = []
        self.live.save()
        ended = {**self.event, 'status': {'type': 'finished'}}
        ApiCache.objects.create(cache_key='event:12', kind='event', payload=ended, fetched_at=timezone.now())
        listing = self.client.get('/api/sofascore/leagues/brasil/fixtures/').json()['data'][0]
        self.assertEqual(listing['status'], 'finished')
        self.assertEqual(match_header(self.current)['status']['type'], 'finished')

    def test_final_result_remains_in_table_after_live_marker_disappears(self):
        # The retained live feed may lag behind the confirmed catalogue result.
        self.current.status, self.current.home_score = 'finished', 1
        self.current.save()
        rows = provisional_standings(standings(self.table.payload), self.league)
        home = next(r for r in rows if r['team_id'] == '21845')
        self.assertEqual((home['played'], home['wins'], home['points']), (2, 2, 6))
        self.assertNotIn('live', home)

    def test_later_group_matches_do_not_change_first_phase_totals(self):
        rows = standings(self.table.payload)
        for row in rows:
            row.update(group='Primeira fase', phase='Primeira fase')
        second_phase = deepcopy(rows[:2])
        for row in second_phase:
            row.update(group='Grupo A', phase='Segunda fase', played=0, wins=0, draws=0, losses=0, points=0, goals_for=0, goals_against=0, goal_diff=0)
        self.event['tournament']['name'] = 'Brasileiro Group A'
        self.live.payload = [self.event]
        self.live.save()
        self.current.group_name = 'Grupo A'
        self.current.save()
        result = provisional_standings(rows + second_phase, self.league)
        first = next(row for row in result if row['team_id'] == '21845' and row['phase'] == 'Primeira fase')
        second = next(row for row in result if row['team_id'] == '21845' and row['phase'] == 'Segunda fase')
        self.assertEqual((first['played'], first['points']), (1, 3))
        self.assertNotIn('live', first)
        self.assertEqual((second['played'], second['points']), (1, 3))
        self.assertIn('live', second)
