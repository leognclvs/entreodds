"""Etapa 1 do Studio: carga em lote + comparação com a média da liga. Valores calculados à mão (docs/CALCULOS.md, seção 9)."""
import math
from datetime import datetime, timedelta, timezone as dt_timezone
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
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
from .analysis import AnalysisInput, analyze
from .comparison import NOTES, compare_profile, direction


class DirectionTests(SimpleTestCase):
    def test_classification_by_hand(self):
        neutral = ('ballPossession', 'cornerKicks', 'goals_total', 'offsides',
                   # contagens brutas que dependem do estilo de jogo (decisão do usuário) e suas variantes de chave
                   'saves', 'goalkeeperSaves', 'wonTackle', 'interceptionWon', 'accuratePass', 'accuratePasses', 'totalPassToFinalThird', 'duelWon')
        higher = ('goals_for', 'expectedGoals', 'rating', 'goals', 'goalAssist', 'goalsPrevented', 'totalShots', 'totalShotsOnGoal',      # variante segue a irmã
                  'duelWonPercent', 'groundDuelsPercentage', 'aerialDuelsPercentage', 'dribblesPercentage', 'wonTacklePercent', 'passAccuracy')
        lower = ('goals_against', 'fouls', 'yellowCards', 'redCards', 'ownGoals', 'penaltyConceded', 'goalsConceded',
                 'errorLeadToAShot', 'errorsLeadToShot', 'errorsLeadToGoal', 'duelLost', 'aerialLost', 'unsuccessfulTouch')
        for key in neutral:
            self.assertEqual(direction(key), 'neutral', key)
        for key in higher:
            self.assertEqual(direction(key), 'higher', key)
        for key in lower:
            self.assertEqual(direction(key), 'lower', key)

    def test_notes_include_noise_line(self):
        self.assertIn('Diferenças pequenas (z entre −0,5 e +0,5) são ruído: os intervalos de confiança se sobrepõem.', NOTES)
        self.assertEqual(len(NOTES), 4)
        self.assertIn('a chave ausente num jogo com estatísticas conta como 0', ' '.join(NOTES))


class LabelTests(SimpleTestCase):
    def test_former_english_labels_are_in_portuguese(self):
        from apps.catalog.metrics import label
        esperado = {'accurateThroughBall': 'Passes enfiados certos', 'errorsLeadToGoal': 'Erros que levaram a gol', 'penaltySaves': 'Pênaltis defendidos',
                    'kilometersCoveredOutfieldPlayers': 'Distância percorrida (jogadores de linha, km)', 'keeperSaveValue': 'Valor das defesas do goleiro',
                    'goalkeeperValueNormalized': 'Índice do goleiro', 'metersCoveredJoggingKm': 'Distância em trote (km)', 'metersCoveredWalkingKm': 'Distância caminhando (km)',
                    'penaltyMiss': 'Pênaltis perdidos', 'penaltyShootoutGoal': 'Gols em disputa de pênaltis', 'penaltyShootoutMiss': 'Pênaltis perdidos em disputa de pênaltis',
                    'penaltyShootoutSave': 'Pênaltis defendidos em disputa de pênaltis'}
        for chave, texto in esperado.items():
            self.assertEqual(label(chave), texto, chave)


class PositionTests(SimpleTestCase):
    def test_position_by_direction_and_ties(self):
        from .comparison import position
        peers = [1.0, 2.0, 2.0, 3.0, 5.0]
        self.assertEqual(position(5.0, peers, 'goals_for'), (1, False))          # mais é melhor: o maior é o 1º
        self.assertEqual(position(1.0, peers, 'goals_against'), (1, False))      # menos é melhor: o menor é o 1º
        self.assertEqual(position(2.0, peers, 'goals_for'), (3, True))           # empate: posição do primeiro empatado
        self.assertEqual(position(3.0, peers, 'ballPossession'), (2, False))     # neutra: do maior para o menor


class StatsTests(SimpleTestCase):
    VALUES = [2, 4, 4, 4, 5, 5, 7, 9]          # média 5; Σ(x−5)² = 32; σ amostral = √(32/7)

    def test_mean_sd_z_by_hand(self):
        self.assertEqual(st.mean(self.VALUES), 5)
        self.assertAlmostEqual(st.sample_sd(self.VALUES), math.sqrt(32 / 7), places=12)
        self.assertAlmostEqual(st.z_score(9, 5, st.sample_sd(self.VALUES)), 4 / math.sqrt(32 / 7), places=12)   # 1,8708
        self.assertIsNone(st.z_score(3, 3, 0))
        self.assertIsNone(st.sample_sd([1]))

    def test_percentile_mid_rank_with_and_without_ties(self):
        self.assertEqual(st.percentile_mid_rank(9, self.VALUES), 100 * (7 + 0.5) / 8)          # 93,75 (sem empate)
        self.assertEqual(st.percentile_mid_rank(4, self.VALUES), 100 * (1 + 1.5) / 8)          # 31,25 (3 empatados)
        self.assertEqual(st.percentile_mid_rank(2, self.VALUES), 100 * 0.5 / 8)                # menor valor: 6,25
        self.assertEqual(st.percentile_mid_rank(5, [5, 5, 5, 5]), 50)                          # todos iguais

    def test_t_quantiles_and_ci(self):
        for df, expected in ((1, 12.7062), (4, 2.7764), (9, 2.2622), (30, 2.0423), (31, 2.0395), (40, 2.0211), (60, 2.0003), (120, 1.9799)):
            self.assertAlmostEqual(st.t975(df), expected, delta=6e-4, msg=f'df={df}')
        low, high = st.ci95_mean(10, 3, 10)                                                    # n = 10 → df = 9: 10 ± 2,2622 · 3/√10
        half = 2.2622 * 3 / math.sqrt(10)
        self.assertAlmostEqual(low, 10 - half, places=3)
        self.assertAlmostEqual(high, 10 + half, places=3)
        self.assertAlmostEqual(st.ci95_mean(10, 3, 9)[0], 10 - 2.3060, places=3)               # n = 9 → df = 8: t = 2,3060
        self.assertIsNone(st.ci95_mean(10, 3, 1))
        self.assertIsNone(st.ci95_mean(10, None, 9))

    def test_welford_matches_two_pass(self):
        w = st.Welford()
        for x in self.VALUES:
            w.add(x)
        self.assertEqual((w.n, w.mean), (8, 5))
        self.assertAlmostEqual(w.sd(), st.sample_sd(self.VALUES), places=12)


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class ComparisonTests(TestCase):
    """Liga de 8 times em ida e volta (56 jogos, 14 por time). O time t faz sempre t gols, em casa ou fora.
    Logo, gols marcados do time t = t; gols sofridos = (28 − t)/7. Pares: média 3,5; σ amostral = √(42/7) = √6."""
    N = 8

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='cmp@example.com', password='test')
        Profile.objects.create(user=self.user, name='Participante', username='pcmp')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=self.plan, feature_key=key)
        self.comp, self.season, self.teams = self.liga('Liga A', 500, self.N, base_id=1000)
        self.now = timezone.now()

    def liga(self, nome, sid, n, base_id, jogos_por_par=1, season_year=2026):
        comp = c.Competition.objects.create(name=nome, sofascore_id=sid, format='liga')
        season = c.Season.objects.create(competition=comp, name=str(season_year), year_start=season_year, year_end=season_year, sofascore_id=sid + 1)
        teams = [c.Team.objects.create(name=f'{nome} T{t}', sofascore_id=base_id + t) for t in range(n)]
        self.criar_jogos(comp, season, teams, base_id * 100)
        return comp, season, teams

    def criar_jogos(self, comp, season, teams, first_sid, **extra):
        """Ida e volta; o time de índice t faz t gols em qualquer jogo."""
        n, rows, sid = len(teams), [], first_sid
        for h in range(n):
            for a in range(n):
                if h == a:
                    continue
                sid += 1
                rows.append(c.Match(competition=comp, season=season, home_team=teams[h], away_team=teams[a], home_team_name=teams[h].name,
                                    away_team_name=teams[a].name, home_score=h, away_score=a, status='finished', sofascore_id=sid,
                                    date=timezone.now() - timedelta(days=200 - len(rows)), matchday=len(rows) // (n // 2) + 1, **extra))
        c.Match.objects.bulk_create(rows)

    def premium(self):
        return Subscription.objects.create(user=self.user, plan=self.plan, status='active', expires_at=timezone.now() + timedelta(days=3))

    def post(self, team, **kw):
        body = {'kind': 'teams', 'entities': [str(team.pk)], 'competition': str(self.comp.pk), 'season': '2026', 'last_matches': None, 'metric': 'goals_for', **kw}
        return self.client.post('/api/studio/analysis/', body, format='json')

    def comp_of(self, response, key='goals_for', index=0):
        return response.data['profiles'][index]['comparison']['metrics'][key]

    # -- valores à mão ---------------------------------------------------------------------------------------------
    def test_values_calculated_by_hand(self):
        self.premium()
        response = self.post(self.teams[7])
        self.assertEqual(response.status_code, 200, response.data)
        m = self.comp_of(response)
        sd = math.sqrt(6)
        self.assertEqual((m['status'], m['samples'], m['peers']), ('ok', 14, 8))
        self.assertEqual(m['value'], 7.0)
        self.assertEqual(m['peer_mean'], 3.5)
        self.assertAlmostEqual(m['peer_sd'], sd, places=4)
        self.assertAlmostEqual(m['z'], 3.5 / sd, places=4)                       # 1,4289
        self.assertAlmostEqual(m['percentile'], 93.75, delta=0.06)               # 100 · (7 + 0,5)/8
        self.assertEqual(m['ci95'], [7.0, 7.0])                                  # 14 jogos, todos 7 gols: s = 0
        self.assertEqual(m['direction'], 'higher')
        self.assertFalse(m['small_sample'])
        # Gols sofridos: valores (28 − t)/7; o time 7 sofre o MENOS (3,0); sentido "menos é melhor".
        g = self.comp_of(response, 'goals_against')
        self.assertAlmostEqual(g['value'], 3.0, places=4)
        self.assertAlmostEqual(g['peer_mean'], 3.5, places=4)
        self.assertAlmostEqual(g['peer_sd'], sd / 7, places=4)
        self.assertAlmostEqual(g['z'], -3.5 / sd, places=3)
        self.assertAlmostEqual(g['percentile'], 6.25, delta=0.06)
        self.assertEqual(g['direction'], 'lower')
        # A média mostrada na tabela é a mesma usada na comparação.
        table = {x['key']: x['average'] for x in response.data['profiles'][0]['metrics']}
        self.assertEqual(table['goals_for'], m['value'])

    def test_ci_uses_the_profiles_own_variance(self):
        self.premium()
        # Time 7 passa a marcar 7 ou 9 gols alternadamente (jogos em casa = 9): variância própria > 0, e o IC é t(13) · s/√14.
        c.Match.objects.filter(home_team=self.teams[7]).update(home_score=9)
        m = self.comp_of(self.post(self.teams[7]))
        mean = (7 * 7 + 7 * 9) / 14                                              # 8
        s = math.sqrt(sum((x - mean) ** 2 for x in [7] * 7 + [9] * 7) / 13)
        half = 2.1604 * s / math.sqrt(14)
        self.assertAlmostEqual(m['value'], mean, places=4)
        self.assertAlmostEqual(m['ci95'][0], mean - half, delta=2e-3)
        self.assertAlmostEqual(m['ci95'][1], mean + half, delta=2e-3)

    # -- dado ausente, amostra pequena, grupo pequeno -----------------------------------------------------------------
    def test_missing_xg_is_never_zero_and_low_coverage_is_hidden(self):
        self.premium()
        with_xg = {'results_csv': {'columns': ['HxG', 'AxG']}}
        c.Match.objects.update(home_xg=1.0, away_xg=0.5, source_coverage=with_xg)
        games = list(c.Match.objects.filter(home_team=self.teams[7]) | c.Match.objects.filter(away_team=self.teams[7]))
        for g in games[:6]:                                                       # 6 dos 14 jogos do time 7 sem xG
            g.source_coverage = {}
            g.home_xg = g.away_xg = 99                                            # valor que contaminaria a média se virasse dado
            g.save()
        response = self.post(self.teams[7])
        xg = self.comp_of(response, 'expectedGoals')
        self.assertEqual((xg['samples'], xg['games']), (8, 14))
        self.assertEqual(xg['status'], 'cobertura_baixa')                         # 8/14 = 57% < 70%
        self.assertTrue(xg['small_sample'])                                       # 8 < 10 jogos
        self.assertNotIn('percentile', xg)
        table = {x['key']: x for x in response.data['profiles'][0]['metrics']}
        self.assertEqual(table['expectedGoals']['samples'], 8)
        self.assertLess(table['expectedGoals']['average'], 2)                     # 99 não entrou, nenhum zero entrou
        # Um time com 100% de cobertura mantém o xG normalmente (sem variação entre os pares: status próprio).
        other = self.comp_of(self.post(self.teams[0]), 'expectedGoals')
        self.assertIn(other['status'], ('ok', 'sem_variacao'))

    def test_small_sample_warning_and_insufficient_sample(self):
        self.premium()
        m = self.comp_of(self.post(self.teams[7], last_matches=6))
        self.assertEqual((m['status'], m['samples'], m['small_sample']), ('ok', 6, True))
        m = self.comp_of(self.post(self.teams[7], last_matches=4))
        self.assertEqual((m['status'], m['samples']), ('amostra_insuficiente', 4))
        self.assertNotIn('z', m)
        m = self.comp_of(self.post(self.teams[7], last_matches=10))
        self.assertFalse(m['small_sample'])                                       # 10 jogos já não é "pequena"

    def test_small_peer_group_has_no_percentile(self):
        self.premium()
        comp, _, teams = self.liga('Liga B', 700, 5, base_id=2000)                # 5 times < 8
        response = self.client.post('/api/studio/analysis/', {'kind': 'teams', 'entities': [str(teams[4].pk)], 'competition': str(comp.pk),
                                                              'season': '2026', 'last_matches': None, 'metric': 'goals_for'}, format='json')
        m = response.data['profiles'][0]['comparison']['metrics']['goals_for']
        self.assertEqual((m['status'], m['peers']), ('grupo_pequeno', 5))
        self.assertNotIn('peer_mean', m)

    def test_without_competition_or_with_opponent_there_is_no_league_average(self):
        self.premium()
        body = {'kind': 'teams', 'entities': [str(self.teams[7].pk)], 'season': '2026', 'last_matches': None, 'metric': 'goals_for'}
        cmp = self.client.post('/api/studio/analysis/', body, format='json').data['profiles'][0]['comparison']
        self.assertFalse(cmp['available'])
        self.assertIn('campeonato', cmp['reason'])
        self.assertIsNotNone(cmp['data_until'])                                   # a data continua aparecendo
        cmp = self.post(self.teams[7], opponent=str(self.teams[0].pk)).data['profiles'][0]['comparison']
        self.assertFalse(cmp['available'])
        self.assertIn('adversário', cmp['reason'])

    # -- partidas fora do recorte -----------------------------------------------------------------------------------
    def test_games_outside_the_recorte_never_count(self):
        self.premium()
        before = self.comp_of(self.post(self.teams[7]))
        t7, t0 = self.teams[7], self.teams[0]
        extra = dict(competition=self.comp, season=self.season, home_team=t7, away_team=t0, home_team_name=t7.name, away_team_name=t0.name,
                     home_score=50, away_score=50, matchday=99)
        c.Match.objects.create(status='scheduled', date=self.now + timedelta(days=3), sofascore_id=900001, **extra)                 # agendado com placar
        c.Match.objects.create(status='scheduled', date=self.now - timedelta(days=30), sofascore_id=900002,
                               source_coverage={'provider_status': {'type': 'postponed'}}, **extra)                                  # adiado
        c.Match.objects.create(status='finished', date=self.now - timedelta(days=1), sofascore_id=900003,
                               source_coverage={'result_verified': False}, **extra)                                                  # resultado não verificado
        other_comp, other_season, other_teams = self.liga('Outra liga', 800, 3, base_id=3000)
        c.Match.objects.create(competition=other_comp, season=other_season, home_team=t7, away_team=other_teams[0], home_team_name=t7.name,
                               away_team_name='x', home_score=60, away_score=0, status='finished', date=self.now, sofascore_id=900004)  # outra competição
        old_season = c.Season.objects.create(competition=self.comp, name='2025', year_start=2025, year_end=2025, sofascore_id=555)
        c.Match.objects.create(competition=self.comp, season=old_season, home_team=t7, away_team=t0, home_team_name=t7.name, away_team_name=t0.name,
                               home_score=70, away_score=0, status='finished', date=self.now, sofascore_id=900005)                   # outra temporada
        cache.clear()
        response = self.post(t7)
        after = self.comp_of(response)
        for field in ('samples', 'value', 'peer_mean', 'peer_sd', 'z', 'percentile', 'ci95'):
            self.assertEqual(after[field], before[field], field)
        last_game = c.Match.objects.filter(competition=self.comp, season=self.season, sofascore_id__lt=900000).order_by('-date').first().date
        self.assertEqual(datetime.fromisoformat(response.data['data_until']), last_game)                                           # só o último encerrado e verificado
        self.assertEqual(datetime.fromisoformat(response.data['profiles'][0]['comparison']['data_until']), last_game)

    def test_last_matches_filter_is_applied_to_every_peer(self):
        self.premium()
        c.Match.objects.filter(sofascore_id__lt=100000 + 28).update(home_score=30, away_score=30)    # mexe só nos jogos mais antigos

        def esperado(n):
            medias = []
            for team in self.teams:
                games = list(c.Match.objects.filter(home_team=team) | c.Match.objects.filter(away_team=team))
                games.sort(key=lambda g: g.date, reverse=True)
                games = games[:n] if n else games
                medias.append(sum(g.home_score if g.home_team_id == team.pk else g.away_score for g in games) / len(games))
            return sum(medias) / len(medias)
        for n in (6, None):
            m = self.comp_of(self.post(self.teams[7], last_matches=n))
            self.assertAlmostEqual(m['peer_mean'], esperado(n), places=4, msg=f'last_matches={n}')
        self.assertEqual(self.comp_of(self.post(self.teams[7], last_matches=6))['samples'], 6)

    # -- jogadores e campeonatos --------------------------------------------------------------------------------------
    def test_players_use_minimum_games_and_minutes(self):
        self.premium()
        games = list(c.Match.objects.filter(competition=self.comp).order_by('date')[:6])
        players = []
        for i in range(21):                                                       # 21 jogadores; o 21º tem só 200 minutos
            player = c.Player.objects.create(name=f'Jogador {i:02d}', team=self.teams[0], position='M', sofascore_id=7000 + i)
            players.append(player)
            for k, game in enumerate(games if i < 20 else games[:2]):
                c.PlayerMatchStat.objects.create(match=game, player=player, team='home', is_starter=True, minutes_played=90 if i < 20 else 100,
                                                 extra_stats={'rating': 6 + i / 10, 'minutesPlayed': 90 if i < 20 else 100})
        body = {'kind': 'players', 'entities': [str(players[19].pk)], 'competition': str(self.comp.pk), 'season': '2026', 'last_matches': None, 'metric': 'rating'}
        m = self.client.post('/api/studio/analysis/', body, format='json').data['profiles'][0]['comparison']['metrics']['rating']
        ratings = [6 + i / 10 for i in range(20)]                                 # o jogador 20 (200 min) fica de fora dos pares
        mu, sd = sum(ratings) / 20, math.sqrt(sum((x - sum(ratings) / 20) ** 2 for x in ratings) / 19)
        self.assertEqual((m['status'], m['peers'], m['samples']), ('ok', 20, 6))
        self.assertAlmostEqual(m['peer_mean'], mu, places=4)
        self.assertAlmostEqual(m['z'], (7.9 - mu) / sd, places=3)
        self.assertAlmostEqual(m['percentile'], 97.5, delta=0.06)                 # 100 · (19 + 0,5)/20
        body['entities'] = [str(players[20].pk)]                                  # 2 jogos / 200 min: amostra insuficiente
        m = self.client.post('/api/studio/analysis/', body, format='json').data['profiles'][0]['comparison']['metrics']['rating']
        self.assertEqual(m['status'], 'amostra_insuficiente')

    def test_competitions_compare_with_other_competitions(self):
        self.premium()
        comps = []
        for k in range(5):                                                        # 5 campeonatos x 30 jogos; o campeonato k tem k gols por jogo
            comp = c.Competition.objects.create(name=f'Camp {k}', sofascore_id=9000 + k, format='liga')
            season = c.Season.objects.create(competition=comp, name='2026', year_start=2026, year_end=2026, sofascore_id=9100 + k)
            home = c.Team.objects.create(name=f'Casa {k}', sofascore_id=9200 + k)
            away = c.Team.objects.create(name=f'Fora {k}', sofascore_id=9300 + k)
            c.Match.objects.bulk_create([c.Match(competition=comp, season=season, home_team=home, away_team=away, home_team_name='a', away_team_name='b',
                                                 home_score=k, away_score=0, status='finished', sofascore_id=800000 + 100 * k + i,
                                                 date=self.now - timedelta(days=i + 1)) for i in range(30)])
            comps.append(comp)
        body = {'kind': 'competitions', 'entities': [str(comps[4].pk)], 'season': '2026', 'last_matches': None, 'metric': 'goals_total'}
        m = self.client.post('/api/studio/analysis/', body, format='json').data['profiles'][0]['comparison']['metrics']['goals_total']
        # Os 5 campeonatos de 30 jogos e a Liga A (56 jogos; gols do jogo = h + a, média 7,0) formam o grupo.
        values = [0, 1, 2, 3, 4, 7]
        mu = sum(values) / 6
        self.assertEqual((m['status'], m['peers'], m['samples']), ('ok', 6, 30))
        self.assertAlmostEqual(m['peer_mean'], mu, places=4)
        self.assertEqual(m['direction'], 'neutral')

    # -- desempenho, cache, escrita e permissão --------------------------------------------------------------------------
    def test_query_budget_cache_and_invalidation(self):
        self.premium()
        params = {'competition': self.comp.pk, 'season': '2026', 'last_matches': None, 'min_minutes': 0, 'venue': 'all', 'period': 'ALL'}
        with CaptureQueriesContext(connection) as cold:
            compare_profile(params, 'teams', self.teams[7], {})
        self.assertLessEqual(len(cold), 4)                                        # carimbo + partidas + estatísticas de evento
        with CaptureQueriesContext(connection) as warm:
            compare_profile(params, 'teams', self.teams[7], {})
        self.assertEqual(len(warm), 1)                                            # só o carimbo; o resto vem do cache
        # Um jogo novo encerrado muda a chave: recalcula (e mostra o novo jogo).
        t7, t0 = self.teams[7], self.teams[0]
        c.Match.objects.create(competition=self.comp, season=self.season, home_team=t7, away_team=t0, home_team_name=t7.name, away_team_name=t0.name,
                               home_score=14, away_score=0, status='finished', date=self.now, sofascore_id=910001, matchday=50)
        with CaptureQueriesContext(connection) as again:
            out = compare_profile(params, 'teams', t7, {})
        self.assertLessEqual(len(again), 4)
        self.assertEqual(out['metrics']['goals_for']['samples'], 15)

    def test_query_count_does_not_grow_with_games(self):
        self.premium()
        params = {'competition': self.comp.pk, 'season': '2026', 'last_matches': None, 'min_minutes': 0, 'venue': 'all', 'period': 'ALL'}
        cache.clear()
        with CaptureQueriesContext(connection) as small:
            compare_profile(params, 'teams', self.teams[7], {})
        self.criar_jogos(self.comp, self.season, self.teams, 700000)             # mais 56 jogos (mesmos confrontos, outra data)
        cache.clear()
        with CaptureQueriesContext(connection) as large:
            compare_profile(params, 'teams', self.teams[7], {})
        self.assertEqual(len(small), len(large))

    def test_endpoint_batch_load_and_no_writes(self):
        self.premium()
        with CaptureQueriesContext(connection) as queries:
            response = self.post(self.teams[7])
        self.assertEqual(response.status_code, 200)
        writes = [q['sql'] for q in queries if q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))]
        self.assertEqual(writes, [])
        self.assertLessEqual(len(queries), 12)                                    # antes: 1 consulta por jogo e lado (dezenas)
        self.assertIn('Percentil e z não ajustam pela força dos adversários', ' '.join(response.data['comparison_notes']))

    def test_forbidden_without_permission(self):
        self.assertEqual(self.post(self.teams[7]).status_code, 403)

    def test_batch_load_returns_same_values_as_per_game_queries(self):
        """A carga em lote não muda nenhum número do Comparador: confronta com o caminho antigo (1 consulta por partida)."""
        for g in c.Match.objects.all()[:10]:
            ApiCache.objects.create(cache_key=f'event-stats:{g.sofascore_id}', kind='event', fetched_at=timezone.now(), payload=[{
                'period': 'ALL', 'groups': [{'groupName': 'Match overview', 'statisticsItems': [
                    {'key': 'ballPossession', 'name': 'Posse', 'homeValue': 60, 'awayValue': 40}, {'key': 'expectedGoals', 'name': 'xG', 'homeValue': 1.5, 'awayValue': 0.5}]}]}])
        params = AnalysisInput(data={'kind': 'teams', 'entities': [str(t.pk) for t in self.teams], 'competition': str(self.comp.pk), 'season': '2026',
                                     'last_matches': None, 'metric': 'goals_for'})
        params.is_valid(raise_exception=True)
        batched = analyze(params.validated_data)
        from apps.catalog import metrics as catalog_metrics
        original = catalog_metrics.periods
        # Caminho antigo: ignora o cache em lote e consulta o ApiCache partida a partida.
        catalog_metrics.periods = lambda match, stats_cache=None: original(match, None)
        try:
            legacy = analyze(params.validated_data)
        finally:
            catalog_metrics.periods = original
        pick = lambda r: [{m['key']: (m['average'], m['samples']) for m in p['metrics']} for p in r['profiles']]
        self.assertEqual(pick(batched), pick(legacy))
        self.assertTrue(any('expectedGoals' in row for row in pick(batched)))
