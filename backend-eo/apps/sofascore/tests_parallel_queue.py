from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from . import json_client, ratelimit
from .management.commands import run_collection_queue as queue
from .models import ApiCache, SyncRun, TrackedLeague
from .public_pages import PageBlocked
from .sync import process_next


class BloqueioCompartilhadoTests(TestCase):
    def test_um_bloqueio_registrado_vale_para_todos_os_processos(self):
        self.assertIsNone(ratelimit.shared_block_until())
        ratelimit.register_block()
        self.assertGreater(ratelimit.shared_block_until(), timezone.now() + timedelta(minutes=80))

    def test_pedidos_sao_recusados_sem_ir_a_rede_enquanto_ha_bloqueio(self):
        TrackedLeague.objects.create(name='X', tournament_id=1, season_id=2, slug='x', is_active=True)
        ratelimit.register_block()
        with patch.object(json_client.requests, 'get') as get:
            with self.assertRaises(PageBlocked):
                json_client.read('/unique-tournament/1/season/2/standings/total')
            get.assert_not_called()

    def test_bloqueio_vencido_nao_vale(self):
        ApiCache.objects.create(cache_key=ratelimit._BLOCK_KEY, kind='block', fetched_at=timezone.now(),
                                payload={'until': (timezone.now() - timedelta(minutes=1)).isoformat()})
        self.assertIsNone(ratelimit.shared_block_until())


class FilasEmParaleloTests(TestCase):
    def liga(self, slug, tid):
        return TrackedLeague.objects.create(name=slug, tournament_id=tid, season_id=tid * 10, slug=slug)

    def test_process_next_com_liga_nao_pega_a_execucao_de_outra_liga(self):
        a, b = self.liga('a', 1), self.liga('b', 2)
        run_a, run_b = SyncRun.objects.create(league=a), SyncRun.objects.create(league=b)
        with patch('apps.sofascore.sync.Collector') as collector:
            collector.return_value.coverage = {}
            collector.return_value.progress = 0
            process_next(b)
        run_a.refresh_from_db()
        run_b.refresh_from_db()
        self.assertEqual(run_a.status, 'pending')   # a execução da outra liga ficou intacta
        self.assertNotEqual(run_b.status, 'pending')
        self.assertFalse(process_next(self.liga('c', 3)))  # sem pendência própria: nada a fazer

    def test_temporadas_anteriores_da_alemanha_e_de_portugal_estao_na_fila(self):
        past = [item for item in queue.QUEUE if item.get('year')]
        keys = [item['key'] for item in past]
        self.assertEqual(len(keys), 21)
        self.assertEqual(len(set(keys)), 21)
        self.assertIn('bundesliga-2526', keys)
        self.assertIn('dfb-pokal-2324', keys)
        self.assertIn('primeira-liga-2425', keys)
        self.assertIn('taca-de-portugal-2324', keys)
        self.assertEqual({i['tid'] for i in past if i['country'] == 'Germany'}, {35, 44, 491, 217})
        self.assertEqual({i['tid'] for i in past if i['country'] == 'Portugal'}, {238, 239, 336})
        self.assertEqual({i['year'] for i in past}, {2023, 2024, 2025})

    def test_cadastro_escolhe_a_temporada_pedida_e_gera_o_slug_certo(self):
        meta = dict(name='Bundesliga', country='Germany', seasons=[
            dict(id=97464, year='26/27'), dict(id=77333, year='25/26'), dict(id=63516, year='24/25'), dict(id=52608, year='23/24')])
        command = queue.Command()
        command.log = lambda message: None
        command.max_blocks, command.cooldown = 1, 1
        item = next(i for i in queue.QUEUE if i['key'] == 'bundesliga-2425')
        with patch.object(queue.client, 'tournament_meta', return_value=meta):
            league = command.register(item)
        self.assertEqual((league.season_id, league.season_label, league.slug), (63516, '24/25', 'bundesliga-2425'))
        self.assertFalse(league.is_active)
        with patch.object(queue.client, 'tournament_meta', return_value=meta):
            with self.assertRaises(CommandError):
                command.register(dict(item, key='x', year=1999))
