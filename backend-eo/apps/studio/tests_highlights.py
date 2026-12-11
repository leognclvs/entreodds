"""Sequências e cartões de destaque (docs/CALCULOS.md, 9.4 e 9.11): bordas das sequências, empates, mínimos, regra de contagem ausente = 0, desempenho."""
from datetime import datetime, timedelta, timezone as dt_timezone
from types import SimpleNamespace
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
from .access import FEATURES
from .highlights import team_sequences

T = 'time'
BASE = datetime(2026, 3, 1, tzinfo=dt_timezone.utc)


def game(day, gf, ga, home=True, status='finished', matchday=None, pk=None, team=T):
    """Jogo do time T: gf/ga do ponto de vista dele; gf = None = sem placar (adiado)."""
    hs, as_ = (gf, ga) if home else (ga, gf)
    return SimpleNamespace(pk=pk or f'g{day:02d}', date=BASE + timedelta(days=day), matchday=matchday, status=status, home_score=hs, away_score=as_,
                           home_team_id=team if home else 'outro', away_team_id='outro' if home else team)


def seq(out, key):
    return next(i for i in out['items'] if i['key'] == key)


class SequenceTests(SimpleTestCase):
    # (gols marcados, gols sofridos): 2-0 V, 1-0 V, 0-1 D, 1-1 E, 3-1 V, 1-0 V, 2-1 V
    GAMES = [game(1, 2, 0), game(2, 1, 0), game(3, 0, 1), game(4, 1, 1), game(5, 3, 1, home=False), game(6, 1, 0), game(7, 2, 1)]

    def lengths(self, out, key):
        s = seq(out, key)
        return s['current']['length'], s['best']['length']

    def test_each_sequence_by_hand(self):
        out = team_sequences(T, self.GAMES)
        self.assertEqual(out['games'], 7)
        self.assertEqual(self.lengths(out, 'wins'), (3, 3))              # jogos 5, 6 e 7
        self.assertEqual(self.lengths(out, 'unbeaten'), (4, 4))          # a derrota do jogo 3 quebra; E V V V
        self.assertEqual(self.lengths(out, 'winless'), (0, 2))           # D E; o último jogo foi vitória
        self.assertEqual(self.lengths(out, 'losses'), (0, 1))
        self.assertEqual(self.lengths(out, 'clean_sheets'), (0, 2))      # jogos 1 e 2; o 7 sofreu gol
        self.assertEqual(self.lengths(out, 'scoring'), (4, 4))           # o 0 x 1 quebra
        self.assertEqual(self.lengths(out, 'over_2_5'), (1, 1))          # só 5 (4 gols) e 7 (3 gols), separados pelo 1 x 0

    def test_dates_and_tie_between_blocks_picks_the_most_recent(self):
        out = team_sequences(T, self.GAMES)
        wins = seq(out, 'wins')
        self.assertEqual((wins['best']['start'][:10], wins['best']['end'][:10]), ('2026-03-06', '2026-03-08'))
        over = seq(out, 'over_2_5')
        self.assertEqual(over['best']['start'][:10], '2026-03-08')       # dois blocos de 1: vale o mais recente
        self.assertEqual(seq(out, 'losses')['current'], {'length': 0, 'start': None, 'end': None})

    def test_postponed_and_unfinished_do_not_break_or_count(self):
        games = [game(1, 1, 0), game(2, None, None, status='scheduled'), game(3, 2, 0), game(4, 1, 0, status='live')]
        out = team_sequences(T, games)
        self.assertEqual(out['games'], 2)                                # só os 2 encerrados com placar
        self.assertEqual(self.lengths(out, 'wins'), (2, 2))              # o adiado entre eles não quebra
        self.assertEqual(out['data_until'][:10], '2026-03-04')

    def test_same_date_is_ordered_by_round(self):
        # Mesma data: a rodada 1 (vitória, pk "z") vem antes da rodada 2 (derrota, pk "a"), embora o pk diga o contrário.
        games = [game(1, 0, 1, matchday=2, pk='a'), game(1, 1, 0, matchday=1, pk='z')]
        out = team_sequences(T, games)
        self.assertEqual(self.lengths(out, 'wins'), (0, 1))              # termina na derrota
        self.assertEqual(self.lengths(out, 'losses'), (1, 1))

    def test_empty_series_and_other_team_games_ignored(self):
        out = team_sequences(T, [])
        self.assertEqual((out['games'], out['data_until']), (0, None))
        self.assertTrue(all(i['current']['length'] == 0 and i['best']['length'] == 0 for i in out['items']))
        alheio = [game(1, 1, 0, team='outro-time')]
        self.assertEqual(team_sequences(T, alheio)['games'], 0)

    def test_zero_length_is_valid_and_single_game(self):
        out = team_sequences(T, [game(1, 0, 0)])
        self.assertEqual(self.lengths(out, 'clean_sheets'), (1, 1))
        self.assertEqual(self.lengths(out, 'wins'), (0, 0))
        self.assertEqual(self.lengths(out, 'unbeaten'), (1, 1))


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class HighlightApiTests(TestCase):
    """Liga de 8 times (56 jogos), placar = (índice do mandante) x (índice do visitante). T7 vence todos os 14 jogos e marca 7 em cada um."""

    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='high@example.com', password='test')
        Profile.objects.create(user=self.user, name='Participante', username='phigh')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=plan, feature_key=key)
        Subscription.objects.create(user=self.user, plan=plan, status='active', expires_at=timezone.now() + timedelta(days=3))
        self.now = timezone.now()
        self.comp = c.Competition.objects.create(name='Liga H', sofascore_id=600, format='liga')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=601)
        self.teams = [c.Team.objects.create(name=f'Liga H T{t}', sofascore_id=2000 + t) for t in range(8)]
        rows, sid = [], 200000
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

    def highlights(self, **kw):
        body = {'competition': str(self.comp.pk), 'season': '2026', **kw}
        response = self.client.post('/api/studio/highlights/', body, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def card(self, data, key):
        return next(c_ for c_ in data['cards'] if c_['key'] == key)

    def event_stats(self, game, items):
        t7_home = game.home_team_id == self.t7.pk
        rows = [{'key': k, 'name': k, 'homeValue': a if t7_home else b, 'awayValue': b if t7_home else a} for k, a, b in items]
        ApiCache.objects.create(cache_key=f'event-stats:{game.sofascore_id}', kind='event', fetched_at=timezone.now(),
                                payload=[{'period': 'ALL', 'groups': [{'groupName': 'Match overview', 'statisticsItems': rows}]}])

    # -- cartões de placar ----------------------------------------------------------------------------------------------------
    def test_score_based_cards_and_ties_show_all_tied(self):
        data = self.highlights()
        self.assertEqual((data['games'], data['teams']), (56, 8))
        attack = self.card(data, 'best_attack')
        self.assertEqual((attack['value'], [o['name'] for o in attack['owners']]), (7.0, [self.t7.name]))      # 98 gols em 14 jogos
        defense = self.card(data, 'best_defense')
        self.assertEqual(defense['value'], 3.0)                                                                  # T7 sofre 42 em 14
        self.assertEqual([o['name'] for o in defense['owners']], [self.t7.name])
        clean = self.card(data, 'clean_sheets')
        self.assertEqual(clean['value'], 2.0)                                                                    # T1..T7 têm 2 cada: empate mostra os 7
        self.assertEqual(sorted(o['name'] for o in clean['owners']), sorted(t.name for t in self.teams[1:]))
        home, away = self.card(data, 'home_points'), self.card(data, 'away_points')
        self.assertEqual((home['value'], away['value']), (100.0, 100.0))                                         # T7 ganha 7 de 7 em casa e 7 de 7 fora
        self.assertEqual(data['data_until'][:10], (self.now - timedelta(days=200 - 55)).date().isoformat())

    def test_minimum_games_hides_the_card_instead_of_showing_a_weak_number(self):
        data = self.highlights(last_matches=4)                          # 4 jogos por time: abaixo do mínimo de 5
        for key in ('best_attack', 'best_defense', 'clean_sheets', 'home_points', 'away_points'):
            card = self.card(data, key)
            self.assertFalse(card['available'], key)
            self.assertIn('reason', card)

    def test_home_points_needs_five_home_games(self):
        # Cada time joga 7 em casa e 7 fora: com last_matches=8, entram 8 jogos mais recentes (nem sempre 5 em casa); o mínimo de mando é aplicado por mando.
        data = self.highlights(last_matches=8)
        for key in ('home_points', 'away_points'):
            card = self.card(data, key)
            if card['available']:
                self.assertTrue(all(o['games'] >= 5 for o in card['owners']))

    # -- cartões que usam estatísticas -----------------------------------------------------------------------------------------
    def test_cards_without_data_say_why(self):
        data = self.highlights()
        for key in ('best_xg', 'most_yellow', 'most_red', 'most_fouls', 'top_scorer', 'best_rating'):
            card = self.card(data, key)
            self.assertFalse(card['available'], key)                    # nenhum jogo tem estatística, nenhum jogador tem linha
            self.assertTrue(card['reason'])

    def test_xg_needs_70_percent_coverage_and_cards_use_zero_rule(self):
        for i, g in enumerate(self.t7_games):
            items = [('ballPossession', 50, 50), ('totalShotsOnGoal', 10, 8), ('fouls', 12, 10)]
            if i % 2 == 0:
                items.append(('yellowCards', 3, 1))                     # nos outros 7 jogos a chave some: contagem ausente = 0
            if i < 5:
                items.append(('expectedGoals', 2.0, 1.0))               # xG em 5 de 14 jogos (36%)
            self.event_stats(g, items)
        data = self.highlights()
        self.assertFalse(self.card(data, 'best_xg')['available'])      # 36% < 70%: não entra
        self.assertIn('70%', self.card(data, 'best_xg')['reason'])
        yellow = self.card(data, 'most_yellow')
        self.assertEqual((yellow['value'], yellow['owners'][0]['name'], yellow['owners'][0]['samples']), (1.5, self.t7.name, 14))   # 21 / 14 jogos com estatísticas
        self.assertTrue(yellow['neutral'])
        fouls = self.card(data, 'most_fouls')
        self.assertEqual(fouls['value'], 12.0)
        self.assertTrue(fouls['neutral'])
        self.assertFalse(self.card(data, 'best_attack')['neutral'])
        # com xG em 10 de 14 jogos (71%) o cartão aparece
        for g in self.t7_games[5:10]:
            cache_key = f'event-stats:{g.sofascore_id}'
            payload = ApiCache.objects.get(cache_key=cache_key).payload
            payload[0]['groups'][0]['statisticsItems'].append({'key': 'expectedGoals', 'name': 'xG', 'homeValue': 2.0 if g.home_team_id == self.t7.pk else 1.0,
                                                               'awayValue': 1.0 if g.home_team_id == self.t7.pk else 2.0})
            ApiCache.objects.filter(cache_key=cache_key).update(payload=payload)
        cache.clear()
        xg = self.card(self.highlights(), 'best_xg')
        self.assertTrue(xg['available'])
        self.assertEqual((xg['value'], xg['owners'][0]['name']), (2.0, self.t7.name))

    def test_players_scorer_ties_assists_and_rating(self):
        games = list(c.Match.objects.order_by('date')[:6])
        a = c.Player.objects.create(name='Artilheiro A', team=self.teams[0], position='F', sofascore_id=8001)
        b = c.Player.objects.create(name='Artilheiro B', team=self.teams[1], position='F', sofascore_id=8002)
        few = c.Player.objects.create(name='Poucos jogos', team=self.teams[2], position='F', sofascore_id=8003)
        for g in games:
            c.PlayerMatchStat.objects.create(match=g, player=a, team='home', is_starter=True, minutes_played=90, extra_stats={'minutesPlayed': 90, 'goals': 1, 'goalAssist': 2, 'rating': 7.0})
            c.PlayerMatchStat.objects.create(match=g, player=b, team='home', is_starter=True, minutes_played=90, extra_stats={'minutesPlayed': 90, 'goals': 1, 'rating': 7.5})
        for g in games[:3]:                                             # 3 jogos: abaixo do mínimo de 5, mesmo com muitos gols
            c.PlayerMatchStat.objects.create(match=g, player=few, team='home', is_starter=True, minutes_played=90, extra_stats={'minutesPlayed': 90, 'goals': 5, 'rating': 9.0})
        data = self.highlights()
        scorer = self.card(data, 'top_scorer')
        self.assertEqual(scorer['value'], 6)
        self.assertEqual(sorted(o['name'] for o in scorer['owners']), ['Artilheiro A', 'Artilheiro B'])      # empate: os dois
        self.assertNotIn('Poucos jogos', [o['name'] for o in scorer['owners']])
        assists = self.card(data, 'top_assists')
        self.assertEqual((assists['value'], [o['name'] for o in assists['owners']]), (12, ['Artilheiro A']))
        rating = self.card(data, 'best_rating')
        self.assertEqual((rating['value'], [o['name'] for o in rating['owners']]), (7.5, ['Artilheiro B']))

    def test_requires_competition_and_valid_season(self):
        self.assertEqual(self.client.post('/api/studio/highlights/', {}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/studio/highlights/', {'competition': str(self.comp.pk), 'season': '2019'}, format='json').status_code, 400)

    # -- sequências no Comparador -------------------------------------------------------------------------------------------------
    def test_comparator_returns_sequences_for_teams_only(self):
        body = {'kind': 'teams', 'entities': [str(self.t7.pk)], 'competition': str(self.comp.pk), 'season': '2026', 'last_matches': None, 'metric': 'goals_for'}
        profile = self.client.post('/api/studio/analysis/', body, format='json').data['profiles'][0]
        wins = seq(profile['sequences'], 'wins')
        self.assertEqual((wins['current']['length'], wins['best']['length']), (14, 14))
        self.assertEqual(seq(profile['sequences'], 'losses')['best']['length'], 0)
        self.assertEqual(profile['sequences']['games'], 14)
        players = {**body, 'kind': 'players', 'entities': [str(c.Player.objects.create(name='X', team=self.t7, position='F', sofascore_id=8100).pk)]}
        self.assertNotIn('sequences', self.client.post('/api/studio/analysis/', players, format='json').data['profiles'][0])

    # -- desempenho ---------------------------------------------------------------------------------------------------------------
    def test_query_ceiling_and_cache(self):
        with CaptureQueriesContext(connection) as cold:
            self.highlights()
        self.assertLessEqual(len(cold), 30, [q['sql'][:80] for q in cold.captured_queries])
        with CaptureQueriesContext(connection) as warm:
            self.highlights()
        self.assertLessEqual(len(warm), 12)
        self.assertLess(len(warm), len(cold))

    def test_does_not_write_to_the_database(self):
        before = (c.Match.objects.count(), ApiCache.objects.count(), c.PlayerMatchStat.objects.count())
        self.highlights()
        self.assertEqual(before, (c.Match.objects.count(), ApiCache.objects.count(), c.PlayerMatchStat.objects.count()))
