import json
from pathlib import Path
from django.core.management.base import BaseCommand
from apps.catalog.logos import sync_logos


def export_logos():
    """Copia os escudos gravados em `media/` para `data/catalog-images`, que o deploy usa para disponibilizá-los no servidor."""
    from django.conf import settings
    from django.core.files.storage import default_storage
    from apps.catalog.models import Competition, Team
    root = Path(settings.BASE_DIR) / "data/catalog-images"
    copied = 0
    for model in (Team, Competition):
        for obj in model.objects.exclude(logo="").exclude(logo__isnull=True):
            name = obj.logo.name
            dest = root / name
            if dest.exists() or not default_storage.exists(name):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with default_storage.open(name, "rb") as source:
                dest.write_bytes(source.read())
            copied += 1
    return copied


class Command(BaseCommand):
    help = "Salva escudos de football-logos.cc no armazenamento local, por país e correspondência exata."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--replace", action="store_true")
        parser.add_argument("--report", help="Caminho para salvar as pendências em JSON.")
        parser.add_argument("--no-export", action="store_true", help="Não copiar os escudos para data/catalog-images (usada no deploy).")

    def handle(self, *args, **options):
        result = sync_logos(replace=options["replace"], dry_run=options["dry_run"],
                            report=lambda kind, name, item: self.stdout.write(f"{kind}: {name} -> {item['name']}"))
        self.stdout.write(f"{'Correspondências' if options['dry_run'] else 'Salvos'}: {result['saved']}; existentes: {result['existing']}; pendentes: {len(result['unmatched'])}; falhas: {len(result['errors'])}")
        if not options["dry_run"] and not options["no_export"]:
            self.stdout.write(f"Copiados para data/catalog-images: {export_logos()}")
        if options["report"]:
            Path(options["report"]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
