"""Transmissão ao vivo: controle, coletor com prioridade para o jogo no ar e a "foto" da partida usada nas telas.

Estado compartilhado em três linhas do `ApiCache` (sem migração):
  * `broadcast:control` — o que coletar (ligado, abrangência, ritmo, validade e teto de pedidos);
  * `broadcast:output`  — o que a janela de saída mostra (partida, quadro, período, estatísticas);
  * `broadcast:status`  — sinal de vida e contadores do coletor.

Coletor: uma fila de tarefas, UM pedido por vez (o `json_client` já limita o ritmo). Ordem quando há várias vencidas: lista de jogos ao
vivo, jogo no ar, placar/estatísticas/lances dos demais, recursos pesados dos demais. Com o limite de 1 pedido/s e muitos jogos, quem
atrasa são os demais, nunca o jogo no ar. O primeiro 403/429 desliga a coleta. A gravação no catálogo (lenta) roda em outra thread,
para não atrasar a próxima leitura; as telas leem direto o `ApiCache`.
"""
import logging
import os
import threading
import uuid
from datetime import timedelta
from pathlib import Path

from django.db import close_old_connections
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.catalog import metrics
from . import client, live, ratelimit
from .catalog_sync import project_cache
from .models import ApiCache
from .public_pages import NotProvided, PageBlocked, Unavailable
from .transform import live_clock, regular_goals, team_logo_url

logger = logging.getLogger(__name__)

CONTROL, OUTPUT, STATUS = "broadcast:control", "broadcast:output", "broadcast:status"
VIEWS = ("vazio", "placar", "estatisticas", "lances", "finalizacoes", "momento", "escalacoes")
PERIODS = ("ALL", "1ST", "2ND")
CADENCES = (15, 30, 60)
DEFAULT_STATS = ["ballPossession", "expectedGoals", "totalShotsOnGoal", "shotsOnGoal", "bigChanceCreated", "cornerKicks", "fouls",
                 "yellowCards", "accuratePasses", "goalkeeperSaves"]
MAX_STATS = 10
DEFAULT_HOURS, MAX_HOURS = 4, 8
MAX_REQUESTS = 12000
HEARTBEAT_SECONDS = 25          # sem sinal por mais que isso, o coletor é considerado parado
MISSING_RETRY = 300             # recurso que a fonte ainda não publica (404)
COLLECTION_LOCK = Path(__file__).resolve().parents[2] / "coleta" / ".coleta.lock"

#: nome -> (chave do cache, sufixo do ApiCache, intervalo no ar, intervalo dos demais) em múltiplos do ritmo escolhido
RESOURCES = {
    "statistics": ("event-stats", "", 1, 1),
    "incidents": ("event-incidents", "", 1, 1),
    "lineups": ("event-lineups", "", 2, 10),
    "shotmap": ("event-extra", "shotmap", 2, 10),
    "momentum": ("event-extra", "graph/momentum", 2, 10),
    "average_positions": ("event-extra", "average-positions", 4, 20),
}
CORE = ("statistics", "incidents")
PROJECTED = ("event", "statistics", "incidents", "lineups")


def cache_key(eid, name):
    if name == "event":
        return f"event:{eid}"
    prefix, suffix = RESOURCES[name][:2]
    return f"{prefix}:{eid}" + (f":{suffix}" if suffix else "")


def _load(eid, name):
    if name == "event":
        return client.load_event(eid)
    if name == "statistics":
        data = client.load_event_statistics(eid)
        valid = isinstance(data, list) and bool(data)
    elif name == "lineups":
        data = client.load_event_lineups(eid)
        valid = isinstance(data, dict) and any((data.get(side) or {}).get("players") for side in ("home", "away"))
    elif name == "incidents":
        data = client.load_event_incidents(eid)
        valid = isinstance(data, list)
    else:
        data = client.load_event_extra(eid, RESOURCES[name][1])
        valid = bool(data)
    if not valid:
        raise NotProvided("A fonte ainda não publicou este recurso.")
    return data


def read_state(key):
    row = ApiCache.objects.filter(cache_key=key).first()
    return dict(row.payload) if row and isinstance(row.payload, dict) else {}


def write_state(key, payload):
    now = timezone.now()
    if not ApiCache.objects.filter(cache_key=key).update(payload=payload, fetched_at=now):
        ApiCache.objects.update_or_create(cache_key=key, defaults={"kind": "live_status", "payload": payload, "fetched_at": now})


def start(scope="all", cadence=30, hours=DEFAULT_HOURS):
    if scope not in ("all", "on_air") or cadence not in CADENCES or not 1 <= hours <= MAX_HOURS:
        raise ValueError("Abrangência, ritmo ou duração inválidos.")
    blocked = ratelimit.shared_block_until()
    if blocked:
        raise ValueError(f"O Sofascore bloqueou a coleta neste computador. Nova tentativa só depois das {timezone.localtime(blocked):%H:%M}.")
    now = timezone.now()
    control = dict(running=True, session=uuid.uuid4().hex, scope=scope, cadence=cadence, started_at=now.isoformat(),
                   expires_at=(now + timedelta(hours=hours)).isoformat(), max_requests=MAX_REQUESTS)
    write_state(CONTROL, control)
    return control


def stop():
    control = {**read_state(CONTROL), "running": False}
    write_state(CONTROL, control)
    return control


def default_output():
    return dict(event_id=None, view="placar", period="ALL", stats=list(DEFAULT_STATS), title="")


def read_output():
    return {**default_output(), **read_state(OUTPUT)}


def set_output(changes):
    output = read_output()
    if "event_id" in changes:
        value = changes["event_id"]
        if value is not None and (isinstance(value, bool) or not str(value).isdigit()):
            raise ValueError("Partida inválida.")
        output["event_id"] = None if value is None else int(value)
    if "view" in changes:
        if changes["view"] not in VIEWS:
            raise ValueError("Quadro desconhecido.")
        output["view"] = changes["view"]
    if "period" in changes:
        if changes["period"] not in PERIODS:
            raise ValueError("Período desconhecido.")
        output["period"] = changes["period"]
    if "stats" in changes:
        values = changes["stats"]
        if not isinstance(values, list) or not all(isinstance(v, str) and len(v) <= 60 for v in values):
            raise ValueError("Lista de estatísticas inválida.")
        output["stats"] = list(dict.fromkeys(values))[:MAX_STATS]
    if "title" in changes:
        output["title"] = str(changes["title"] or "")[:80]
    write_state(OUTPUT, output)
    return output


def status_online(status, now=None):
    beat = parse_datetime(status.get("heartbeat") or "")
    return bool(beat and ((now or timezone.now()) - beat).total_seconds() < HEARTBEAT_SECONDS)


class Projector(threading.Thread):
    """Grava no catálogo o que acabou de chegar, fora do caminho da coleta. Guarda só a versão mais recente de cada chave."""

    def __init__(self):
        super().__init__(name="broadcast-projector", daemon=True)
        self.pending, self.lock, self.wake, self.stopping = {}, threading.Lock(), threading.Event(), False

    def add(self, key, priority):
        with self.lock:
            self.pending[key] = min(priority, self.pending.get(key, priority))
        self.wake.set()

    def take(self):
        with self.lock:
            if not self.pending:
                self.wake.clear()
                return None
            key = min(self.pending, key=self.pending.get)
            del self.pending[key]
            return key

    def run(self):
        while not self.stopping:
            key = self.take()
            if key is None:
                self.wake.wait(1)
                continue
            try:
                close_old_connections()
                row = ApiCache.objects.filter(cache_key=key).first()
                if row:
                    project_cache(row)
            except Exception:
                logger.exception("Não foi possível gravar %s no catálogo.", key)
                close_old_connections()


class Collector:
    """Um passo = no máximo um pedido ao Sofascore. `clock` e `project` são injetáveis para os testes."""

    def __init__(self, project=lambda key, priority: None, clock=timezone.now):
        self.project, self.clock = project, clock
        self.reset(None)

    def reset(self, session):
        self.session, self.requests, self.live, self.live_due = session, 0, {}, None
        self.due, self.finishing, self.coverage = {}, {}, {}
        self.last_error, self.state, self.last_ok = "", "idle", None

    # ── fila ──
    def _wanted(self, control, on_air):
        """{(eid, recurso): (classe de prioridade, intervalo em s)} do que deve estar sendo acompanhado agora."""
        cadence = control.get("cadence", 30)
        ids = set(self.live) if control.get("scope") == "all" else set()
        if on_air in self.live:
            ids.add(on_air)
        wanted = {}
        for eid in ids:
            air = eid == on_air
            if air:
                wanted[(eid, "event")] = (1, cadence * 2)
            for name, (_, _, factor_air, factor_other) in RESOURCES.items():
                priority = 1 if air else 2 if name in CORE else 3
                wanted[(eid, name)] = (priority, cadence * (factor_air if air else factor_other))
        for eid, names in self.finishing.items():
            for name in names:
                wanted[(eid, name)] = (1 if eid == on_air else 2, cadence)
        return wanted

    def next_task(self, control, on_air, now):
        wanted = self._wanted(control, on_air)
        ready = [(priority, self.due.get(task, now - timedelta(seconds=1)), task[0], task[1], interval)
                 for task, (priority, interval) in wanted.items() if self.due.get(task, now) <= now]
        if not ready:
            return None
        priority, _, eid, name, interval = min(ready)
        return eid, name, priority, interval

    # ── execução ──
    def _read_live(self, control, on_air):
        cadence = control.get("cadence", 30)
        events = live.refresh_live_scores(include_details=False)
        self.live = {event["id"]: event for event in events}
        # Jogos que saíram da lista (nesta sessão ou com a coleta desligada) ficam em `live:pending-finish` até a leitura final;
        # sem ela continuariam no site como "ao vivo" para sempre.
        pending = read_state("live:pending-finish").get("ids") or []
        for eid in set(pending) - set(self.live) - set(self.finishing):
            full = control.get("scope") == "all" or eid == on_air
            self.finishing[eid] = ["event", *RESOURCES] if full else ["event"]
            for name in self.finishing[eid]:
                self.due.pop((eid, name), None)
        for eid in set(self.live) & set(self.finishing):
            del self.finishing[eid]
        self.live_due = self.clock() + timedelta(seconds=max(10, cadence // 2) if self.live else 60)

    def _store(self, eid, name, data):
        key, now = cache_key(eid, name), self.clock()
        if name == "event":
            row, changed = live._store_header(data, now)
            if changed:
                live._apply_confirmation(data, now)
        elif not ApiCache.objects.filter(cache_key=key).update(payload=data, fetched_at=now):
            ApiCache.objects.update_or_create(cache_key=key, defaults={"kind": "event", "payload": data, "fetched_at": now})
        return key

    def step(self, control, on_air):
        """Executa a próxima tarefa vencida. Devolve True se fez um pedido. `PageBlocked` sobe para quem chama desligar tudo."""
        now = self.clock()
        if self.live_due is None or now >= self.live_due:
            self.requests += 1
            try:
                self._read_live(control, on_air)
                self.last_ok, self.last_error = self.clock(), ""
            except PageBlocked:
                raise
            except Unavailable as exc:
                self.last_error = f"lista ao vivo: {exc}"[:300]
                self.live_due = self.clock() + timedelta(seconds=20)
            return True
        task = self.next_task(control, on_air, now)
        if not task:
            return False
        eid, name, priority, interval = task
        self.requests += 1
        delay, finished_task = interval, True
        try:
            data = _load(eid, name)
            key = self._store(eid, name, data)
            if name in PROJECTED:
                self.project(key, priority)
            self.coverage.setdefault(eid, {})[name] = {"available": True, "fetched_at": self.clock().isoformat()}
            self.last_ok, self.last_error = self.clock(), ""
        except PageBlocked:
            raise
        except NotProvided:
            delay = max(interval, MISSING_RETRY)
            self.coverage.setdefault(eid, {}).setdefault(name, {"available": False, "fetched_at": None})
        except Unavailable as exc:
            finished_task = False
            self.last_error = f"{name} {eid}: {exc}"[:300]
            self.coverage.setdefault(eid, {}).setdefault(name, {"available": False, "fetched_at": None})["error"] = str(exc)[:200]
        self.due[(eid, name)] = self.clock() + timedelta(seconds=delay)
        if eid in self.finishing and finished_task and name in self.finishing[eid]:
            self.finishing[eid].remove(name)
            if not self.finishing[eid]:
                del self.finishing[eid]
                live._pending_update(remove={eid})
        if eid == on_air and eid in self.coverage:
            write_state(f"live-detail:{eid}", self.coverage[eid])
        return True

    def snapshot(self, state):
        return dict(pid=os.getpid(), heartbeat=self.clock().isoformat(), state=state, session=self.session, requests=self.requests,
                    live=len(self.live), finishing=len(self.finishing), last_ok=self.last_ok.isoformat() if self.last_ok else None,
                    last_error=self.last_error)


def run_once(collector, control):
    """Decide o que fazer neste instante. Devolve (estado, fez_pedido)."""
    now = collector.clock()
    if not control.get("running"):
        return "idle", False
    if control.get("session") != collector.session:
        collector.reset(control.get("session"))
    expires = parse_datetime(control.get("expires_at") or "")
    if (expires and now >= expires) or collector.requests >= control.get("max_requests", MAX_REQUESTS):
        stop()
        return "limit", False
    if ratelimit.shared_block_until():
        stop()
        return "blocked", False
    if COLLECTION_LOCK.exists():
        return "waiting_collection", False
    try:
        requested = collector.step(control, read_output().get("event_id"))
    except PageBlocked as exc:
        collector.last_error = str(exc)[:300]
        stop()
        return "blocked", True
    return "running", requested


# ── "Foto" da partida para as telas ─────────────────────────────────────────
def _header(eid, rows):
    """Cabeçalho mais novo entre a lista ao vivo e a leitura da partida."""
    best = None
    own = rows.get(f"event:{eid}")
    if own and isinstance(own.payload, dict):
        best = (own.payload, own.fetched_at)
    listing = rows.get("live")
    for event in (listing.payload if listing else []):
        if event.get("id") == eid:
            stamp = live._confirmed_at(event, listing.fetched_at)
            ended = best and best[0].get("status", {}).get("type") == "finished"
            if not ended and (not best or stamp >= best[1]):
                best = ({**(best[0] if best else {}), **event}, stamp)
    return best


def _team(raw):
    raw = raw or {}
    colors = raw.get("teamColors") or {}
    return dict(id=raw.get("id"), name=raw.get("name") or "", short=raw.get("nameCode") or (raw.get("shortName") or raw.get("name") or "")[:3].upper(),
                logo=team_logo_url(raw["id"]) if raw.get("id") else None, color=colors.get("primary"))


def _statistics(payload):
    periods = []
    for period in payload if isinstance(payload, list) else []:
        stats = {}
        for group in period.get("groups") or []:
            for item in group.get("statisticsItems") or []:
                key = item.get("key") or item.get("name")
                if key and key not in stats:
                    stats[key] = dict(key=key, label=metrics.LABELS.get(key, item.get("name") or metrics.label(key)), group=group.get("groupName"),
                                      home=item.get("home"), away=item.get("away"), home_value=metrics.number(item.get("homeValue", item.get("home"))),
                                      away_value=metrics.number(item.get("awayValue", item.get("away"))))
        periods.append(dict(period=period.get("period", "ALL"), stats=list(stats.values())))
    return periods


def _name(player):
    return (player or {}).get("shortName") or (player or {}).get("name")


def _incidents(payload):
    out = []
    for item in payload if isinstance(payload, list) else []:
        kind = item.get("incidentType")
        if kind not in ("goal", "card", "substitution", "varDecision", "inGamePenalty") or not isinstance(item.get("isHome"), bool):
            continue
        minute = item.get("time")
        if not isinstance(minute, int) or minute < 0:
            continue
        added = item.get("addedTime")
        player = _name(item.get("playerIn") if kind == "substitution" else item.get("player")) or item.get("playerName") or ""
        other = _name(item.get("playerOut")) if kind == "substitution" else _name(item.get("assist1"))
        out.append(dict(id=item.get("id"), type=kind, detail=item.get("incidentClass"), minute=minute,
                        added=added if isinstance(added, int) and 0 < added < 100 else None, side="home" if item["isHome"] else "away",
                        player=player, other=other, home_score=item.get("homeScore"), away_score=item.get("awayScore"),
                        cancelled=item.get("rescinded") is True or (kind == "varDecision" and item.get("confirmed") is False)))
    return sorted(out, key=lambda i: (i["minute"], i["added"] or 0), reverse=True)


def _shots(payload):
    out = []
    for shot in (payload or {}).get("shotmap") or [] if isinstance(payload, dict) else []:
        point = shot.get("playerCoordinates") or {}
        if point.get("x") is None or point.get("y") is None:
            continue
        out.append(dict(id=shot.get("id"), minute=shot.get("time"), side="home" if shot.get("isHome") else "away", player=_name(shot.get("player")) or "",
                        type=shot.get("shotType"), xg=shot.get("xg"), x=point["x"], y=point["y"]))
    return sorted(out, key=lambda s: s["minute"] or 0)


def _lineups(payload):
    out = {}
    for side in ("home", "away"):
        block = (payload or {}).get(side) or {} if isinstance(payload, dict) else {}
        players = []
        for row in block.get("players") or []:
            stats = row.get("statistics") or {}
            players.append(dict(name=_name(row.get("player")) or "", number=row.get("jerseyNumber") or row.get("shirtNumber"),
                                position=row.get("position"), starter=not row.get("substitute"), rating=metrics.number(stats.get("rating")),
                                minutes=stats.get("minutesPlayed")))
        out[side] = dict(formation=block.get("formation"), players=players)
    return out


def match_snapshot(eid, rows=None):
    """Tudo o que a tela precisa, lido de uma só vez do `ApiCache`. None se a partida não tem nenhum cabeçalho salvo."""
    keys = ["live", cache_key(eid, "event"), *[cache_key(eid, name) for name in RESOURCES]]
    rows = rows or {r.cache_key: r for r in ApiCache.objects.filter(cache_key__in=keys)}
    found = _header(eid, rows)
    if not found:
        return None
    event, stamp = found
    status = (event.get("status") or {}).get("type")

    def payload(name):
        row = rows.get(cache_key(eid, name))
        return row.payload if row else None
    # Relógio calculado AGORA enquanto a leitura é recente; parada a coleta, congela no instante confirmado.
    now = timezone.now()
    reference = now if (now - stamp).total_seconds() <= 90 else stamp
    tournament = event.get("tournament") or {}
    return dict(
        event_id=eid, competition=(tournament.get("uniqueTournament") or {}).get("name") or tournament.get("name") or "",
        round=(event.get("roundInfo") or {}).get("round"), starts_at=event.get("startTimestamp"),
        status="live" if status == "inprogress" else "finished" if status == "finished" else "scheduled",
        status_text=(event.get("status") or {}).get("description"), clock=live_clock(event, now=reference.timestamp()),
        home=_team(event.get("homeTeam")), away=_team(event.get("awayTeam")),
        score=dict(home=regular_goals(event.get("homeScore")), away=regular_goals(event.get("awayScore")),
                   home_penalties=(event.get("homeScore") or {}).get("penalties"), away_penalties=(event.get("awayScore") or {}).get("penalties")),
        venue=(event.get("venue") or {}).get("name"), referee=(event.get("referee") or {}).get("name"),
        periods=_statistics(payload("statistics")), incidents=_incidents(payload("incidents")), shots=_shots(payload("shotmap")),
        momentum=[dict(minute=g.get("minute"), value=g.get("value")) for g in ((payload("momentum") or {}).get("graphPoints") or [])],
        lineups=_lineups(payload("lineups")),
        freshness={"event": stamp.isoformat(), **{name: rows[cache_key(eid, name)].fetched_at.isoformat() for name in RESOURCES if cache_key(eid, name) in rows}},
    )
