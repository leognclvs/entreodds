"""CLI entry point for the same HTML-only queue used by the frontend admin."""
from django.core.management.base import BaseCommand

from apps.sofascore.models import ApiCache, TrackedLeague
from apps.sofascore.sync import enqueue, process_next


class Command(BaseCommand):
    help = "Sincroniza páginas públicas das ligas ativas, sem acessar APIs do Sofascore."

    def add_arguments(self, parser):
        parser.add_argument("--league", help="Slug da liga/temporada.")
        parser.add_argument("--enqueue-only", action="store_true")
        parser.add_argument("--force", action="store_true", help="Revisita também jogos já consolidados.")
        parser.add_argument("--players", action="store_true", help="Compatibilidade: jogadores já são incluídos por padrão.")

    def handle(self, *args, **options):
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
