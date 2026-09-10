"""
Cadastra as ligas iniciais rastreadas na api-football (Brasileirão Série A,
Premier League, Champions League — temporada 2024). Idempotente: pula o que
já existe. Busca nome/país/logo na API (1 requisição por liga nova).

    ./venv/Scripts/python manage.py seed_tracked_leagues
"""

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.apifootball import client
from apps.apifootball.client import ApiFootballError
from apps.apifootball.models import TrackedLeague

LIGAS = [
    {"api_league_id": 71, "season": 2024, "slug": "brasileirao-serie-a", "sort_order": 1},
    {"api_league_id": 39, "season": 2024, "slug": "premier-league", "sort_order": 2},
    {"api_league_id": 2, "season": 2024, "slug": "champions-league", "sort_order": 3},
]


class Command(BaseCommand):
    help = "Cadastra as ligas iniciais rastreadas na api-football (idempotente)."

    def handle(self, *args, **options):
        for cfg in LIGAS:
            existente = TrackedLeague.objects.filter(
                api_league_id=cfg["api_league_id"], season=cfg["season"]
            ).first()
            if existente:
                self.stdout.write(f"= já existe: {existente}")
                continue

            try:
                meta = client.fetch_league_meta(cfg["api_league_id"], cfg["season"])
            except ApiFootballError as exc:
                self.stderr.write(self.style.ERROR(f"! {cfg['slug']}: {exc}"))
                meta = {"name": "", "country": "", "logo": ""}

            slug = cfg["slug"] or slugify(f"{meta['name']}-{cfg['season']}")
            liga = TrackedLeague.objects.create(
                api_league_id=cfg["api_league_id"],
                season=cfg["season"],
                slug=slug,
                sort_order=cfg["sort_order"],
                **meta,
            )
            self.stdout.write(self.style.SUCCESS(f"+ criada: {liga}"))
