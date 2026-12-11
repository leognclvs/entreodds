from datetime import timedelta
from email.utils import format_datetime
from threading import local
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from . import json_client, ratelimit
from .models import ApiCache, TrackedLeague
from .public_pages import PageBlocked


class SessionTests(SimpleTestCase):
    def test_connection_and_cookies_are_reused(self):
        with patch.object(json_client, '_transport', local()), patch.object(json_client.requests, 'Session') as factory:
            json_client._request('https://www.sofascore.com/api/v1/a')
            json_client._request('https://www.sofascore.com/api/v1/b')
            factory.assert_called_once_with(impersonate='chrome')
            self.assertEqual(factory.return_value.get.call_count, 2)

    def test_diagnostics_exclude_response_body_and_cookies(self):
        response = SimpleNamespace(headers={'Server': 'edge', 'Set-Cookie': 'secret', 'Authorization': 'token'}, text='private')
        self.assertEqual(json_client.block_diagnostics(response), 'server=edge')


class BlockTests(TestCase):
    path = '/unique-tournament/17/season/96668/rounds'

    def setUp(self):
        TrackedLeague.objects.create(name='Premier', tournament_id=17, season_id=96668, slug='premier', is_active=True)
        self.addCleanup(setattr, ratelimit, '_fallback', ratelimit._fallback)

    def test_http_block_stops_subsequent_calls_and_keeps_diagnostics(self):
        response = SimpleNamespace(status_code=403, headers={'Content-Type': 'text/html', 'Server': 'edge'})
        with patch.object(json_client, '_request', return_value=response) as request, patch.object(json_client.time, 'sleep'):
            with self.assertRaisesMessage(PageBlocked, 'content-type=text/html'):
                json_client.read(self.path)
            with self.assertRaisesMessage(PageBlocked, 'nenhum pedido HTTP enviado'):
                json_client.read(self.path)
            request.assert_called_once()

    def test_block_detected_during_wait_prevents_network_request(self):
        with patch.object(ratelimit, 'shared_block_until', side_effect=[None, timezone.now()]), patch.object(json_client, '_request') as request, patch.object(json_client.time, 'sleep'):
            with self.assertRaisesMessage(PageBlocked, 'após a espera'):
                json_client.read(self.path)
            request.assert_not_called()

    def test_retry_after_seconds_extends_cooldown(self):
        ratelimit.register_block('7200')
        self.assertGreater(ratelimit.shared_block_until(), timezone.now() + timedelta(minutes=119))

    def test_retry_after_date_extends_cooldown(self):
        ratelimit.register_block(format_datetime(timezone.now() + timedelta(hours=3), usegmt=True))
        self.assertGreater(ratelimit.shared_block_until(), timezone.now() + timedelta(minutes=179))

    def test_invalid_retry_after_uses_default_cooldown(self):
        ratelimit.register_block('invalid')
        remaining = ratelimit.shared_block_until() - timezone.now()
        self.assertGreater(remaining, timedelta(minutes=89))
        self.assertLessEqual(remaining, timedelta(minutes=90))

    def test_existing_longer_cooldown_is_never_shortened(self):
        until = timezone.now() + timedelta(hours=4)
        ApiCache.objects.create(cache_key=ratelimit._BLOCK_KEY, kind='block', fetched_at=timezone.now(), payload={'until': until.isoformat()})
        ratelimit.register_block('60')
        self.assertEqual(ratelimit.shared_block_until(), until)
