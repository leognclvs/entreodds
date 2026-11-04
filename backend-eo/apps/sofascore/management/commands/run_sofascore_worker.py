import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from apps.sofascore.sync import process_next, schedule_due
from apps.sofascore.models import ApiCache
from apps.sofascore.live import refresh_live_if_due
from apps.sofascore.forecast_worker import process_season_forecasts
from apps.studio.worker import process_sports_features


class Command(BaseCommand):
    help = "Processa e agenda coletas de HTML público do Sofascore, sem API."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Agenda e processa a fila atual, depois encerra (cron).")

    def handle(self, *args, **options):
        try:
            while True:
                close_old_connections()
                ApiCache.objects.update_or_create(cache_key="worker:heartbeat", defaults={
                    "kind": "worker", "payload": {}, "fetched_at": timezone.now(),
                })
                schedule_due()
                refresh_live_if_due()
                process_season_forecasts()
                process_sports_features()
                while process_next():
                    close_old_connections()
                    refresh_live_if_due()
                    process_season_forecasts()
                    process_sports_features()
                if options["once"]:
                    break
                time.sleep(30)
        except KeyboardInterrupt:
            self.stdout.write("Worker encerrado.")
