"""Baixa a foto dos jogadores das ligas selecionadas no admin (a pedido do dono do projeto).

Restrito de propósito: só jogadores com vínculo em temporada autorizada; 1 requisição por segundo; para no primeiro
bloqueio (403/429). Cada foto é validada, reduzida (máx. 160 px) e gravada em WEBP — algumas centenas de KB no total —
e copiada para data/catalog-images/players/ para o deploy disponibilizá-la (ver `restore_catalog_images`).
"""
import io
import time
from pathlib import Path

from curl_cffi import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from apps.catalog.models import Player
from apps.sofascore import ratelimit, scope
from apps.sofascore.models import ApiCache

IMAGE_URL = "https://img.sofascore.com/api/v1/player/{id}/image"
MAX_BYTES = 2 * 1024 * 1024
MAX_SIDE = 160


class Blocked(Exception):
    pass


def fetch(player_id):
    """Devolve os bytes da imagem, ou None quando o jogador não tem foto (404)."""
    try:
        response = requests.get(IMAGE_URL.format(id=player_id), impersonate="chrome", timeout=20, allow_redirects=False,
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


def to_webp(content):
    """Valida o arquivo como imagem e devolve um WEBP reduzido."""
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.verify()
        with Image.open(io.BytesIO(content)) as image:
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            image.save(out, format="WEBP", quality=82, method=6)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"arquivo não é uma imagem válida: {exc}") from exc
    return out.getvalue()


class Command(BaseCommand):
    help = "Baixa as fotos dos jogadores das ligas selecionadas (1 req/s; para no primeiro bloqueio)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0, help="Máximo de jogadores nesta execução (0 = todos).")
        parser.add_argument("--no-export", action="store_true", help="Não copiar para data/catalog-images/players.")
        parser.add_argument("--dry-run", action="store_true", help="Só lista quantos jogadores seriam processados.")

    def handle(self, *args, **options):
        pairs = scope.allowed_pairs()
        players = Player.objects.filter(sofascore_id__isnull=False).filter(Q(photo__isnull=True) | Q(photo=""))
        if pairs is not None:
            players = players.filter(temporadas__season__sofascore_id__in=[season for _, season in pairs])
        players = players.distinct().order_by("sofascore_id")
        missing = set(ApiCache.objects.filter(cache_key__startswith="player-photo-missing:").values_list("cache_key", flat=True))
        todo = [p for p in players if f"player-photo-missing:{p.sofascore_id}" not in missing]
        if options["limit"]:
            todo = todo[:options["limit"]]
        self.stdout.write(f"{len(todo)} jogadores sem foto para processar.")
        if options["dry_run"]:
            return
        export_dir = Path(settings.BASE_DIR) / "data/catalog-images/players"
        saved = no_photo = failed = 0
        blocked = False
        last = 0.0
        for index, player in enumerate(todo, 1):
            time.sleep(max(0, ratelimit.interval() - (time.monotonic() - last)))
            try:
                content = fetch(player.sofascore_id)
            except Blocked as exc:
                ratelimit.register_block()
                self.stdout.write(self.style.ERROR(f"Sofascore bloqueou ({exc}). Parando; as fotos já baixadas ficam salvas."))
                blocked = True
                break
            except (ConnectionError, ValueError) as exc:
                failed += 1
                self.stdout.write(self.style.WARNING(f"{player.name}: {exc}"))
                continue
            finally:
                last = time.monotonic()
            if content is None:
                ApiCache.objects.update_or_create(cache_key=f"player-photo-missing:{player.sofascore_id}", defaults={
                    "kind": "photo-missing", "payload": {}, "fetched_at": timezone.now()})
                no_photo += 1
                continue
            try:
                webp = to_webp(content)
            except ValueError as exc:
                failed += 1
                self.stdout.write(self.style.WARNING(f"{player.name}: {exc}"))
                continue
            player.photo.save(f"{player.sofascore_id}.webp", ContentFile(webp), save=False)
            player.save(update_fields=["photo"])
            if not options["no_export"]:
                export_dir.mkdir(parents=True, exist_ok=True)
                (export_dir / Path(player.photo.name).name).write_bytes(webp)
            saved += 1
            if index % 50 == 0:
                self.stdout.write(f"{index}/{len(todo)} — {saved} fotos, {no_photo} sem foto, {failed} falhas")
        self.stdout.write(self.style.SUCCESS(f"Concluído: {saved} fotos salvas, {no_photo} jogadores sem foto na fonte, {failed} falhas."))
        if blocked:
            from django.core.management.base import CommandError
            raise CommandError("Sofascore bloqueou o download de fotos.")
