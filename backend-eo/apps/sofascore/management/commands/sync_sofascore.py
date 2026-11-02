"""CLI entry point for the same HTML-only queue used by the frontend admin."""
import time

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections
from django.utils import timezone

from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague
from apps.sofascore.sync import enqueue, process_next


class Command(BaseCommand):
    help = "Sincroniza páginas públicas das ligas ativas, sem acessar APIs do Sofascore."

    def add_arguments(self, parser):
        parser.add_argument("--league", help="Slug da liga/temporada.")
        parser.add_argument("--enqueue-only", action="store_true")
        parser.add_argument("--force", action="store_true", help="Revisita também jogos já consolidados.")
        parser.add_argument("--players", action="store_true", help="Compatibilidade: jogadores já são incluídos por padrão.")

    def handle(self, *args, **options):
        # Queda de rede/DNS ao falar com o banco remoto não deve matar uma coleta de horas: espera, fecha o
        # registro interrompido e retoma (o que já foi coletado fica marcado e é pulado).
        for attempt in range(1, 7):
            try:
                return self.run_once(options)
            except OperationalError as exc:
                self.stdout.write(self.style.WARNING(f"Banco inacessível (tentativa {attempt}/6): {str(exc).splitlines()[0]}"))
                if attempt == 6:
                    raise
                close_old_connections()
                time.sleep(30 * attempt)
                self.close_interrupted(options)

    def close_interrupted(self, options):
        for _ in range(5):
            try:
                close_old_connections()
                leagues = TrackedLeague.objects.filter(is_active=True)
                if options["league"]:
                    leagues = leagues.filter(slug=options["league"])
                SyncRun.objects.filter(status="running", league__in=leagues).update(
                    status="partial", finished_at=timezone.now(), current="",
                    error="Conexão com o banco interrompida; coleta retomada automaticamente.")
                return
            except OperationalError:
                time.sleep(30)

    def run_once(self, options):
        leagues = TrackedLeague.objects.filter(is_active=True)
        if options["league"]:
            leagues = leagues.filter(slug=options["league"])
        for league in leagues:
            if options["force"]:
                fixtures = ApiCache.objects.filter(cache_key=f"fixtures:{league.tournament_id}:{league.season_id}").first()
                if fixtures:
                    ApiCache.objects.filter(cache_key__in=[f"postmatch:{ev['id']}" for ev in fixtures.payload if ev.get("id")]).delete()
            run = enqueue(league)
            self.stdout.write(f"{league}: coleta {run.pk} ({run.status})")
        if not options["enqueue_only"]:
            while process_next():
                pass
