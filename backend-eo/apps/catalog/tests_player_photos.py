import io
import tempfile
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from PIL import Image

from . import models as c
from .management.commands import download_player_photos as photos


def png(size=(300, 300), color=(200, 10, 10, 255)):
    out = io.BytesIO()
    Image.new("RGBA", size, color).save(out, format="PNG")
    return out.getvalue()


class PlayerPhotoTests(TestCase):
    def setUp(self):
        self.comp = c.Competition.objects.create(name="Liga", sofascore_id=17)
        self.season = c.Season.objects.create(name="26/27", competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        self.team = c.Team.objects.create(name="T", sofascore_id=1)
        self.with_photo = c.Player.objects.create(name="Com foto", sofascore_id=10, team=self.team)
        self.without = c.Player.objects.create(name="Sem foto", sofascore_id=11, team=self.team)
        self.outside = c.Player.objects.create(name="Fora do escopo", sofascore_id=12, team=self.team)
        for player in (self.with_photo, self.without):
            c.PlayerSeason.objects.create(player=player, team=self.team, season=self.season)

    def test_to_webp_shrinks_and_rejects_non_images(self):
        data = photos.to_webp(png((400, 300)))
        image = Image.open(io.BytesIO(data))
        self.assertEqual(image.format, "WEBP")
        self.assertLessEqual(max(image.size), photos.MAX_SIDE)
        with self.assertRaises(ValueError):
            photos.to_webp(b"<html>nao e imagem</html>")

    @override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
    def test_downloads_only_in_scope_players_and_remembers_players_without_photo(self):
        def fake(pid):
            return png() if pid == 10 else None
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media), \
                patch.object(photos, "fetch", side_effect=fake) as fetch, patch.object(photos.time, "sleep"):
            call_command("download_player_photos", "--no-export", verbosity=0)
            self.with_photo.refresh_from_db()
            self.assertTrue(self.with_photo.photo.name.startswith("players/10"))
            self.assertEqual(sorted(call.args[0] for call in fetch.call_args_list), [10, 11])  # 12 fica fora do escopo
            fetch.reset_mock()
            call_command("download_player_photos", "--no-export", verbosity=0)  # nada a refazer
            fetch.assert_not_called()

    @override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
    def test_stops_at_first_block(self):
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media), \
                patch.object(photos, "fetch", side_effect=photos.Blocked("HTTP 403")) as fetch, patch.object(photos.time, "sleep"):
            with self.assertRaises(CommandError):  # a fila de coleta usa esse erro para pausar
                call_command("download_player_photos", "--no-export", verbosity=0)
        self.assertEqual(fetch.call_count, 1)
