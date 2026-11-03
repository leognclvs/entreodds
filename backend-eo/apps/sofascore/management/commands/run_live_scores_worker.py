import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from apps.sofascore.live import refresh_live_if_due
from apps.sofascore.models import ApiCache
from apps.sofascore.forecast_worker import process_season_forecasts


class Command(BaseCommand):
    help = "Atualiza os placares ao vivo no Neon a cada 30 segundos, independentemente das coletas longas."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        try:
            while True:
                started = time.monotonic()
                close_old_connections()
                refresh_live_if_due()
                process_season_forecasts()
                if options["once"]:
                    attempt = ApiCache.objects.filter(cache_key="live:attempt").first()
                    self.stdout.write(str(attempt.payload if attempt else {"ok": False, "detail": "Nenhuma consulta registrada."}))
                    break
                time.sleep(max(1, 30 - (time.monotonic() - started)))
        except KeyboardInterrupt:
            self.stdout.write("Monitor ao vivo encerrado.")
