import time
import logging
import os
from pathlib import Path
from threading import Event, Thread
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone
from apps.sofascore.live import refresh_live_if_due, refresh_live_details, refresh_live_statuses, REFRESH_SECONDS
from apps.sofascore.models import ApiCache
from apps.sofascore.forecast_worker import process_season_forecasts


class Command(BaseCommand):
    help = "Atualiza os placares ao vivo no Neon a cada 10 segundos, independentemente das coletas longas."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--heartbeat-file", help="Arquivo local para o supervisor detectar travamentos.")

    def handle(self, *args, **options):
        stop = Event()
        def sports_loop():
            from apps.studio.worker import process_sports_features
            while not stop.is_set():
                close_old_connections()
                try:
                    process_sports_features()
                except Exception:
                    logging.getLogger(__name__).exception('Conferência esportiva pendente.')
                stop.wait(30)
        def details_loop():
            while not stop.is_set():
                close_old_connections()
                try:
                    refresh_live_details()
                    process_season_forecasts()
                except Exception:
                    logging.getLogger(__name__).exception("Falha na atualização dos detalhes; placares continuam independentes.")
                stop.wait(15)
        def status_loop():
            while not stop.is_set():
                close_old_connections()
                try:
                    refresh_live_statuses()
                except Exception:
                    logging.getLogger(__name__).exception('Confirmação de partidas pendente; placares preservados.')
                stop.wait(REFRESH_SECONDS)
        if not options['once']:
            Thread(target=sports_loop, name='sports-features', daemon=True).start()
            Thread(target=details_loop, name='live-details', daemon=True).start()
            Thread(target=status_loop, name='live-status', daemon=True).start()
        try:
            while True:
                started = time.monotonic()
                try:
                    if options.get('heartbeat_file'):
                        Path(options['heartbeat_file']).write_text(timezone.now().isoformat(), encoding='utf-8')
                    close_old_connections()
                    ApiCache.objects.update_or_create(cache_key='live:worker-heartbeat', defaults={
                        'kind': 'live_status', 'payload': {'pid': os.getpid()}, 'fetched_at': timezone.now(),
                    })
                    refresh_live_if_due(include_details=options['once'])
                    if options['once']:
                        process_season_forecasts()
                        from apps.studio.worker import process_sports_features
                        process_sports_features()
                        attempt = ApiCache.objects.filter(cache_key="live:attempt").first()
                        self.stdout.write(str(attempt.payload if attempt else {"ok": False, "detail": "Nenhuma consulta registrada."}))
                        break
                except Exception:
                    if options['once']:
                        raise
                    logging.getLogger(__name__).exception('Falha temporária no monitor ao vivo; nova tentativa em %ss.', REFRESH_SECONDS)
                time.sleep(max(1, REFRESH_SECONDS - (time.monotonic() - started)))
        except KeyboardInterrupt:
            self.stdout.write("Monitor ao vivo encerrado.")
        finally:
            stop.set()
