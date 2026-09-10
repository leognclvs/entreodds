"""
Coleta automática de jogos AO VIVO. Roda por cron a cada ~1 min enquanto
houver jogo em andamento.

O que faz (tudo via SportMonks, cache-through):
  1. `/livescores/inplay` (1 chamada) → jogos em andamento agora.
  2. Filtra pelos jogos das ligas rastreadas (`TrackedLeague`).
  3. Pra cada jogo vivo: força o refresh do detalhe da partida
     (`fixture:<id>` — placar/lances/estatística que a tela de partida lê),
     grava as linhas jogador×partida, e marca a liga como "mexeu".
  4. Pra cada liga com jogo vivo: força o refresh de classificação e
     tabela de jogos daquela temporada.
  5. Atualiza o cache `livescores` (faixa AO VIVO da Home).

Sai em silêncio (sem custo) quando não há jogo vivo.

    ./venv/Scripts/python manage.py sync_live

Cron sugerido (Railway / crontab), a cada minuto:
    * * * * * cd /app && python manage.py sync_live >> /var/log/sync_live.log 2>&1
"""

import time

from django.core.management.base import BaseCommand

from apps.sportmonks import client
from apps.sportmonks.client import SportmonksError
from apps.sportmonks.models import TrackedLeague
from apps.sportmonks.sync import store_fixture_player_stats


class Command(BaseCommand):
    help = "Atualiza o cache dos jogos ao vivo das ligas rastreadas (rodar por cron)."

    def add_arguments(self, parser):
        parser.add_argument("--sleep", type=float, default=0.3, help="Pausa entre chamadas, em segundos.")

    def handle(self, *args, **opts):
        ligas = list(TrackedLeague.objects.filter(is_active=True))
        if not ligas:
            self.stdout.write("Nenhuma liga rastreada — nada a fazer.")
            return
        season_por_liga = {lg.sm_league_id: lg.sm_season_id for lg in ligas}
        rastreadas = set(season_por_liga)

        try:
            inplay = client.force_refresh("livescores", client.load_livescores_inplay, "livescores")
        except SportmonksError as exc:
            self.stderr.write(self.style.ERROR(f"livescores falhou: {exc}"))
            return

        vivos = [f for f in inplay if f.get("league_id") in rastreadas]
        if not vivos:
            self.stdout.write("Sem jogo ao vivo nas ligas rastreadas.")
            return

        self.stdout.write(f"{len(vivos)} jogo(s) ao vivo — atualizando…")
        ligas_mexidas = set()
        for fx in vivos:
            fid = fx.get("id")
            try:
                detalhe = client.force_refresh(
                    f"fixture:{fid}", lambda: client.load_fixture_detail(fid), "fixture"
                )
                store_fixture_player_stats(detalhe)
                ligas_mexidas.add(fx.get("league_id"))
                self.stdout.write(f"  ✓ {fx.get('name')}")
            except SportmonksError as exc:
                self.stderr.write(self.style.WARNING(f"  ! fixture {fid}: {exc}"))
            time.sleep(opts["sleep"])

        for league_id in ligas_mexidas:
            season_id = season_por_liga[league_id]
            for kind, loader in (
                ("standings", lambda s=season_id: client.load_standings(s)),
                ("fixtures", lambda s=season_id: client.load_fixtures(s)),
            ):
                try:
                    client.force_refresh(f"{kind}:{season_id}", loader, kind)
                except SportmonksError as exc:
                    self.stderr.write(self.style.WARNING(f"  ! {kind}:{season_id}: {exc}"))
                time.sleep(opts["sleep"])

        rate = client.rate_snapshot()
        self.stdout.write(self.style.SUCCESS(
            f"OK — {len(vivos)} jogos, {len(ligas_mexidas)} liga(s) atualizadas. Restam {rate.get('remaining', '?')} req."
        ))
