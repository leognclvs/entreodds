"""Explicit cleanup authorized by the user: Premier League 2026/27 only."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from apps.catalog import models as c
from apps.sofascore.models import ApiCache, CatalogImportState, SyncRun, TrackedLeague
from apps.sofascore import scope


class Command(BaseCommand):
    help = "Remove dados fora da Premier League 2026/27. Sem --apply, apenas mostra o plano."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--pause", action="store_true")

    def handle(self, *args, **options):
        if options["pause"]:
            TrackedLeague.objects.update(sync_enabled=False, is_active=False)
            SyncRun.objects.filter(status__in=["pending", "running"]).update(status="failed", error="Coleta interrompida para restringir o catálogo à Premier League 2026/27.", finished_at=timezone.now())
            self.stdout.write("Coletas e fila pausadas.")
            return
        ids = scope.team_ids()
        if not ids or len(ids) != 20:
            raise CommandError(f"A limpeza exige os 20 participantes verificados; encontrados: {len(ids or [])}.")
        competition = c.Competition.objects.get(sofascore_id=17)
        season = c.Season.objects.get(sofascore_id=96668, competition=competition)
        eligible_players = set(c.Player.objects.filter(team__sofascore_id__in=ids).values_list("pk", flat=True))
        # Team page rosters are the authoritative list; transfer-history references are excluded.
        roster_ids = set()
        for row in ApiCache.objects.filter(kind="page").iterator():
            p = row.payload.get("props", {})
            if p.get("teamDetails", {}).get("id") in ids:
                roster = p.get("players") or {}
                for item in roster.get("players", []) if isinstance(roster, dict) else roster:
                    if item.get("player", {}).get("id"):
                        roster_ids.add(item["player"]["id"])
        if roster_ids:
            eligible_players = set(c.Player.objects.filter(sofascore_id__in=roster_ids).values_list("pk", flat=True))
        plan = {"competitions_remove": c.Competition.objects.exclude(pk=competition.pk).count(),
                "seasons_remove": c.Season.objects.exclude(pk=season.pk).count(),
                "teams_remove": c.Team.objects.exclude(sofascore_id__in=ids).count(),
                "players_remove": c.Player.objects.exclude(pk__in=eligible_players).count(),
                "matches_remove": c.Match.objects.exclude(competition=competition, season=season).count(),
                "transfers_remove": c.PlayerTransfer.objects.count(),
                "tracked_remove": TrackedLeague.objects.exclude(tournament_id=17, season_id=96668).count()}
        self.stdout.write(str(plan))
        self.stdout.write(f"Manter: 20 times, {len(eligible_players)} jogadores dos elencos verificados.")
        if not options["apply"]:
            return
        with transaction.atomic():
            TrackedLeague.objects.update(sync_enabled=False)
            c.PlayerTransfer.objects.all().delete()
            c.Match.objects.exclude(competition=competition, season=season).delete()
            c.Competition.objects.exclude(pk=competition.pk).delete()
            c.Season.objects.exclude(pk=season.pk).delete()
            c.Player.objects.exclude(pk__in=eligible_players).delete()
            c.Team.objects.exclude(sofascore_id__in=ids).delete()
            c.Country.objects.exclude(name="England").delete()
            TrackedLeague.objects.exclude(tournament_id=17, season_id=96668).delete()
            TrackedLeague.objects.filter(tournament_id=17, season_id=96668).update(is_active=True, sync_enabled=False)
            # Delete off-scope cache too, so replay cannot restore excluded records.
            delete_ids = []
            for row in ApiCache.objects.all().iterator():
                key, p = row.cache_key, row.payload
                keep = False
                if key.startswith("page:"):
                    props = p.get("props", {})
                    if props.get("uniqueTournament"):
                        keep = props["uniqueTournament"].get("id") == 17 and props.get("info", {}).get("season", {}).get("id") == 96668
                    elif props.get("teamDetails"):
                        keep = props["teamDetails"].get("id") in ids
                    elif props.get("event"):
                        keep = scope.event_allowed(props["event"])
                    elif props.get("player"):
                        keep = props["player"].get("id") in roster_ids
                elif key in {"standings:17:96668", "fixtures:17:96668", "topscorers:17:96668", "source:tournament:17"}:
                    keep = True
                elif key.startswith(("team:", "team-players:", "source:team:")):
                    keep = key.rsplit(":", 1)[-1].isdigit() and int(key.rsplit(":", 1)[-1]) in ids
                elif key.startswith(("player:", "source:player:")):
                    keep = key.rsplit(":", 1)[-1].isdigit() and int(key.rsplit(":", 1)[-1]) in roster_ids
                elif key.startswith(("event:", "event-stats:", "event-lineups:", "event-incidents:", "postmatch:", "source:event:")):
                    eid = key.rsplit(":", 1)[-1]
                    keep = eid.isdigit() and c.Match.objects.filter(sofascore_id=int(eid), competition=competition, season=season).exists()
                if not keep:
                    delete_ids.append(row.pk)
            ApiCache.objects.filter(pk__in=delete_ids).delete()
            CatalogImportState.objects.all().delete()
        self.stdout.write(self.style.SUCCESS("Catálogo e cache restritos à Premier League 2026/27. Coleta permanece pausada."))
