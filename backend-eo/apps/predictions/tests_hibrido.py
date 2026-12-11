"""Híbrido C4 só no placar exato, atrás da chave PREDICTION_EXACT_SCORE_ENGINE (H57): desligada = nada muda; ligada = só `exact-score` troca."""
import os
from datetime import timedelta
from unittest.mock import patch
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from apps.catalog import models as c
from . import hibrido
from .services import gerar_previsao_partida


class HibridoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.comp = c.Competition.objects.create(name='Liga H', sofascore_id=9100, format='liga')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=9101)
        self.other = c.Competition.objects.create(name='Outra', sofascore_id=9200, format='liga')
        self.other_season = c.Season.objects.create(competition=self.other, name='2026', year_start=2026, year_end=2026, sofascore_id=9201)
        self.a, self.b, self.x = (c.Team.objects.create(name=n, sofascore_id=i) for n, i in (('A', 1), ('B', 2), ('X', 3)))
        self.now = timezone.now()
        # Liga H: 4 jogos encerrados; gols de mandantes 2+1+3+2 = 8, visitantes 1+0+1+2 = 4 (média 2,0 e 1,0)
        for i, (hs, as_, h, a) in enumerate([(2, 1, self.a, self.b), (1, 0, self.b, self.a), (3, 1, self.a, self.b), (2, 2, self.b, self.a)]):
            self.game(self.comp, self.season, h, a, hs, as_, i)
        # Outra competição: 2 jogos, 0x0 (puxam a média global para baixo)
        for i in range(2):
            self.game(self.other, self.other_season, self.x, self.a, 0, 0, 10 + i)
        self.target = c.Match.objects.create(competition=self.comp, season=self.season, home_team=self.a, away_team=self.b, home_team_name='A', away_team_name='B',
                                             status='scheduled', date=self.now + timedelta(days=2), sofascore_id=99999)

    def game(self, comp, season, home, away, hs, as_, k):
        return c.Match.objects.create(competition=comp, season=season, home_team=home, away_team=away, home_team_name=home.name, away_team_name=away.name,
                                      home_score=hs, away_score=as_, status='finished', date=self.now - timedelta(days=30 - k), sofascore_id=5000 + k)

    # -- cálculo ---------------------------------------------------------------------------------------------------------------
    def test_league_lambdas_by_hand(self):
        lh, la, n = hibrido.lambdas_liga(self.comp.pk, self.now)
        # média global: 6 jogos, mandantes 8 gols, visitantes 4 -> 1,3333 e 0,6667; competição: n = 4, 8 e 4 gols; shrinkage de 10 jogos
        self.assertEqual(n, 4)
        self.assertAlmostEqual(lh, (8 + 10 * (8 / 6)) / 14, places=9)
        self.assertAlmostEqual(la, (4 + 10 * (4 / 6)) / 14, places=9)

    def test_only_games_before_the_match_date_count(self):
        lh_all, _, n_all = hibrido.lambdas_liga(self.comp.pk, self.now)
        cache.clear()
        lh_early, _, n_early = hibrido.lambdas_liga(self.comp.pk, self.now - timedelta(days=28))
        self.assertEqual((n_all, n_early), (4, 2))
        self.assertNotEqual(lh_all, lh_early)

    def test_cold_start_uses_reference_means(self):
        lh, la, n = hibrido.lambdas_liga(self.comp.pk, self.now - timedelta(days=100))
        self.assertEqual((n, lh, la), (0, hibrido.MU_CASA_INICIAL, hibrido.MU_FORA_INICIAL))

    def test_matrix_is_normalized_and_market_is_sorted(self):
        self.assertAlmostEqual(hibrido.validar_matriz(1.6, 1.1), 1.0, places=12)
        market = hibrido.mercado_placar_exato(1.6, 1.1)
        probs = [o.probability for o in market.outcomes]
        self.assertEqual(probs, sorted(probs, reverse=True))
        self.assertEqual(market.id, 'exact-score')
        self.assertEqual(market.model, hibrido.MODEL_ID)
        self.assertEqual(market.outcomes[0].label, '1 x 1')                      # λ 1,6 e 1,1: o placar mais provável é 1 x 1

    # -- chave -----------------------------------------------------------------------------------------------------------------
    def test_flag_off_changes_nothing(self):
        with patch.dict(os.environ, {hibrido.ENV: 'v0'}):
            base = gerar_previsao_partida(self.target)
            same = hibrido.aplicar_placar_exato(base, self.comp.pk, self.target.date)
        self.assertIs(same, base)
        resp = APIClient().get(f'/api/predictions/matches/{self.target.pk}/predict/')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(all('model' not in m for m in resp.json()['markets']))

    def test_flag_on_replaces_only_exact_score(self):
        base = gerar_previsao_partida(self.target)
        with patch.dict(os.environ, {hibrido.ENV: 'hibrido'}):
            hybrid = hibrido.aplicar_placar_exato(base, self.comp.pk, self.target.date)
        by_id = lambda p: {m.id: m for m in p.markets}
        self.assertEqual(set(by_id(base)), set(by_id(hybrid)))
        for key, market in by_id(base).items():
            if key == 'exact-score':
                self.assertNotEqual([o.probability for o in market.outcomes], [o.probability for o in by_id(hybrid)[key].outcomes])
                self.assertEqual(by_id(hybrid)[key].model, hibrido.MODEL_ID)
            else:
                self.assertEqual(market, by_id(hybrid)[key], key)                 # 1X2, totais, BTTS, faixa de gols, escanteios...: idênticos
        self.assertEqual((hybrid.lambda_home, hybrid.lambda_away), (base.lambda_home, base.lambda_away))

    def test_endpoint_marks_only_the_hybrid_market(self):
        with patch.dict(os.environ, {hibrido.ENV: 'hibrido'}):
            resp = APIClient().get(f'/api/predictions/matches/{self.target.pk}/predict/')
        marks = {m['id']: m.get('model') for m in resp.json()['markets'] if m.get('model')}
        self.assertEqual(marks, {'exact-score': hibrido.MODEL_ID})

    def test_bolao_path_and_live_path_stay_on_v0(self):
        # O Bolão chama gerar_previsao_partida diretamente: nunca passa pelo híbrido, mesmo com a chave ligada.
        with patch.dict(os.environ, {hibrido.ENV: 'hibrido'}):
            direct = gerar_previsao_partida(self.target)
        self.assertTrue(all(getattr(m, 'model', None) is None for m in direct.markets))

    def test_no_writes_to_the_database(self):
        before = (c.Match.objects.count(), c.Competition.objects.count())
        with patch.dict(os.environ, {hibrido.ENV: 'hibrido'}):
            APIClient().get(f'/api/predictions/matches/{self.target.pk}/predict/')
        self.assertEqual(before, (c.Match.objects.count(), c.Competition.objects.count()))
