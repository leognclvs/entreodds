from pathlib import Path
from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Disponibiliza os escudos coletados no servidor, sem alterar registros do Neon."

    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR) / "data/catalog-images"
        count = 0
        if root.exists():
            for path in root.rglob("*"):
                if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                    continue
                relative = path.relative_to(root)
                if relative.parts[0] not in {"teams", "competitions", "players"} or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                    continue
                name = relative.as_posix()
                if not default_storage.exists(name):
                    with path.open("rb") as image:
                        default_storage.save(name, File(image))
                    count += 1
        self.stdout.write(f"Escudos disponibilizados: {count}. Banco de dados preservado.")
