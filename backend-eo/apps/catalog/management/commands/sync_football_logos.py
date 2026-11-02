import json
from pathlib import Path
from django.core.management.base import BaseCommand
from apps.catalog.logos import sync_logos


class Command(BaseCommand):
    help = "Salva escudos de football-logos.cc no armazenamento local, por país e correspondência exata."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--replace", action="store_true")
        parser.add_argument("--report", help="Caminho para salvar as pendências em JSON.")

    def handle(self, *args, **options):
        result = sync_logos(replace=options["replace"], dry_run=options["dry_run"],
                            report=lambda kind, name, item: self.stdout.write(f"{kind}: {name} -> {item['name']}"))
        self.stdout.write(f"{'Correspondências' if options['dry_run'] else 'Salvos'}: {result['saved']}; existentes: {result['existing']}; pendentes: {len(result['unmatched'])}; falhas: {len(result['errors'])}")
        if options["report"]:
            Path(options["report"]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
