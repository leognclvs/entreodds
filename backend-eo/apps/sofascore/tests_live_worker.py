from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

MODULE = 'apps.sofascore.management.commands.run_live_scores_worker'


class LiveWorkerRecoveryTests(SimpleTestCase):
    def test_temporary_database_failure_retries_instead_of_exiting(self):
        with patch(f'{MODULE}.Thread.start'), patch(f'{MODULE}.logging.getLogger') as logger, \
                patch(f'{MODULE}.ApiCache.objects.update_or_create', side_effect=[RuntimeError('temporary outage'), (None, True)]) as heartbeat, \
                patch(f'{MODULE}.refresh_live_if_due') as refresh, \
                patch(f'{MODULE}.time.sleep', side_effect=[None, KeyboardInterrupt]):
            call_command('run_live_scores_worker', stdout=StringIO())
        self.assertEqual(heartbeat.call_count, 2)
        refresh.assert_called_once_with(include_details=False)
        logger.return_value.exception.assert_called_once()

    def test_once_mode_reports_failure_to_the_caller(self):
        with patch(f'{MODULE}.ApiCache.objects.update_or_create', side_effect=RuntimeError('offline')):
            with self.assertRaisesRegex(RuntimeError, 'offline'):
                call_command('run_live_scores_worker', once=True, stdout=StringIO())
