"""Baixa do próprio Sofascore os escudos/logos que o football-logos.cc não tem (clubes pequenos, estaduais).

Mesmas regras do download de fotos: só times/competições das ligas selecionadas no admin, 1 requisição por segundo,
para no primeiro 403/429. O arquivo é validado, reduzido (máx. 256 px) e gravado em PNG; também é copiado para
data/catalog-images/ para o deploy disponibilizá-lo (ver `restore_catalog_images`).
"""
import io
import time
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from apps.catalog.management.commands.download_player_photos import Blocked, MAX_BYTES, requests
from apps.catalog.models import Competition, Team
from apps.sofascore import ratelimit, scope
from apps.sofascore.models import ApiCache

URLS = {
    "team": "https://img.sofascore.com/api/v1/team/{id}/image",
    "competition": "https://img.sofascore.com/api/v1/unique-tournament/{id}/image",
}
MAX_SIDE = 256


def fetch(kind, sofascore_id):
    try:
        response = requests.get(URLS[kind].format(id=sofascore_id), impersonate="chrome", timeout=20, allow_redirects=False,
                                headers={"Referer": "https://www.sofascore.com/", "Accept": "image/*"})
    except requests.RequestsError as exc:
        raise ConnectionError(str(exc)) from exc
    if response.status_code in (403, 429) or 300 <= response.status_code < 400:
        raise Blocked(f"HTTP {response.status_code}")
    if response.status_code == 404:
        return None
    if response.status_code != 200 or "image" not in response.headers.get("content-type", ""):
        raise ConnectionError(f"HTTP {response.status_code}")
    if len(response.content) > MAX_BYTES:
        raise ValueError("imagem acima de 2 MB")
    return response.content


def to_png(content):
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.verify()
        with Image.open(io.BytesIO(content)) as image:
            image = image.convert("RGBA")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            image.save(out, format="PNG", optimize=True)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"arquivo não é uma imagem válida: {exc}") from exc
    return out.getvalue()


class Command(BaseCommand):
    help = "Baixa do Sofascore os escudos que faltam (1 req/s; para no primeiro bloqueio)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--no-export", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        pairs = scope.allowed_pairs()
        todo = []
        for kind, model, link in (("competition", Competition, "edicoes__season__sofascore_id"),
                                  ("team", Team, "participacoes__season__sofascore_id")):
            qs = model.objects.filter(sofascore_id__isnull=False).filter(Q(logo__isnull=True) | Q(logo=""))
            if pairs is not None:
                qs = qs.filter(**{f"{link}__in": [season for _, season in pairs]})
            missing = set(ApiCache.objects.filter(cache_key__startswith=f"logo-missing:{kind}:").values_list("cache_key", flat=True))
            todo += [(kind, obj) for obj in qs.distinct().order_by("sofascore_id") if f"logo-missing:{kind}:{obj.sofascore_id}" not in missing]
        if options["limit"]:
            todo = todo[:options["limit"]]
        self.stdout.write(f"{len(todo)} escudos sem imagem para processar.")
        if options["dry_run"]:
            return
        folder = {"team": "teams", "competition": "competitions"}
        saved = absent = failed = 0
        blocked = False
        last = 0.0
        for kind, obj in todo:
            time.sleep(max(0, ratelimit.interval() - (time.monotonic() - last)))
            try:
                content = fetch(kind, obj.sofascore_id)
            except Blocked as exc:
                ratelimit.register_block()
                self.stdout.write(self.style.ERROR(f"Sofascore bloqueou ({exc}). Parando; o que já foi baixado fica salvo."))
                blocked = True
                break
            except (ConnectionError, ValueError) as exc:
                failed += 1
                self.stdout.write(self.style.WARNING(f"{obj.name}: {exc}"))
                continue
            finally:
                last = time.monotonic()
            if content is None:
                ApiCache.objects.update_or_create(cache_key=f"logo-missing:{kind}:{obj.sofascore_id}", defaults={
                    "kind": "logo-missing", "payload": {}, "fetched_at": timezone.now()})
                absent += 1
                continue
            try:
                png = to_png(content)
            except ValueError as exc:
                failed += 1
                self.stdout.write(self.style.WARNING(f"{obj.name}: {exc}"))
                continue
            obj.logo.save(f"sofascore-{obj.sofascore_id}.png", ContentFile(png), save=False)
            obj.logo_source_url = f"https://www.sofascore.com/football/{kind}/{obj.sofascore_id}"[:500]
            obj.save(update_fields=["logo", "logo_source_url"])
            if not options["no_export"]:
                target = Path(settings.BASE_DIR) / "data/catalog-images" / folder[kind]
                target.mkdir(parents=True, exist_ok=True)
                (target / Path(obj.logo.name).name).write_bytes(png)
            saved += 1
        self.stdout.write(self.style.SUCCESS(f"Concluído: {saved} escudos salvos, {absent} sem imagem na fonte, {failed} falhas."))
        if blocked:
            raise CommandError("Sofascore bloqueou o download de escudos.")
