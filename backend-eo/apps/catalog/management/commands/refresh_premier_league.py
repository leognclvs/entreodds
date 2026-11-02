from django.core.management.base import BaseCommand
from apps.catalog.premier_refresh import refresh_season


class Command(BaseCommand):
    help = "Atualiza exclusivamente Premier League 2026/27 por PDFs oficiais e CSV público."

    def handle(self, *args, **options):
        self.stdout.write(str(refresh_season()))
