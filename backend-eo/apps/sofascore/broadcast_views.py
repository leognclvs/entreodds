"""API da transmissão ao vivo. Controle só para a equipe; a saída é pública e somente leitura (o OBS não faz login)."""
import logging
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog import models as catalog
from apps.core.permissions import IsStaffOnly
from . import broadcast, ratelimit
from .live_overlay import LiveOverlay
from .models import ApiCache, TrackedLeague
from .transform import live_clock, regular_goals, team_logo_url

BACKEND = Path(__file__).resolve().parents[2]


def spawn_collector():
    """No computador local, o painel inicia o coletor num processo próprio (sobrevive ao recarregamento do servidor).
    Em servidor (DEBUG=False), o processo é um serviço à parte: `python manage.py run_broadcast_collector`."""
    if not settings.DEBUG:
        return False
    folder = BACKEND / ".collector"
    folder.mkdir(exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with (folder / f"broadcast-{timezone.localdate():%Y-%m-%d}.log").open("a", encoding="utf-8") as output:
        subprocess.Popen([sys.executable, "-u", str(BACKEND / "manage.py"), "run_broadcast_collector"], cwd=BACKEND, stdout=output,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=flags, env={**os.environ, "PYTHONUTF8": "1"})
    return True


def todays_matches():
    """Jogos das ligas ativas de 4 h atrás até as próximas 18 h, com placar e relógio ao vivo."""
    pairs = set(TrackedLeague.objects.filter(is_active=True).values_list("tournament_id", "season_id"))
    if not pairs:
        return []
    scope = Q()
    for tournament, season in pairs:
        scope |= Q(competition__sofascore_id=tournament, season__sofascore_id=season)
    now = timezone.now()
    overlay = LiveOverlay()
    matches = list(catalog.Match.objects.filter(scope, sofascore_id__isnull=False).filter(
        Q(date__gte=now - timedelta(hours=4), date__lte=now + timedelta(hours=18)) | Q(sofascore_id__in=[int(i) for i in overlay.updates]))
        .exclude(status__in=["canceled", "postponed"]).select_related("home_team", "away_team", "competition")
        .defer("stats_total", "stats_first_half", "stats_second_half").order_by("date"))
    out = []
    for match in matches:
        update = overlay.updates.get(str(match.sofascore_id))
        event, stamp = update if update else (None, None)
        state = (event or {}).get("status", {}).get("type")
        status = "live" if state == "inprogress" else "finished" if state == "finished" or match.status == "finished" else "scheduled"
        home, away = match.home_team, match.away_team
        score = (regular_goals(event.get("homeScore")), regular_goals(event.get("awayScore"))) if event and status != "scheduled" else \
            (match.home_score, match.away_score) if status == "finished" else (None, None)
        out.append(dict(event_id=match.sofascore_id, date=match.date.isoformat(), competition=match.competition_name or match.competition.name,
                        brazilian=match.competition.sofascore_id == 325, status=status, clock=live_clock(event, now=now.timestamp()) if status == "live" else None,
                        home=match.home_team_name, away=match.away_team_name, home_score=score[0], away_score=score[1],
                        home_logo=team_logo_url(home.sofascore_id) if home and home.sofascore_id else None,
                        away_logo=team_logo_url(away.sofascore_id) if away and away.sofascore_id else None))
    return sorted(out, key=lambda m: ({"live": 0, "scheduled": 1, "finished": 2}[m["status"]], not m["brazilian"], m["date"]))


def panel_state():
    status = broadcast.read_state(broadcast.STATUS)
    blocked = ratelimit.shared_block_until()
    return dict(control=broadcast.read_state(broadcast.CONTROL), status=status, online=broadcast.status_online(status),
                blocked_until=blocked.isoformat() if blocked else None, output=broadcast.read_output(),
                server_time=timezone.now().isoformat())


class BroadcastPanelView(APIView):
    permission_classes = [IsStaffOnly]

    def get(self, request):
        state = panel_state()
        if request.query_params.get("matches"):
            state["matches"] = todays_matches()
        return Response(state)

    def post(self, request):
        action = request.data.get("action")
        try:
            if action == "start":
                broadcast.start(scope=request.data.get("scope", "all"), cadence=int(request.data.get("cadence", 30)),
                                hours=int(request.data.get("hours", broadcast.DEFAULT_HOURS)))
                if not broadcast.status_online(broadcast.read_state(broadcast.STATUS)):
                    try:
                        spawn_collector()
                    except OSError:
                        logging.getLogger(__name__).exception("Não foi possível iniciar o coletor da transmissão.")
            elif action == "stop":
                broadcast.stop()
            elif action == "output":
                changes = request.data.get("changes")
                if not isinstance(changes, dict):
                    raise ValueError("Informe as mudanças da saída.")
                broadcast.set_output(changes)
            else:
                raise ValueError("Ação desconhecida.")
        except (TypeError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(panel_state())


class BroadcastOutputView(APIView):
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        output = broadcast.read_output()
        match = broadcast.match_snapshot(output["event_id"]) if output.get("event_id") else None
        return Response(dict(output=output, match=match, server_time=timezone.now().isoformat()))
