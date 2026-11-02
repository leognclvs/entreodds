"""Populate catalog from data already saved in the same database. No HTTP."""
from django.core.management.base import BaseCommand, CommandError

from apps.sofascore.catalog_sync import backfill
from apps.sofascore.models import ApiCache


class Command(BaseCommand):
    help = "Conecta os dados já salvos em ApiCache ao Catálogo Esportivo, sem acessar o Sofascore."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Reprocessa também os itens já importados.")
        parser.add_argument("--dry-run", action="store_true", help="Conta caches por tipo, sem alterar dados.")

    def handle(self, *args, **options):
        if options["dry_run"]:
            from django.db.models import Count
            for group in ApiCache.objects.values("kind").annotate(total=Count("pk")).order_by("kind"):
                self.stdout.write(f"{group['kind']}: {group['total']}")
            from apps.catalog import models as catalog
            self.stdout.write("Catálogo atual:")
            for model in (catalog.Competition, catalog.Season, catalog.Team, catalog.Player, catalog.Match, catalog.MatchEvent, catalog.PlayerMatchStat, catalog.PlayerTransfer):
                self.stdout.write(f"{model._meta.model_name}: {model.objects.count()}")
            return
        result = backfill(force=options["force"], report=lambda n, key: self.stdout.write(f"{n}: {key}") if n % 100 == 0 else None)
        self.stdout.write(f"Caches processados: {result['processed']}")
        for model, count in result["counts"].items():
            self.stdout.write(f"{model}: {count} criados/atualizados")
        for failure in result["failures"][:20]:
            self.stderr.write(f"{failure['key']}: {failure['error']}")
        if result["failures"]:
            raise CommandError(f"{len(result['failures'])} itens não foram projetados. Corrija e execute novamente; os demais foram preservados.")
