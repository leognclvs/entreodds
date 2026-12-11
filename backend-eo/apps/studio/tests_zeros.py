"""Regra de dado ausente das métricas de CONTAGEM (docs/CALCULOS.md, seção 9.10): em jogo com estatísticas, chave ausente de uma contagem validada = 0;
jogo sem nenhuma estatística, e métricas de taxa/nota/modelo (xG, rating, posse), continuam "sem dado"."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.models import Profile
from apps.billing.models import Plan, PlanFeature, Subscription
from apps.catalog import models as c
from apps.sofascore.models import ApiCache
from .access import FEATURES
from .zeros import PLAYER_ZERO_KEYS, TEAM_ZERO_KEYS, absent_rule, has_collected_stats, stats_status


class RuleTests(SimpleTestCase):
    def test_rule_by_metric(self):
        for key in ('yellowCards', 'redCards', 'offsides', 'goalkeeperSaves'):
            self.assertEqual(absent_rule(key, 'teams'), 'zero', key)
        for key in ('goals', 'ownGoals', 'saves', 'fouls', 'totalTackle', 'interceptionWon', 'accuratePass', 'totalPass'):
            self.assertEqual(absent_rule(key, 'players'), 'zero', key)
        # taxa, nota, modelo, posse, percentuais e contagens NÃO validadas seguem "sem dado"
        for key in ('expectedGoals', 'expectedGoalsOnTarget', 'ballPossession', 'duelWonPercent', 'bigChanceScored', 'fouledFinalThird', 'accurateThroughBall', 'kilometersCovered'):
            self.assertEqual(absent_rule(key, 'teams'), 'sem_dado', key)
        for key in ('rating', 'expectedGoals', 'expectedAssists', 'goalAssist', 'wonTackle', 'touches', 'topSpeed'):
            self.assertEqual(absent_rule(key, 'players'), 'sem_dado', key)
        self.assertFalse(TEAM_ZERO_KEYS & {'expectedGoals', 'ballPossession'})
        self.assertFalse(PLAYER_ZERO_KEYS & {'rating', 'expectedGoals'})


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class ZeroRuleTests(TestCase):
    """Liga de 8 times (56 jogos). O time T7 tem 14 jogos: os 4 primeiros com estatísticas completas (amarelos = 2 do T7), os 4 seguintes com
    estatísticas SEM a chave de cartões (ausente = 0) e os 6 últimos sem nenhuma estatística coletada."""

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='zero@example.com', password='test')
        Profile.objects.create(user=self.user, name='Participante', username='pzero')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=plan, feature_key=key)
        Subscription.objects.create(user=self.user, plan=plan, status='active', expires_at=timezone.now() + timedelta(days=3))
        self.now = timezone.now()
        self.comp = c.Competition.objects.create(name='Liga Z', sofascore_id=500, format='liga')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=501)
        self.teams = [c.Team.objects.create(name=f'Liga Z T{t}', sofascore_id=1000 + t) for t in range(8)]
        rows, sid = [], 100000
        for h in range(8):
            for a in range(8):
                if h != a:
                    sid += 1
                    rows.append(c.Match(competition=self.comp, season=self.season, home_team=self.teams[h], away_team=self.teams[a], home_team_name=self.teams[h].name,
                                        away_team_name=self.teams[a].name, home_score=h, away_score=a, status='finished', sofascore_id=sid,
                                        date=self.now - timedelta(days=200 - len(rows)), matchday=len(rows) // 4 + 1))
        c.Match.objects.bulk_create(rows)
        self.t7 = self.teams[7]
        self.t7_games = sorted(c.Match.objects.filter(Q(home_team=self.t7) | Q(away_team=self.t7)), key=lambda g: g.date)
        self.assertEqual(len(self.t7_games), 14)

    def stats(self, game, items):
        """items: [(chave, valor do T7, valor do adversário)]; grava o event-stats do jogo (período ALL)."""
        t7_home = game.home_team_id == self.t7.pk
        rows = [{'key': k, 'name': k, 'homeValue': a if t7_home else b, 'awayValue': b if t7_home else a} for k, a, b in items]
        ApiCache.objects.create(cache_key=f'event-stats:{game.sofascore_id}', kind='event', fetched_at=timezone.now(),
                                payload=[{'period': 'ALL', 'groups': [{'groupName': 'Match overview', 'statisticsItems': rows}]}])

    def build_team_stats(self):
        for i, g in enumerate(self.t7_games[:4]):                                      # estatísticas completas
            items = [('ballPossession', 50, 50), ('totalShotsOnGoal', 12, 9), ('yellowCards', 2, 1), ('redCards', 0, 0)]
            if i < 3:
                items.append(('expectedGoals', float(i + 1), 0.5))                      # xG só em 3 jogos: 1,0 / 2,0 / 3,0
            self.stats(g, items)
        for g in self.t7_games[4:8]:                                                   # estatísticas, mas sem cartões, sem xG e sem a grande chance convertida
            self.stats(g, [('ballPossession', 50, 50), ('totalShotsOnGoal', 10, 10), ('fouls', 10, 10)])
        # os 6 últimos jogos do T7: nenhuma estatística coletada

    def analysis(self, team, metric, **kw):
        body = {'kind': 'teams', 'entities': [str(team.pk)], 'competition': str(self.comp.pk), 'season': '2026', 'last_matches': None, 'metric': metric, **kw}
        response = self.client.post('/api/studio/analysis/', body, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        return response.data['profiles'][0]

    def rank(self, **kw):
        body = {'kind': 'teams', 'metric': 'yellowCards', 'competition': str(self.comp.pk), 'season': '2026', 'top': 50, **kw}
        response = self.client.post('/api/studio/ranking/', body, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    # -- times ----------------------------------------------------------------------------------------------------------------
    def test_team_count_absent_in_game_with_stats_is_zero_and_games_without_stats_stay_out(self):
        self.build_team_stats()
        profile = self.analysis(self.t7, 'yellowCards')
        metrics = {m['key']: m for m in profile['metrics']}
        # 8 jogos com estatísticas (4 com amarelos = 2 e 4 sem a chave = 0); os 6 sem estatísticas ficam fora. Antes da regra: 8/4 = 2,0.
        self.assertEqual((metrics['yellowCards']['samples'], metrics['yellowCards']['total'], metrics['yellowCards']['average']), (8, 8.0, 1.0))
        self.assertEqual(metrics['redCards']['samples'], 8)                               # 0 em todos os 8, e não "sem dado"
        self.assertEqual(metrics['redCards']['average'], 0.0)
        self.assertEqual(profile['matches'], 14)
        chart = [p['value'] for p in profile['series'] if p['value'] is not None]
        self.assertEqual(chart, [2.0] * 4 + [0.0] * 4)                                    # o gráfico mostra o 0, e os 6 jogos sem estatística ficam em branco
        ranked = {i['name']: i for i in self.rank()['items']}
        top = ranked[self.t7.name]
        self.assertEqual((top['value'], top['samples'], top['games']), (1.0, 8, 14))

    def test_xg_and_unvalidated_counts_missing_are_never_zero(self):
        self.build_team_stats()
        metrics = {m['key']: m for m in self.analysis(self.t7, 'expectedGoals')['metrics']}
        self.assertEqual(metrics['expectedGoals']['samples'], 3)                           # só os 3 jogos com xG
        self.assertEqual(metrics['expectedGoals']['average'], 2.0)                         # (1 + 2 + 3)/3, e não 6/8 = 0,75
        self.assertEqual(metrics['ballPossession']['samples'], 8)                          # posse: taxa, só onde existe
        self.assertNotIn('bigChanceScored', metrics)                                       # contagem NÃO validada: ausente continua "sem dado"
        r = self.rank(metric='expectedGoals')
        # Ninguém chega a 5 jogos com xG: os 4 times com xG em poucos jogos saem por amostra e os 4 sem xG nenhum saem por falta de dado (nunca com 0).
        self.assertEqual((r['ranked'], r['excluded_sample'], r['excluded_missing']), (0, 4, 4))

    def test_absent_rule_is_reported_by_comparison_and_ranking(self):
        self.build_team_stats()
        cmp = self.analysis(self.t7, 'yellowCards')['comparison']['metrics']
        self.assertEqual(cmp['yellowCards']['absent_rule'], 'zero')
        self.assertEqual((cmp['yellowCards']['samples'], cmp['yellowCards']['games']), (8, 14))
        self.assertEqual(cmp['expectedGoals']['absent_rule'], 'sem_dado')
        self.assertEqual(cmp['ballPossession']['absent_rule'], 'sem_dado')
        self.assertEqual(self.rank()['absent_rule'], 'zero')
        self.assertEqual(self.rank(metric='expectedGoals')['absent_rule'], 'sem_dado')

    def test_rule_does_not_touch_first_and_second_half_periods(self):
        self.build_team_stats()
        metrics = {m['key'] for m in self.analysis(self.t7, 'yellowCards', period='1ST')['metrics']}
        self.assertNotIn('yellowCards', metrics)                                           # período: sem preenchimento

    def test_csv_only_games_are_not_filled(self):
        # Jogo só com colunas de CSV (sem event-stats): o bloco "Estatísticas publicadas" não é coleta de estatísticas.
        game = self.t7_games[0]
        game.source_coverage = {'results_csv': {'columns': ['HY', 'AY']}}
        game.home_yellow_cards = game.away_yellow_cards = 1
        game.save()
        self.assertFalse(has_collected_stats(game))
        metrics = {m['key'] for m in self.analysis(self.t7, 'yellowCards')['metrics']}
        self.assertNotIn('offsides', metrics)

    # -- jogadores --------------------------------------------------------------------------------------------------------------
    def stat(self, game, player, minutes=90, **values):
        extra = ({'minutesPlayed': minutes} if minutes is not None else {}) | values
        return c.PlayerMatchStat.objects.create(match=game, player=player, team='home', is_starter=True, minutes_played=90, extra_stats=extra)

    def test_player_who_never_scored_appears_with_zero_and_row_without_stats_stays_out(self):
        games = list(c.Match.objects.order_by('date')[:6])
        never = c.Player.objects.create(name='Nunca marcou', team=self.teams[0], position='M', sofascore_id=7001)
        scorer = c.Player.objects.create(name='Artilheiro', team=self.teams[0], position='F', sofascore_id=7002)
        nostats = c.Player.objects.create(name='Sem estatísticas', team=self.teams[0], position='M', sofascore_id=7003)
        norating = c.Player.objects.create(name='Sem nota', team=self.teams[0], position='M', sofascore_id=7004)
        for g in games:
            self.stat(g, never, rating=7.0)                       # estatísticas, sem a chave "goals" (omitida) e sem "ownGoals"
            self.stat(g, scorer, rating=7.5, goals=2)
            self.stat(g, nostats, minutes=None, rating=6.0)       # linha SEM estatísticas coletadas (sem minutesPlayed no JSON)
            self.stat(g, norating, goals=1)                       # estatísticas, mas sem nota: nota continua "sem dado"
        body = {'kind': 'players', 'metric': 'goals', 'competition': str(self.comp.pk), 'season': '2026', 'top': 50}
        r = self.client.post('/api/studio/ranking/', body, format='json').data
        by = {i['name']: i for i in r['items']}
        self.assertEqual((by['Nunca marcou']['value'], by['Nunca marcou']['samples'], by['Nunca marcou']['games']), (0.0, 6, 6))
        self.assertEqual(by['Artilheiro']['value'], 2.0)
        self.assertNotIn('Sem estatísticas', by)                  # sem estatísticas: fica fora (sem dado), não entra com 0
        self.assertEqual((r['excluded_missing'], r['absent_rule']), (1, 'zero'))
        per90 = {i['name']: i for i in self.client.post('/api/studio/ranking/', {**body, 'mode': 'per90'}, format='json').data['items']}
        self.assertEqual(per90['Nunca marcou']['value'], 0.0)
        self.assertAlmostEqual(per90['Artilheiro']['value'], 2.0, places=4)               # 90 · 12 gols / 540 min
        self.assertEqual(per90['Nunca marcou']['minutes'], 540)                           # minutos de TODOS os jogos com estatísticas
        rating = self.client.post('/api/studio/ranking/', {**body, 'metric': 'rating'}, format='json').data
        self.assertNotIn('Sem nota', [i['name'] for i in rating['items']])                # rating ausente: "sem dado", nunca 0
        self.assertEqual(rating['absent_rule'], 'sem_dado')
        # O Comparador chega ao mesmo número.
        profile = self.client.post('/api/studio/analysis/', {'kind': 'players', 'entities': [str(never.pk)], 'competition': str(self.comp.pk), 'season': '2026',
                                                             'last_matches': None, 'metric': 'goals'}, format='json').data['profiles'][0]
        goals = next(m for m in profile['metrics'] if m['key'] == 'goals')
        self.assertEqual((goals['samples'], goals['average'], goals['total']), (6, 0.0, 0.0))

    def test_ranking_and_comparator_agree_for_zero_filled_metrics(self):
        self.build_team_stats()
        ranked = {i['id']: i for i in self.rank(top=50)['items']}
        profile = self.analysis(self.t7, 'yellowCards')
        m = next(x for x in profile['metrics'] if x['key'] == 'yellowCards')
        self.assertEqual(ranked[profile['id']]['average'], m['average'])
        self.assertEqual(ranked[profile['id']]['samples'], m['samples'])

    # -- jogo parcial, apelido de finalizações e telas públicas -----------------------------------------------------------------
    def test_partial_stats_game_does_not_fill_zero(self):
        self.build_team_stats()
        for g in self.t7_games[8:10]:                                                      # bloco parcial: tem posse, mas não tem finalizações
            self.stats(g, [('ballPossession', 50, 50), ('fouls', 10, 10)])
        self.assertEqual([stats_status(g) for g in (self.t7_games[0], self.t7_games[8], self.t7_games[13])], ['completo', 'parcial', 'sem'])
        metrics = {m['key']: m for m in self.analysis(self.t7, 'yellowCards')['metrics']}
        self.assertEqual(metrics['yellowCards']['samples'], 8)                             # os 2 jogos parciais NÃO viram 0: continuam fora
        self.assertEqual(metrics['redCards']['samples'], 8)
        self.assertEqual(metrics['ballPossession']['samples'], 10)                         # posse (taxa) segue valendo onde existe

    def test_total_shots_is_alias_of_total_shots_on_goal_for_teams_and_competitions(self):
        self.build_team_stats()
        by_alias = {m['key']: m for m in self.analysis(self.t7, 'totalShots')['metrics']}
        by_data_key = {m['key']: m for m in self.analysis(self.t7, 'totalShotsOnGoal')['metrics']}
        self.assertEqual((by_alias['totalShots']['samples'], by_alias['totalShots']['average']), (8, 11.0))      # 4 jogos com 12 e 4 com 10
        self.assertEqual(by_alias['totalShots'], by_data_key['totalShots'])                                      # a chave da fonte também é aceita
        self.assertNotIn('totalShotsOnGoal', by_alias)                                                           # sem linha duplicada
        self.assertEqual(by_alias['totalShots']['label'], 'Finalizações')
        self.assertEqual(self.rank(metric='totalShotsOnGoal')['metric'], 'totalShots')
        comp = self.client.post('/api/studio/analysis/', {'kind': 'competitions', 'entities': [str(self.comp.pk)], 'season': '2026', 'last_matches': None,
                                                          'metric': 'totalShots'}, format='json')
        self.assertEqual(comp.status_code, 200, comp.data)

    def test_public_team_profile_uses_the_same_zero_rule(self):
        self.build_team_stats()
        body = self.client.get(f'/api/catalog/profiles/teams/{self.t7.pk}/', {'season': str(self.season.pk)})
        self.assertEqual(body.status_code, 200)
        group = next(g for g in body.data['groups'] if g['season'] == str(self.season.pk))
        metrics = {m['key']: m for m in group['metrics']}
        self.assertEqual((metrics['yellowCards']['samples'], metrics['yellowCards']['average']), (8, 1.0))
        self.assertEqual(metrics['ballPossession']['samples'], 8)                          # taxa: inalterada
        self.assertEqual(metrics['expectedGoals']['samples'], 3)                           # xG: só onde existe

    def test_public_player_profile_zero_rule(self):
        p = c.Player.objects.create(name='Perfil Publico', team=self.teams[0], position='F', sofascore_id=7100)
        for i, g in enumerate(c.Match.objects.order_by('date')[:4]):
            self.stat(g, p, rating=7.0, **({'goals': 1} if i == 0 else {}))
        body = self.client.get(f'/api/catalog/profiles/players/{p.pk}/')
        self.assertEqual(body.status_code, 200)
        metrics = {m['key']: m for g in body.data['groups'] for m in g['metrics']}
        self.assertEqual((metrics['goals']['samples'], metrics['goals']['total']), (4, 1.0))           # 3 jogos sem a chave valem 0
        self.assertEqual(metrics['rating']['samples'], 4)
