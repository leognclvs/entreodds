"""Etapa 2 do Studio: Rankings (top N por métrica). Valores calculados à mão (docs/CALCULOS.md, seções 9.2 e 9.9)."""
from datetime import datetime, timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.models import Profile
from apps.billing.models import Plan, PlanFeature, Subscription
from apps.catalog import models as c
from .access import FEATURES
from .ranking import RankingInput, ranking


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class RankingTests(TestCase):
    """Liga de 8 times em ida e volta (56 jogos, 14 por time). O time t faz sempre t gols: gols marcados do time t = t (total 14·t).
    Jogadores: o jogador i (0..19) joga os 6 primeiros jogos, 90 min cada, com nota 6 + i/10 e i gols por jogo."""

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='rank@example.com', password='test')
        Profile.objects.create(user=self.user, name='Participante', username='prank')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=self.plan, feature_key=key)
        self.now = timezone.now()
        self.comp = c.Competition.objects.create(name='Liga A', sofascore_id=500, format='liga')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=501)
        self.teams = [c.Team.objects.create(name=f'Liga A T{t}', sofascore_id=1000 + t) for t in range(8)]
        rows, sid = [], 100000
        for h in range(8):
            for a in range(8):
                if h != a:
                    sid += 1
                    rows.append(c.Match(competition=self.comp, season=self.season, home_team=self.teams[h], away_team=self.teams[a], home_team_name=self.teams[h].name,
                                        away_team_name=self.teams[a].name, home_score=h, away_score=a, status='finished', sofascore_id=sid,
                                        date=self.now - timedelta(days=200 - len(rows)), matchday=len(rows) // 4 + 1))
        c.Match.objects.bulk_create(rows)
        self.games = list(c.Match.objects.order_by('date'))

    def premium(self):
        return Subscription.objects.create(user=self.user, plan=self.plan, status='active', expires_at=timezone.now() + timedelta(days=3))

    def body(self, **kw):
        return {'kind': 'teams', 'metric': 'goals_for', 'competition': str(self.comp.pk), 'season': '2026', 'top': 10, **kw}

    def rank(self, **kw):
        return self.client.post('/api/studio/ranking/', self.body(**kw), format='json')

    def stat(self, game, player, rating=None, goals=None, minutes=90, **extra):
        values = {'minutesPlayed': minutes}
        if rating is not None:
            values['rating'] = rating
        if goals is not None:
            values['goals'] = goals
        return c.PlayerMatchStat.objects.create(match=game, player=player, team='home', is_starter=True, minutes_played=minutes, extra_stats=values, **extra)

    def players(self):
        out = []
        for i in range(20):
            p = c.Player.objects.create(name=f'Jogador {i:02d}', team=self.teams[i % 8], position='M', sofascore_id=7000 + i)
            out.append(p)
            for g in self.games[:6]:
                self.stat(g, p, rating=6 + i / 10, goals=i)
        short = c.Player.objects.create(name='Curto', team=self.teams[0], position='M', sofascore_id=7100)
        for g in self.games[:2]:
            self.stat(g, short, rating=9.9, goals=9, minutes=100)                      # 2 jogos / 200 min
        nodata = c.Player.objects.create(name='Sem nota', team=self.teams[0], position='M', sofascore_id=7101)
        for g in self.games[:6]:
            self.stat(g, nodata, minutes=90)                                           # 6 jogos, sem a métrica no JSON
        almost = c.Player.objects.create(name='Quase', team=self.teams[1], position='M', sofascore_id=7102)
        for g in self.games[:5]:
            self.stat(g, almost, rating=9.5, goals=5, minutes=80)                      # 5 jogos / 400 min
        return out, short, nodata, almost

    # -- times, à mão --------------------------------------------------------------------------------------------------
    def test_teams_top_n_by_hand_and_order(self):
        self.premium()
        r = self.rank(top=5).data
        self.assertEqual([i['name'] for i in r['items']], [f'Liga A T{t}' for t in (7, 6, 5, 4, 3)])
        self.assertEqual([i['rank'] for i in r['items']], [1, 2, 3, 4, 5])
        top = r['items'][0]
        self.assertEqual((top['value'], top['average'], top['total'], top['samples'], top['games'], top['coverage']), (7.0, 7.0, 98.0, 14, 14, 1.0))
        self.assertFalse(top['small_sample'])
        self.assertEqual((r['ranked'], r['considered'], r['excluded']), (8, 8, 0))
        low = self.rank(top=5, order='asc').data['items']
        self.assertEqual([i['value'] for i in low], [0.0, 1.0, 2.0, 3.0, 4.0])         # um 0 verdadeiro (time 0 marca 0 gols) é dado, não ausência
        total = self.rank(top=5, mode='total').data['items']
        self.assertEqual([i['value'] for i in total], [98.0, 84.0, 70.0, 56.0, 42.0])
        conceded = self.rank(top=5, metric='goals_against', order='asc').data
        self.assertEqual(conceded['direction'], 'lower')
        self.assertEqual(conceded['items'][0]['name'], 'Liga A T7')                     # (28 − 7)/7 = 3,0: o que menos sofre

    def test_ties_share_rank_alphabetical_and_cut_includes_tie_at_last_position(self):
        self.premium()
        c.Match.objects.filter(home_team=self.teams[5]).update(home_score=6)
        c.Match.objects.filter(away_team=self.teams[5]).update(away_score=6)           # T5 passa a 6 gols, empatado com T6
        r = self.rank(top=10).data['items']
        self.assertEqual([(i['rank'], i['name']) for i in r[:4]], [(1, 'Liga A T7'), (2, 'Liga A T5'), (2, 'Liga A T6'), (4, 'Liga A T4')])   # 1-2-2-4, A→Z
        c.Match.objects.filter(home_team=self.teams[2]).update(home_score=3)
        c.Match.objects.filter(away_team=self.teams[2]).update(away_score=3)           # T2 empata com T3 em 3 gols
        cache.clear()
        listing = self.rank(top=5).data['items']                                       # 5º lugar empatado: os dois aparecem (6 itens)
        self.assertEqual([i['rank'] for i in listing], [1, 2, 2, 4, 5, 5])

    # -- mínimos, dado ausente -------------------------------------------------------------------------------------------
    def test_minimum_sample_floor_and_user_can_only_raise_it(self):
        self.premium()
        r = self.rank(last_matches=4).data                                              # 4 jogos < piso de 5
        self.assertEqual((r['ranked'], r['excluded'], r['excluded_sample'], r['excluded_missing']), (0, 8, 8, 0))
        self.assertEqual(self.rank(last_matches=4, min_games=1).data['ranked'], 0)      # reduzir abaixo do piso não funciona
        self.assertEqual(self.rank(last_matches=4, min_games=1).data['minimums']['games'], 5)
        self.assertEqual(self.rank(min_games=14).data['ranked'], 8)
        self.assertEqual(self.rank(min_games=15).data['ranked'], 0)                    # aumentar funciona
        small = self.rank(last_matches=6).data['items'][0]
        self.assertEqual((small['samples'], small['small_sample']), (6, True))         # 5 a 9 jogos: "amostra pequena"
        self.assertFalse(self.rank(last_matches=10).data['items'][0]['small_sample'])

    def test_missing_metric_is_left_out_never_zero(self):
        self.premium()
        csv = {'results_csv': {'columns': ['HxG', 'AxG']}}
        for g in self.games:
            if g.home_team_id in {t.pk for t in self.teams[:4]} and g.away_team_id in {t.pk for t in self.teams[:4]}:
                g.source_coverage, g.home_xg, g.away_xg = csv, 1.0, 0.5
                g.save()
        r = self.rank(metric='expectedGoals').data
        self.assertEqual((r['ranked'], r['excluded_missing'], r['excluded_sample'], r['considered']), (4, 4, 0, 8))   # T4..T7 sem xG: fora, sem valor 0
        self.assertEqual({i['name'] for i in r['items']}, {f'Liga A T{t}' for t in range(4)})
        self.assertTrue(all(i['value'] == 0.75 and i['samples'] == 6 and i['games'] == 14 for i in r['items']))      # (1,0 em casa + 0,5 fora)/2; 6 de 14 jogos

    def test_games_outside_the_recorte_never_count(self):
        self.premium()
        before = self.rank().data['items']
        t7, t0 = self.teams[7], self.teams[0]
        extra = dict(competition=self.comp, season=self.season, home_team=t7, away_team=t0, home_team_name=t7.name, away_team_name=t0.name, home_score=50, away_score=50, matchday=99)
        c.Match.objects.create(status='scheduled', date=self.now + timedelta(days=3), sofascore_id=900001, **extra)
        c.Match.objects.create(status='scheduled', date=self.now - timedelta(days=30), sofascore_id=900002, source_coverage={'provider_status': {'type': 'postponed'}}, **extra)
        c.Match.objects.create(status='finished', date=self.now - timedelta(days=1), sofascore_id=900003, source_coverage={'result_verified': False}, **extra)
        other = c.Competition.objects.create(name='Outra', sofascore_id=800, format='liga')
        other_season = c.Season.objects.create(competition=other, name='2026', year_start=2026, year_end=2026, sofascore_id=801)
        c.Match.objects.create(competition=other, season=other_season, home_team=t7, away_team=t0, home_team_name='a', away_team_name='b', home_score=60, away_score=0,
                               status='finished', date=self.now, sofascore_id=900004)
        old = c.Season.objects.create(competition=self.comp, name='2025', year_start=2025, year_end=2025, sofascore_id=555)
        c.Match.objects.create(competition=self.comp, season=old, home_team=t7, away_team=t0, home_team_name='a', away_team_name='b', home_score=70, away_score=0,
                               status='finished', date=self.now, sofascore_id=900005)
        cache.clear()
        response = self.rank()
        self.assertEqual(response.data['items'], before)
        last = max(g.date for g in self.games)
        self.assertEqual(datetime.fromisoformat(response.data['data_until']), last)

    # -- jogadores --------------------------------------------------------------------------------------------------
    def test_players_average_minimums_and_missing_metric(self):
        self.premium()
        _, short, nodata, almost = self.players()
        r = self.rank(kind='players', metric='rating', top=5).data
        names = [(i['rank'], i['name']) for i in r['items']]
        self.assertEqual(names, [(1, 'Quase'), (2, 'Jogador 19'), (3, 'Jogador 18'), (4, 'Jogador 17'), (5, 'Jogador 16')])
        best = r['items'][1]
        self.assertAlmostEqual(best['value'], 7.9, places=4)
        self.assertEqual((best['samples'], best['games'], best['minutes'], best['team']), (6, 6, 540, self.teams[19 % 8].name))
        # Ranqueados: os 20 + 'Quase' (5 jogos, 400 min ≥ 300). Fora: 'Curto' (2 jogos/200 min) por amostra e 'Sem nota' por falta de dado.
        self.assertEqual((r['ranked'], r['considered'], r['excluded'], r['excluded_sample'], r['excluded_missing']), (21, 23, 2, 1, 1))
        self.assertEqual(r['minimums'], {'games': 5, 'minutes': 300})
        self.assertNotIn('Sem nota', [i['name'] for i in self.rank(kind='players', metric='rating', top=50).data['items']])
        self.assertNotIn('Curto', [i['name'] for i in self.rank(kind='players', metric='rating', top=50).data['items']])
        self.assertEqual(self.rank(kind='players', metric='rating', min_minutes_total=600).data['ranked'], 0)      # aumentar o mínimo de minutos

    def test_players_per_90_minutes_and_its_450_minute_floor(self):
        self.premium()
        self.players()
        r = self.rank(kind='players', metric='goals', mode='per90', top=5).data
        self.assertEqual([i['name'] for i in r['items']], ['Jogador 19', 'Jogador 18', 'Jogador 17', 'Jogador 16', 'Jogador 15'])
        self.assertAlmostEqual(r['items'][0]['value'], 19.0, places=4)               # 90 · (6 jogos · 19 gols) / 540 min
        self.assertEqual(r['minimums']['minutes'], 450)
        # 'Quase' (400 min) entra na média/total (≥ 300) mas sai do "por 90" (< 450). 'Sem nota' tem estatísticas (minutesPlayed) mas não a chave
        # 'goals': contagem ausente em linha com estatísticas = 0 gols, então ele ENTRA (com 0), em vez de ficar "sem dado".
        self.assertNotIn('Quase', [i['name'] for i in self.rank(kind='players', metric='goals', mode='per90', top=50).data['items']])
        self.assertIn('Quase', [i['name'] for i in self.rank(kind='players', metric='goals', mode='total', top=50).data['items']])
        self.assertEqual(r['excluded_missing'], 0)
        zero = next(i for i in self.rank(kind='players', metric='goals', mode='per90', top=50).data['items'] if i['name'] == 'Sem nota')
        self.assertEqual((zero['value'], zero['samples'], zero['games']), (0.0, 6, 6))
        self.assertEqual(self.rank(kind='players', metric='goals', mode='per90', min_minutes_total=541).data['ranked'], 0)
        self.assertEqual(self.client.post('/api/studio/ranking/', self.body(kind='teams', mode='per90'), format='json').status_code, 400)

    def test_players_last_matches_venue_and_position(self):
        self.premium()
        self.players()
        stat = c.PlayerMatchStat.objects.filter(player__name='Jogador 19').order_by('match__date').first()
        stat.extra_stats = {**stat.extra_stats, 'rating': 1.0}
        stat.save()                                                                    # só o jogo mais antigo vira nota 1,0
        wide = {i['name']: i for i in self.rank(kind='players', metric='rating', top=50).data['items']}
        self.assertAlmostEqual(wide['Jogador 19']['value'], (5 * 7.9 + 1.0) / 6, places=4)
        narrow = {i['name']: i for i in self.rank(kind='players', metric='rating', last_matches=5, top=50).data['items']}
        self.assertAlmostEqual(narrow['Jogador 19']['value'], 7.9, places=4)             # os 5 últimos jogos não incluem o antigo
        self.assertEqual(narrow['Jogador 19']['samples'], 5)
        self.assertEqual(self.rank(kind='players', metric='rating', venue='away', top=50).data['ranked'], 0)       # todos os registros são do mandante
        c.Player.objects.filter(name='Jogador 19').update(position='F')
        cache.clear()
        only_f = self.rank(kind='players', metric='rating', position='F', top=50).data['items']
        self.assertEqual([i['name'] for i in only_f], ['Jogador 19'])

    def test_manual_rows_use_model_fields_like_the_comparator(self):
        self.premium()
        manual = c.Player.objects.create(name='Lançado à mão', team=self.teams[0], position='M', sofascore_id=7200)
        for g in self.games[:6]:
            c.PlayerMatchStat.objects.create(match=g, player=manual, team='home', is_starter=True, minutes_played=90, goals=2, extra_stats={})
        r = self.rank(kind='players', metric='goals', top=10).data
        item = next(i for i in r['items'] if i['name'] == 'Lançado à mão')
        self.assertEqual((item['average'], item['samples']), (2.0, 6))
        analysis = self.client.post('/api/studio/analysis/', {'kind': 'players', 'entities': [str(manual.pk)], 'competition': str(self.comp.pk), 'season': '2026',
                                                              'last_matches': None, 'metric': 'goals'}, format='json').data
        self.assertEqual(next(m['average'] for m in analysis['profiles'][0]['metrics'] if m['key'] == 'goals'), item['average'])

    def test_ranking_matches_the_comparator_averages(self):
        self.premium()
        self.players()
        for kind, metric, ids in (('teams', 'goals_for', [str(t.pk) for t in self.teams]),
                                  ('players', 'rating', [str(p.pk) for p in c.Player.objects.filter(name__startswith='Jogador 1')])):
            items = self.rank(kind=kind, metric=metric, top=50).data['items']
            analysis = self.client.post('/api/studio/analysis/', {'kind': kind, 'entities': ids, 'competition': str(self.comp.pk), 'season': '2026',
                                                                  'last_matches': None, 'metric': metric}, format='json').data
            by_id = {i['id']: i for i in items}
            for profile in analysis['profiles']:
                m = next(x for x in profile['metrics'] if x['key'] == metric)
                self.assertAlmostEqual(by_id[profile['id']]['average'], m['average'], places=3)
                self.assertEqual(by_id[profile['id']]['samples'], m['samples'])

    # -- desempenho, escrita, permissão, validação ----------------------------------------------------------------------------
    def test_query_budget_and_cache(self):
        self.premium()
        self.players()
        for kind, metric, cold_max in (('players', 'rating', 3), ('teams', 'goals_for', 4)):
            params = RankingInput(data=self.body(kind=kind, metric=metric))
            params.is_valid(raise_exception=True)
            cache.clear()
            with CaptureQueriesContext(connection) as cold:
                ranking(params.validated_data)
            self.assertLessEqual(len(cold), cold_max, kind)
            with CaptureQueriesContext(connection) as warm:
                ranking(params.validated_data)
            self.assertEqual(len(warm), 1, kind)                                        # só o carimbo; o resto vem do cache
        # Um jogo novo encerrado invalida a chave sozinho.
        t0, t1 = self.teams[0], self.teams[1]
        c.Match.objects.create(competition=self.comp, season=self.season, home_team=t0, away_team=t1, home_team_name='a', away_team_name='b', home_score=30, away_score=0,
                               status='finished', date=self.now, sofascore_id=910001, matchday=50)
        top = self.rank(top=5, mode='total').data['items'][0]
        self.assertEqual((top['name'], top['total']), ('Liga A T7', 98.0))
        t0_item = next(i for i in self.rank(top=50, mode='total').data['items'] if i['name'] == 'Liga A T0')
        self.assertEqual((t0_item['total'], t0_item['samples']), (30.0, 15))

    def test_query_count_does_not_grow_with_rows(self):
        self.premium()
        self.players()
        params = RankingInput(data=self.body(kind='players', metric='rating'))
        params.is_valid(raise_exception=True)
        cache.clear()
        with CaptureQueriesContext(connection) as small:
            ranking(params.validated_data)
        extra = c.Player.objects.create(name='Extra', team=self.teams[0], position='M', sofascore_id=7300)
        for g in self.games[6:30]:
            self.stat(g, extra, rating=7.0)
        cache.clear()
        with CaptureQueriesContext(connection) as large:
            ranking(params.validated_data)
        self.assertEqual(len(small), len(large))

    def test_endpoint_no_writes_and_permission(self):
        self.assertEqual(self.rank().status_code, 403)                                  # sem plano
        self.premium()
        with CaptureQueriesContext(connection) as queries:
            response = self.rank(top=5)
        self.assertEqual(response.status_code, 200, response.data)
        writes = [q['sql'] for q in queries if q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))]
        self.assertEqual(writes, [])
        self.assertIn('não ajusta pela força dos adversários', ' '.join(response.data['notes']))
        self.assertTrue(response.data['data_until'])

    def test_validation(self):
        self.premium()
        self.assertEqual(self.client.post('/api/studio/ranking/', {'kind': 'teams', 'metric': 'goals_for'}, format='json').status_code, 400)          # sem campeonato
        self.assertEqual(self.rank(top=7).status_code, 400)                                                                                            # N inválido
        self.assertEqual(self.rank(metric='x; drop').status_code, 400)                                                                                 # chave insegura
        self.assertEqual(self.rank(season='2019').status_code, 400)                                                                                    # temporada sem jogos
        self.assertEqual(self.rank(kind='teams', position='M').status_code, 400)
        self.assertEqual(self.rank(last_matches=0).status_code, 400)
