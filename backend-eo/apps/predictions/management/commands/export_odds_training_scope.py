"""Export a read-only collection scope, without touching live odds or model settings."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db.models import Count, Q
from django.utils import timezone

from apps.catalog.models import Competition, Match, Season, Team


class Command(BaseCommand):
    help = "Exporta campeonatos com pelo menos quatro edições cadastradas para a coleta histórica."

    def add_arguments(self, parser):
        parser.add_argument("--output", required=True)

    def handle(self, *args, **options):
        competitions = []
        for competition in Competition.objects.order_by("name"):
            seasons = []
            for season in Season.objects.filter(competition=competition).order_by("year_start", "name"):
                counts = season.partidas.aggregate(total=Count("id"), finished=Count("id", filter=Q(status="finished")))
                seasons.append({"id": str(season.pk), "name": season.name, "status": season.status,
                                "start_date": season.start_date, "end_date": season.end_date, **counts})
            competitions.append({"id": str(competition.pk), "name": competition.name, "country": competition.country,
                                 "sofascore_id": competition.sofascore_id, "oddspedia_url": competition.oddspedia_url,
                                 "seasons": seasons})
        eligible = [c for c in competitions if len(c["seasons"]) >= 4]
        matches = list(Match.objects.filter(competition_id__in=[c["id"] for c in eligible], status="finished")
                       .order_by("date").values("id", "competition_id", "season_id", "date", "home_team_name",
                                                "away_team_name", "home_team_id", "away_team_id", "sofascore_id",
                                                "home_score", "away_score"))
        snapshot = {"schema_version": 1, "exported_at": timezone.now(), "source": "EntreOdds catalog; read only",
                    "eligibility": "at least four registered editions; only finished matches",
                    "competitions": competitions, "eligible_competitions": [c["name"] for c in eligible],
                    "matches": matches,
                    "teams": list(Team.objects.values("id", "name", "short_name", "oddspedia_team_id", "oddspedia_team_name"))}
        destination = Path(options["output"]).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        temporary.replace(destination)
        self.stdout.write(f"{len(eligible)} campeonatos elegíveis; {len(matches)} partidas encerradas. Snapshot: {destination}")
