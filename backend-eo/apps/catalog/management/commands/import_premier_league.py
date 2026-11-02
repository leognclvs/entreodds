from django.core.management.base import BaseCommand
from apps.catalog.premier_league import import_season


class Command(BaseCommand):
    help = "Importa somente Premier League 2026/27 dos documentos públicos já baixados."

    def add_arguments(self, parser):
        parser.add_argument("directory")
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        self.stdout.write(str(import_season(options["directory"], apply=options["apply"])))
