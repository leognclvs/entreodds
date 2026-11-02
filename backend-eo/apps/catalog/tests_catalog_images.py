from pathlib import Path
from tempfile import TemporaryDirectory
from django.core.management import call_command
from django.http import Http404
from django.test import TestCase, RequestFactory, override_settings
from .media import catalog_image
from .models import Team


class CatalogImageTests(TestCase):
    def test_deploy_restores_only_media_and_can_be_repeated(self):
        with TemporaryDirectory() as root:
            base = Path(root, "source")
            image = base / "data/catalog-images/teams/home.png"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"public-image")
            media = Path(root, "media")
            with override_settings(BASE_DIR=base, MEDIA_ROOT=media):
                call_command("restore_catalog_images", verbosity=0)
                call_command("restore_catalog_images", verbosity=0)
                self.assertEqual(Path(media, "teams/home.png").read_bytes(), b"public-image")
                self.assertFalse(Team.objects.exists())

    def test_production_serves_known_catalog_images_without_exposing_other_files(self):
        with TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root, DEBUG=False):
            Path(root, "teams").mkdir()
            Path(root, "teams/home.png").write_bytes(b"public-image")
            Path(root, "teams/private.png").write_bytes(b"not-referenced")
            Team.objects.create(name="Home", logo="teams/home.png")
            response = catalog_image(RequestFactory().get("/media/teams/home.png"), "teams/home.png")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), b"public-image")
            response.close()
            for path in ("teams/private.png", "../.env", "accounts/private.png"):
                with self.assertRaises(Http404):
                    catalog_image(RequestFactory().get("/media/" + path), path)
