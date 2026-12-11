"""Relação entre métricas (docs/CALCULOS.md, 9.3 e 9.12). Constantes conferidas contra scipy 1.18 (pearsonr, spearmanr, linregress) fora do projeto;
o IC95% de Fisher foi montado a partir do r do scipy com a fórmula de 9.3."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.db.models import Q
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.models import Profile
from apps.billing.models import Plan, PlanFeature, Subscription
from apps.catalog import models as c
from apps.sofascore.models import ApiCache
from . import stats as st
from .access import FEATURES
from .correlation import _stats


class StatsTests(SimpleTestCase):
    X10 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    Y10 = [2, 1, 4, 3, 7, 8, 6, 10, 9, 12]
    X12 = [1, 2, 2, 3, 4, 4, 4, 5, 6, 7, 8, 9]
    Y12 = [3, 1, 2, 5, 4, 6, 6, 5, 8, 7, 9, 12]

    def test_against_scipy_no_ties(self):
        out = _stats(self.X10, self.Y10)
        self.assertEqual(out['n'], 10)
        self.assertAlmostEqual(out['pearson'], 0.936247, delta=6e-5)
        self.assertAlmostEqual(out['spearman'], 0.927273, delta=6e-5)
        self.assertAlmostEqual(out['pearson_ci'][0], 0.746918, delta=6e-5)
        self.assertAlmostEqual(out['pearson_ci'][1], 0.985145, delta=6e-5)
        self.assertAlmostEqual(out['spearman_ci'][0], 0.704347, delta=6e-5)          # EP do Spearman = √(1,06/(n−3))
        self.assertAlmostEqual(out['spearman_ci'][1], 0.983716, delta=6e-5)
        self.assertAlmostEqual(out['line']['b'], 1.127273, places=5)
        self.assertAlmostEqual(out['line']['a'], 0.0, places=5)
        self.assertTrue(out['low_precision'])                                         # 10 < 30

    def test_against_scipy_with_ties_uses_mid_ranks(self):
        self.assertEqual(st.mid_ranks([10, 20, 20, 30]), [1.0, 2.5, 2.5, 4.0])
        out = _stats(self.X12, self.Y12)
        self.assertAlmostEqual(out['pearson'], 0.922317, delta=6e-5)
        self.assertAlmostEqual(out['spearman'], 0.909747, delta=6e-5)
        self.assertAlmostEqual(out['spearman_ci'][0], 0.692853, delta=6e-5)
        self.assertAlmostEqual(out['spearman_ci'][1], 0.975680, delta=6e-5)
        self.assertAlmostEqual(out['line']['a'], 0.457074, places=5)
        self.assertAlmostEqual(out['line']['b'], 1.136638, places=5)

    def test_perfect_correlation_and_degenerate_interval(self):
        pos = _stats(self.X10, [3 + 2 * x for x in self.X10])
        self.assertEqual((pos['pearson'], pos['spearman']), (1.0, 1.0))
        self.assertEqual(pos['pearson_ci'], [1.0, 1.0])
        neg = _stats(self.X10, [-x for x in self.X10])
        self.assertEqual((neg['pearson'], neg['spearman']), (-1.0, -1.0))

    def test_constant_series_shows_dash_with_reason(self):
        out = _stats([2.0] * 12, list(range(12)))
        self.assertEqual((out['status'], out['pearson'], out['spearman']), ('constante', None, None))
        self.assertIn('X', out['reason'])
        out = _stats(list(range(12)), [1.0] * 12)
        self.assertIn('Y', out['reason'])

    def test_nine_pairs_do_not_compute_and_ten_do(self):
        nine = _stats(self.X10[:9], self.Y10[:9])
        self.assertEqual((nine['status'], nine['pearson'], nine['n']), ('poucos_pares', None, 9))
        self.assertEqual(_stats(self.X10, self.Y10)['status'], 'ok')

    def test_low_precision_flag_and_divergence_warning(self):
        x = list(range(1, 31))
        self.assertFalse(_stats(x, [v * 2 for v in x])['low_precision'])              # n = 30: sem aviso
        self.assertTrue(_stats(x[:29], [v * 2 for v in x[:29]])['low_precision'])     # n = 29: baixa precisão
        # um valor extremo puxa o Pearson e quase não mexe no Spearman: diferença > 0,20
        ys = [1, 2, 3, 4, 5, 6, 7, 8, 9, 100]
        out = _stats(list(range(1, 11)), ys)
        self.assertTrue(out['divergence'], (out['pearson'], out['spearman']))
        self.assertEqual(out['spearman'], 1.0)
        self.assertFalse(_stats(self.X10, self.Y10)['divergence'])


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class CorrelationApiTests(TestCase):
    """Liga de 8 times (56 jogos), placar = (índice do mandante) x (índice do visitante): o time i sempre marca i gols.
    Jogos do T7 em ordem de data: contra T0..T6 fora e contra T0..T6 em casa."""

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='corr@example.com', password='test')
        Profile.objects.create(user=self.user, name='Participante', username='pcorr')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=plan, feature_key=key)
        Subscription.objects.create(user=self.user, plan=plan, status='active', expires_at=timezone.now() + timedelta(days=3))
        self.now = timezone.now()
        self.comp = c.Competition.objects.create(name='Liga C', sofascore_id=700, format='liga')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=701)
        self.teams = [c.Team.objects.create(name=f'Liga C T{t}', sofascore_id=3000 + t) for t in range(8)]
        rows, sid = [], 300000
        for h in range(8):
            for a in range(8):
                if h != a:
                    sid += 1
                    rows.append(c.Match(competition=self.comp, season=self.season, home_team=self.teams[h], away_team=self.teams[a], home_team_name=self.teams[h].name,
                                        away_team_name=self.teams[a].name, home_score=h, away_score=a, status='finished', sofascore_id=sid,
                                        date=self.now - timedelta(days=200 - len(rows)), matchday=len(rows) // 4 + 1))
        c.Match.objects.bulk_create(rows)
        self.t3, self.t7 = self.teams[3], self.teams[7]
        self.t7_games = sorted(c.Match.objects.filter(Q(home_team=self.t7) | Q(away_team=self.t7)), key=lambda g: g.date)

    def post(self, team, x, y, expect=200, **kw):
        body = {'kind': 'teams', 'entities': [str(team.pk)], 'competition': str(self.comp.pk), 'season': '2026', 'last_matches': None,
                'x_metric': x, 'y_metric': y, 'mode': 'game', **kw}
        response = self.client.post('/api/studio/correlation/', body, format='json')
        self.assertEqual(response.status_code, expect, getattr(response, 'data', None))
        return response.data

    def event_stats(self, game, items):
        t7_home = game.home_team_id == self.t7.pk
        rows = [{'key': k, 'name': k, 'homeValue': a if t7_home else b, 'awayValue': b if t7_home else a} for k, a, b in items]
        ApiCache.objects.create(cache_key=f'event-stats:{game.sofascore_id}', kind='event', fetched_at=timezone.now(),
                                payload=[{'period': 'ALL', 'groups': [{'groupName': 'Match overview', 'statisticsItems': rows}]}])

    # -- jogo a jogo -----------------------------------------------------------------------------------------------------------------
    def test_game_by_game_points_vs_goal_difference_matches_scipy(self):
        data = self.post(self.t3, 'goal_diff', 'points')
        p = data['profiles'][0]
        self.assertEqual((p['games'], p['pairs'], p['discarded']), (14, 14, 0))
        self.assertAlmostEqual(p['pearson'], 0.912245, delta=6e-5)                      # scipy: saldo x pontos do T3 contra os 7 rivais, ida e volta
        self.assertAlmostEqual(p['spearman'], 0.866025, delta=6e-5)
        self.assertAlmostEqual(p['pearson_ci'][0], 0.739690, delta=6e-5)
        self.assertAlmostEqual(p['pearson_ci'][1], 0.972242, delta=6e-5)
        self.assertAlmostEqual(p['line']['a'], 1.602740, places=5)
        self.assertAlmostEqual(p['line']['b'], 0.554795, places=5)
        self.assertTrue(p['low_precision'])
        self.assertTrue(data['mechanical'])                                           # pontos × saldo
        self.assertTrue(any('mecânica' in n for n in data['notes']))
        self.assertTrue(any('Correlação não é causa' in n for n in data['notes']))
        self.assertTrue(any('não são independentes' in n for n in data['notes']))
        self.assertEqual(len(p['points']), 14)
        self.assertEqual(data['x']['label'], 'Saldo de gols')
        self.assertEqual(data['y']['label'], 'Pontos no jogo')
        self.assertTrue(data['data_until'])

    def test_constant_series_in_the_api(self):
        p = self.post(self.t3, 'goals_for', 'points')['profiles'][0]                  # o T3 sempre marca 3
        self.assertEqual((p['status'], p['pearson']), ('constante', None))
        self.assertTrue(p['reason'])
        self.assertEqual(len(p['points']), 14)                                        # o gráfico continua

    def test_fewer_than_ten_pairs_only_chart(self):
        p = self.post(self.t7, 'goal_diff', 'points', last_matches=9)['profiles'][0]
        self.assertEqual((p['status'], p['pearson'], p['pairs']), ('poucos_pares', None, 9))
        self.assertEqual(len(p['points']), 9)

    def test_missing_xg_leaves_the_pair_and_reports_coverage(self):
        # 12 jogos com estatísticas (os 2 últimos não), xG só nos 10 primeiros
        xg = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 0.7, 1.2, 1.8, 2.2]
        for i, g in enumerate(self.t7_games[:12]):
            items = [('ballPossession', 50, 50), ('totalShotsOnGoal', 10, 8)]
            if i < 10:
                items.append(('expectedGoals', xg[i], 1.0))
            self.event_stats(g, items)
        p = self.post(self.t7, 'expectedGoals', 'goal_diff')['profiles'][0]
        self.assertEqual((p['games'], p['x_games'], p['y_games'], p['pairs'], p['discarded']), (14, 10, 14, 10, 4))      # "xG em 10 de 14 jogos"
        self.assertAlmostEqual(p['pearson'], -0.402508, delta=6e-5)                     # scipy sobre os 10 pares
        self.assertAlmostEqual(p['spearman'], -0.477084, delta=6e-5)
        self.assertAlmostEqual(p['line']['b'], -1.030014, places=5)
        self.assertEqual(sorted({pt['y'] for pt in p['points']}), sorted({7 - j for j in range(7)}))

    def test_zero_rule_for_counts_and_never_zero_for_rates(self):
        for i, g in enumerate(self.t7_games[:12]):
            items = [('ballPossession', 50, 50), ('totalShotsOnGoal', 10, 8)]
            if i % 2 == 0:
                items.append(('yellowCards', 2, 1))                                    # nos jogos ímpares a chave some: contagem ausente = 0
            self.event_stats(g, items)
        p = self.post(self.t7, 'yellowCards', 'goal_diff')['profiles'][0]
        self.assertEqual((p['pairs'], p['x_games']), (12, 12))                         # 12 jogos com estatística; os 2 sem estatística saem
        self.assertEqual(sorted({pt['x'] for pt in p['points']}), [0.0, 2.0])         # zeros reais entram
        q = self.post(self.t7, 'ballPossession', 'goal_diff')['profiles'][0]
        self.assertEqual(q['pairs'], 12)                                               # taxa: só onde existe

    def test_unfinished_games_are_out(self):
        g = self.t7_games[-1]
        c.Match.objects.filter(pk=g.pk).update(status='scheduled', home_score=0, away_score=0)
        p = self.post(self.t7, 'goal_diff', 'points')['profiles'][0]
        self.assertEqual(p['games'], 13)

    # -- entre times -----------------------------------------------------------------------------------------------------------------
    def test_between_teams_uses_league_means_and_needs_ten_teams(self):
        data = self.post(self.t3, 'goals_for', 'goals_against', mode='teams')
        lg = data['league']
        self.assertEqual((lg['teams'], lg['pairs'], lg['discarded']), (8, 8, 0))
        self.assertEqual(lg['status'], 'poucos_pares')                                 # 8 times: abaixo de 10
        self.assertEqual(data['profiles'], [])
        by = {pt['label']: pt for pt in lg['points']}
        self.assertEqual((by[self.t7.name]['x'], by[self.t7.name]['y']), (7.0, 3.0))   # marca 7; sofre a média de 0..6 = 3
        self.assertTrue(by[self.t3.name]['selected'])
        self.assertFalse(by[self.t7.name]['selected'])

    def test_between_teams_derived_metrics(self):
        lg = self.post(self.t3, 'goal_diff', 'points', mode='teams')['league']
        by = {pt['label']: pt for pt in lg['points']}
        self.assertEqual(by[self.t7.name]['x'], 4.0)                                   # saldo médio: (98 − 42)/14
        self.assertEqual(by[self.t7.name]['y'], 3.0)                                   # ganhou os 14 jogos

    def test_validation_and_permissions(self):
        self.post(self.t3, 'goals_for', 'goals_for', expect=400)                       # mesma métrica nos dois eixos
        self.post(self.t3, 'goals_for', 'points', kind='players', expect=400)          # pontos só para times
        self.post(self.t3, 'goals_for', 'goals_against', kind='players', mode='teams', expect=400)
        self.post(self.t3, 'goals_for', 'goals_against', kind='competitions', expect=400)
        anon = APIClient()
        response = anon.post('/api/studio/correlation/', {}, format='json')
        self.assertIn(response.status_code, (401, 403))
        Subscription.objects.all().delete()
        self.assertEqual(self.client.post('/api/studio/correlation/', {'kind': 'teams', 'entities': [str(self.t3.pk)], 'x_metric': 'goals_for', 'y_metric': 'goals_against'},
                                          format='json').status_code, 403)

    def test_total_shots_alias_is_accepted(self):
        for g in self.t7_games[:12]:
            self.event_stats(g, [('ballPossession', 50, 50), ('totalShotsOnGoal', 10, 8)])
        p = self.post(self.t7, 'totalShotsOnGoal', 'goal_diff')['profiles'][0]
        self.assertEqual((p['pairs'], p['status']), (12, 'constante'))                 # finalizações sempre 10: constante, e a chave foi aceita

    def test_query_ceiling_and_no_writes(self):
        before = (c.Match.objects.count(), ApiCache.objects.count())
        with CaptureQueriesContext(connection) as q:
            self.post(self.t7, 'goal_diff', 'points')
        self.assertLessEqual(len(q), 20, [x['sql'][:80] for x in q.captured_queries])
        with CaptureQueriesContext(connection) as q2:
            self.post(self.t7, 'goal_diff', 'points', mode='teams')
        self.assertLessEqual(len(q2), 15, [x['sql'][:80] for x in q2.captured_queries])
        self.assertFalse([x for x in list(q.captured_queries) + list(q2.captured_queries) if x['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
                          and 'django_session' not in x['sql']])
        self.assertEqual(before, (c.Match.objects.count(), ApiCache.objects.count()))
