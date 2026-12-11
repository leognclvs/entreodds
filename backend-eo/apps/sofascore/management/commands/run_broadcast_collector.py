import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.sofascore import broadcast

#: Desligado por este tempo, o processo encerra; o botão "Ligar coleta" do painel inicia outro. É curto porque o sinal de vida é uma
#: escrita no `ApiCache`, e a coleta de lacuna só começa com 1 minuto sem escritas.
IDLE_EXIT_SECONDS = 15


class Command(BaseCommand):
    help = "Coletor da transmissão ao vivo: obedece ao painel /admin/transmissao e para no primeiro bloqueio do Sofascore."

    def handle(self, *args, **options):
        if broadcast.status_online(broadcast.read_state(broadcast.STATUS)):
            self.stdout.write("Já há um coletor da transmissão em execução.")
            return
        projector = broadcast.Projector()
        projector.start()
        collector = broadcast.Collector(project=projector.add)
        state, control, read_at, beat_at, idle_since = "idle", {}, 0.0, 0.0, time.monotonic()
        self.stdout.write("Coletor da transmissão iniciado.")
        try:
            while True:
                requested = False
                try:
                    close_old_connections()
                    if time.monotonic() - read_at >= 2:
                        control, read_at = broadcast.read_state(broadcast.CONTROL), time.monotonic()
                    previous = state
                    new_state, requested = broadcast.run_once(collector, control)
                    # Depois de parar por limite ou bloqueio, o motivo continua visível até a coleta ser ligada de novo.
                    state = previous if new_state == "idle" and previous in ("limit", "blocked") else new_state
                    if new_state in ("limit", "blocked"):
                        control, read_at = {**control, "running": False}, time.monotonic()
                    if state != previous or time.monotonic() - beat_at >= 5:
                        broadcast.write_state(broadcast.STATUS, collector.snapshot(state))
                        beat_at = time.monotonic()
                        if state != previous:
                            self.stdout.write(f"estado: {state} | pedidos: {collector.requests} {collector.last_error}")
                except Exception:
                    logging.getLogger(__name__).exception("Falha no coletor da transmissão; nova tentativa em 5 s.")
                    time.sleep(5)
                if control.get("running"):
                    idle_since = time.monotonic()
                elif time.monotonic() - idle_since > IDLE_EXIT_SECONDS:
                    break
                if not requested:
                    time.sleep(0.5 if control.get("running") else 2)
        except KeyboardInterrupt:
            pass
        finally:
            projector.stopping = True
            try:
                ended = state if state in ("limit", "blocked") else "stopped"      # o motivo da parada continua no painel
                broadcast.write_state(broadcast.STATUS, {**collector.snapshot(ended), "heartbeat": None})
            except Exception:
                logging.getLogger(__name__).exception("Não foi possível registrar o encerramento.")
            self.stdout.write("Coletor da transmissão encerrado.")
