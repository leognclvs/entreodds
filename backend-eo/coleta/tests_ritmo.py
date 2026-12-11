from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.sofascore import json_client
from apps.sofascore.public_pages import PageBlocked
from coleta.coletar_lacuna import Orcamento, instalar_contador, LimiteDePedidos
from coleta import rodar_historico
from coleta.coletar_lacuna import calendario_salvo
from apps.sofascore.models import ApiCache, TrackedLeague
from apps.sofascore.public_pages import Unavailable


class RitmoTests(SimpleTestCase):
    def budget(self):
        budget = Orcamento(100, 5, Path('unused'), None)
        budget.registrar = Mock()
        budget.pausa_lote, budget.pedidos_por_lote = 60, 2
        return budget

    def test_periodic_pause_precedes_next_request(self):
        budget = self.budget()
        events = []
        with patch.object(json_client, 'read', side_effect=lambda *a: events.append('request')):
            instalar_contador(budget)
            with patch('coleta.coletar_lacuna.time.sleep', side_effect=lambda seconds: events.append(seconds)):
                for _ in range(3):
                    json_client.read('/test')
        self.assertEqual(events, ['request', 'request', 60, 'request'])

    def test_no_more_requests_after_block(self):
        budget = self.budget()
        with patch.object(json_client, 'read', side_effect=PageBlocked('HTTP 403')) as request:
            instalar_contador(budget)
            with self.assertRaises(PageBlocked):
                json_client.read('/test')
            with self.assertRaises(LimiteDePedidos):
                json_client.read('/test')
            request.assert_called_once()

    def test_time_limit_rechecked_after_periodic_pause(self):
        budget = self.budget()
        budget.n, budget.prazo = 2, 10
        with patch.object(json_client, 'read') as request:
            instalar_contador(budget)
            with patch('coleta.coletar_lacuna.time.monotonic', side_effect=[1, 11]), patch('coleta.coletar_lacuna.time.sleep'):
                with self.assertRaisesMessage(LimiteDePedidos, 'durante a pausa'):
                    json_client.read('/test')
            request.assert_not_called()


class RetomadaTests(SimpleTestCase):
    def test_batch_only_proceeds_after_explicit_success(self):
        for code, output, expected in (
            (0, 'OK: pedido atendido em 1s', True),
            (2, 'INDISPONÍVEL: timeout', False),
            (3, 'BLOQUEIO: suspensão LOCAL', False),
            (1, '', False),
            (0, 'INDISPONÍVEL: resposta inválida', False),
        ):
            with self.subTest(code=code, output=output), patch.object(rodar_historico.rg, 'sh', return_value=SimpleNamespace(returncode=code, stdout=output)), patch.object(rodar_historico.rg, 'log'):
                self.assertEqual(rodar_historico.testar_acesso(None), expected)


class CalendarioSalvoTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(slug='teste-historico', tournament_id=325, season_id=72034, season_label='2025')
        ApiCache.objects.create(cache_key='rounds:325:72034', kind='rounds', fetched_at=timezone.now(), payload={'rounds': [{'round': 1}, {'round': 2}]})

    def test_incomplete_calendar_is_rejected(self):
        ApiCache.objects.create(cache_key='json-round:325:72034:1', kind='fixtures', fetched_at=timezone.now(), payload=[])
        with self.assertRaisesMessage(Unavailable, 'incompleto'):
            calendario_salvo(self.league)

    def test_all_saved_rounds_allow_detail_resume(self):
        for n in (1, 2):
            ApiCache.objects.create(cache_key=f'json-round:325:72034:{n}', kind='fixtures', fetched_at=timezone.now(), payload=[])
        with patch('coleta.coletar_lacuna.djtz.now', return_value=timezone.datetime(2026, 11, 25, tzinfo=timezone.get_default_timezone())):
            self.assertEqual(calendario_salvo(self.league), [(1, '', ''), (2, '', '')])

    def test_current_or_split_season_is_rejected(self):
        for label in (str(timezone.now().year), '26/27'):
            self.league.season_label = label
            with self.assertRaisesMessage(Unavailable, 'ano anterior'):
                calendario_salvo(self.league)
