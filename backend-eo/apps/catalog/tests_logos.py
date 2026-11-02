import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate

from .logos import DirectoryParser, LogoError, matches, save_logo, valid_asset
from .models import Team
from .views import FootballLogoDirectoryView, TeamViewSet

ASSET = "https://assets.football-logos.cc/logos/england/256x256/arsenal.123abc.png"
ITEM = {"slug": "arsenal", "country": "england", "kind": "team", "name": "Arsenal", "image_url": ASSET, "page_url": "https://football-logos.cc/england/arsenal/"}


class LogoTests(TestCase):
    def test_parser_distinguishes_competition_and_team(self):
        html = '<section id="english-premier-league" data-logo-section="Premier League"><div data-logo-id="english-premier-league"><img alt="Premier League logo" src="https://assets.football-logos.cc/logos/england/256x256/english-premier-league.123.png"></div><div data-logo-id="arsenal"><img alt="Arsenal logo" src="' + ASSET + '"></div></section>'
        parser = DirectoryParser("england")
        parser.feed(html)
        self.assertEqual(parser.items["arsenal"]["kind"], "team")
        self.assertEqual(parser.items["english-premier-league"]["kind"], "competition")

    def test_matching_is_exact_or_an_explicit_alias_and_preserves_ambiguity(self):
        obj = SimpleNamespace(name="Arsenal FC", short_name="")
        self.assertEqual(matches(obj, [ITEM]), [ITEM])
        self.assertFalse(matches(SimpleNamespace(name="Manchester City", short_name=""), [ITEM]))
        self.assertEqual(len(matches(obj, [ITEM, {**ITEM, "slug": "arsenal-other"}])), 2)

    def test_download_rejects_non_source_domains_and_paths(self):
        for value in ("http://assets.football-logos.cc/logos/england/256x256/arsenal.123.png", "https://example.com/logo.png", "https://api.sofascore.com/api/v1/team/1/image", "https://assets.football-logos.cc/logos/england/256x256/arsenal.svg"):
            self.assertFalse(valid_asset(value))

    def test_valid_png_is_saved_locally_and_existing_manual_image_is_preserved(self):
        output = io.BytesIO()
        Image.new("RGBA", (256, 256), (255, 0, 0, 255)).save(output, format="PNG")
        response = SimpleNamespace(status_code=200, iter_content=lambda size: [output.getvalue()])
        with TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            team = Team.objects.create(name="Arsenal", country="England")
            with patch("apps.catalog.logos.requests.get") as get:
                get.return_value.__enter__.return_value = response
                self.assertTrue(save_logo(team, ITEM))
                self.assertTrue(Path(team.logo.path).exists())
                self.assertEqual(team.logo_source_url, ITEM["page_url"])
                self.assertFalse(save_logo(team, ITEM))
                self.assertEqual(get.call_count, 1)
            team.logo.save("manual.png", ContentFile(output.getvalue()))
            with patch("apps.catalog.logos.requests.get") as get:
                self.assertFalse(save_logo(team, ITEM))
                get.assert_not_called()

    def test_directory_and_assignment_are_staff_only(self):
        factory = APIRequestFactory()
        request = factory.get("/?country=England")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=False))
        with patch("apps.catalog.logos.requests.get") as get:
            self.assertEqual(FootballLogoDirectoryView.as_view()(request).status_code, 403)
            get.assert_not_called()
        team = Team.objects.create(name="Arsenal")
        request = factory.post("/", {"country": "england", "slug": "arsenal"})
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=False))
        self.assertEqual(TeamViewSet.as_view({"post": "football_logo"})(request, pk=team.pk).status_code, 403)

    def test_a_competition_logo_cannot_be_assigned_to_a_team(self):
        team = Team.objects.create(name="Arsenal", country="England")
        request = APIRequestFactory().post("/", {"country": "england", "slug": "premier-league"})
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=True))
        with patch("apps.catalog.logos.directory", return_value=[{**ITEM, "slug": "premier-league", "kind": "competition"}]), patch("apps.catalog.logos.save_logo") as save:
            self.assertEqual(TeamViewSet.as_view({"post": "football_logo"})(request, pk=team.pk).status_code, 400)
            save.assert_not_called()
