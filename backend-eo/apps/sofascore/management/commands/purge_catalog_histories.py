from django.core.management.base import BaseCommand
from apps.sofascore.models import ApiCache, CatalogImportState
from apps.sofascore.scope import restrict_page


class Command(BaseCommand):
    help = "Remove históricos de outras temporadas do HTML já guardado."

    def handle(self, *args, **options):
        rows = []
        for row in ApiCache.objects.filter(kind="page").iterator():
            cleaned = restrict_page(row.payload)
            if cleaned != row.payload:
                row.payload = cleaned
                rows.append(row)
        ApiCache.objects.bulk_update(rows, ["payload"], batch_size=100)
        CatalogImportState.objects.filter(cache__cache_key__startswith="page:").delete()
        self.stdout.write(f"{len(rows)} páginas limpas.")
