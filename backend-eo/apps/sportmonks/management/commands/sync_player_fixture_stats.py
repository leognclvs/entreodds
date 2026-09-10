"""
Preenche `PlayerFixtureStat` em massa para uma liga rastreada: varre as
partidas ENCERRADAS da temporada e, pra cada uma, baixa o detalhe (escalação
+ stats) e grava as linhas jogador×partida.

    ./venv/Scripts/python manage.py sync_player_fixture_stats brasileirao-serie-a

Custo: ~1 chamada por partida (uma temporada de liga = ~380). Use com
consciência da cota (o comando mostra o `rate_limit` a cada 25 partidas).
"""

import time

from django.core.management.base import BaseCommand, CommandError

from apps.sportmonks import client
from apps.sportmonks.client import SportmonksError
from apps.sportmonks.models import TrackedLeague
from apps.sportmonks.sync import store_fixture_player_stats
from apps.sportmonks.transform import _match_status


class Command(BaseCommand):
    help = "Preenche PlayerFixtureStat a partir das partidas encerradas de uma liga rastreada."

    def add_arguments(self, parser):
        parser.add_argument("slug", help="slug da TrackedLeague (ver /admin/sportmonks).")
        parser.add_argument("--limit", type=int, default=0, help="Máximo de partidas a processar (0 = todas).")
        parser.add_argument("--sleep", type=float, default=0.3, help="Pausa entre chamadas, em segundos.")

    def handle(self, *args, **opts):
        try:
            liga = TrackedLeague.objects.get(slug=opts["slug"])
        except TrackedLeague.DoesNotExist:
            raise CommandError(f"Liga '{opts['slug']}' não encontrada.")

        try:
            fixtures = client.load_fixtures(liga.sm_season_id)
        except SportmonksError as exc:
            raise CommandError(str(exc))

        encerradas = [f for f in fixtures if _match_status(f.get("state")) == "finished"]
        if opts["limit"]:
            encerradas = encerradas[: opts["limit"]]
        self.stdout.write(f"{liga}: {len(encerradas)} partidas encerradas a processar.")

        total_linhas = 0
        for i, fx in enumerate(encerradas, 1):
            fid = fx.get("id")
            try:
                detalhe = client.load_fixture_detail(fid)
                n = store_fixture_player_stats(detalhe)
                total_linhas += n
            except SportmonksError as exc:
                self.stderr.write(self.style.WARNING(f"  ! fixture {fid}: {exc}"))
                continue
            if i % 25 == 0:
                rate = client.rate_snapshot()
                self.stdout.write(f"  {i}/{len(encerradas)} — {total_linhas} linhas — restam {rate.get('remaining', '?')}")
            time.sleep(opts["sleep"])

        self.stdout.write(self.style.SUCCESS(f"OK — {total_linhas} linhas jogador×partida gravadas."))
