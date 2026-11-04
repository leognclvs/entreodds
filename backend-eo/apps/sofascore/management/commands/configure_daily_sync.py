from datetime import time

from django.core.management.base import BaseCommand
from django.db.models import Max

from apps.sofascore.models import TrackedLeague


class Command(BaseCommand):
    help = (
        "Liga a atualização diária (horário fixo) da temporada mais recente de cada campeonato e "
        "desliga a das temporadas antigas. Só mexe em ligas ainda sem horário definido, então é "
        "seguro rodar a cada deploy; ajustes feitos à mão no admin são preservados."
    )

    def add_arguments(self, parser):
        parser.add_argument("--start", default="03:00", help="Primeiro horário (fuso do site). Padrão 03:00.")
        parser.add_argument("--step", type=int, default=5, help="Minutos entre uma liga e outra. Padrão 5.")

    def handle(self, *args, **options):
        hour, minute = (int(p) for p in options["start"].split(":"))
        step = max(1, options["step"])
        leagues = list(TrackedLeague.objects.order_by("sort_order", "name", "tournament_id"))
        latest = dict(TrackedLeague.objects.values_list("tournament_id").annotate(m=Max("season_id")))
        # A temporada mais recente é a de maior season_id do torneio.
        used = {league.sync_daily_time for league in leagues if league.sync_daily_time}
        slot = hour * 60 + minute
        on = off = 0
        for league in leagues:
            if league.sync_daily_time:
                continue
            if latest.get(league.tournament_id) != league.season_id:
                if league.sync_enabled:
                    league.sync_enabled = False
                    league.save(update_fields=["sync_enabled"])
                    off += 1
                continue
            while time(slot // 60 % 24, slot % 60) in used:
                slot += step
            league.sync_daily_time = time(slot // 60 % 24, slot % 60)
            league.sync_enabled = True
            league.next_sync_at = None
            league.save(update_fields=["sync_daily_time", "sync_enabled", "next_sync_at"])
            used.add(league.sync_daily_time)
            slot += step
            on += 1
        self.stdout.write(f"Atualização diária ligada em {on} liga(s); desligada em {off} temporada(s) antiga(s).")
