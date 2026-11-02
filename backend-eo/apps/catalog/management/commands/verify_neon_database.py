from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import connection
from apps.catalog.models import Competition, Season, Team, Player, Match


class Command(BaseCommand):
    help = "Confirma Neon e os totais do catálogo sem mostrar a conexão ou credenciais."

    def handle(self, *args, **options):
        database = settings.DATABASES["default"]
        if not database.get("HOST", "").endswith(".neon.tech"):
            raise CommandError("Este backend não está conectado ao Neon.")
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        self.stdout.write(str({"database_provider": "Neon", "connection": "OK", "counts": {
            model.__name__: model.objects.count() for model in (Competition, Season, Team, Player, Match)
        }}))
