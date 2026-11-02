"""
Importa para o banco arquivos JSON exportados do navegador (ver
`backend-eo/scripts/sofascore_browser_export.js`), pra quando o Sofascore
bloqueia as chamadas do servidor.

    python manage.py import_sofascore sofascore-325-87678.json [outro.json ...]
"""

import json

from django.core.management.base import BaseCommand, CommandError

from apps.sofascore.importer import importar_pacote


class Command(BaseCommand):
    help = "Importa arquivos JSON (lista de {path, data}) exportados do navegador."

    def add_arguments(self, parser):
        parser.add_argument("arquivos", nargs="+")

    def handle(self, *args, **opts):
        total = 0
        for arquivo in opts["arquivos"]:
            try:
                with open(arquivo, encoding="utf-8") as f:
                    itens = json.load(f)
            except (OSError, ValueError) as exc:
                raise CommandError(f"Não consegui ler {arquivo}: {exc}")
            try:
                r = importar_pacote(itens)
            except ValueError as exc:
                raise CommandError(f"{arquivo}: {exc}") from exc
            total += r["importados"]
            self.stdout.write(f"{arquivo}: {r['importados']} importados, {len(r['ignorados'])} ignorados")
            for p in r["ignorados"][:10]:
                self.stdout.write(f"  ignorado: {p}")
        self.stdout.write(self.style.SUCCESS(f"Total: {total} respostas gravadas."))
