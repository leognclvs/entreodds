"""Direct JSON transport authorized by the user, restricted to the chosen season."""
import re
import time
from threading import Lock, local
from curl_cffi import requests
from . import ratelimit, scope
from .public_pages import NotProvided, Unavailable, PageBlocked

_last_request = 0.0
_request_slot = Lock()
_transport = local()
BASE = "https://www.sofascore.com/api/v1"


def _request(url, **kwargs):
    # Uma sessão por thread: reaproveita conexão/cookies sem compartilhá-los
    # entre threads e sem trocar a identidade do cliente a cada pedido.
    if not getattr(_transport, "session", None):
        _transport.session = requests.Session(impersonate="chrome")
    return _transport.session.get(url, **kwargs)


def block_diagnostics(response):
    """Metadados limitados; nunca grava cookies, tokens ou o corpo da resposta."""
    headers = {k.lower(): v for k, v in getattr(response, "headers", {}).items()}
    allowed = ("server", "content-type", "retry-after", "cf-mitigated", "cf-ray", "x-request-id")
    return "; ".join(f"{k}={str(headers[k])[:160].replace(chr(10), ' ').replace(chr(13), ' ')}"
                     for k in allowed if k in headers) or "sem cabeçalhos de diagnóstico"


def read(path, params=None):
    global _last_request
    permitted = False
    live_request = path == "/sport/football/events/live"
    if live_request:
        from .models import TrackedLeague
        permitted = TrackedLeague.objects.filter(is_active=True).exists()
    elif match := re.fullmatch(r"/unique-tournament/(\d+)/season/(\d+)/(?:standings/total|top-players/overall|rounds|cuptrees|events/round/\d{1,3}(?:/slug/[a-z0-9-]+)?(?:/prefix/[A-Za-z0-9._-]+)?)", path):
        permitted = scope.allows(int(match[1]), int(match[2]))
    elif match := re.fullmatch(r"/event/(\d+)(?:/(?:statistics|lineups|incidents|shotmap|average-positions|graph/momentum|player/\d+/heatmap))?", path):
        from apps.catalog.models import Match
        game = Match.objects.filter(sofascore_id=int(match[1])).values_list("competition__sofascore_id", "season__sofascore_id").first()
        permitted = bool(game and scope.allows(*game))
    elif match := re.fullmatch(r"/team/(\d+)(?:/players)?", path):
        permitted = int(match[1]) in (scope.team_ids() or set())
    elif match := re.fullmatch(r"/player/(\d+)(?:/unique-tournament/(\d+)/season/(\d+)/statistics/overall)?", path):
        from apps.catalog.models import Player
        permitted = Player.objects.filter(sofascore_id=int(match[1]), team__sofascore_id__in=scope.team_ids() or []).exists()
        if match[2]:
            permitted = permitted and scope.allows(int(match[2]), int(match[3]))
    if not permitted:
        raise Unavailable("Recurso JSON fora das ligas selecionadas no admin ou identificador ainda não verificado.")
    blocked_until = ratelimit.shared_block_until()
    if blocked_until:
        raise PageBlocked(f"Suspensão LOCAL até {blocked_until.isoformat()}: nenhum pedido HTTP enviado. Trocar o IP não encerra esta suspensão.")
    # Reserve request starts across score/detail threads; never hold this lock
    # during network I/O, so a slow resource cannot block the live feed.
    with _request_slot:
        time.sleep(max(0, ratelimit.interval() - (time.monotonic() - _last_request)))
        # Um outro pedido pode ter recebido 403 enquanto esta thread esperava.
        if ratelimit.shared_block_until():
            raise PageBlocked("Suspensão LOCAL detectada após a espera: nenhum pedido HTTP enviado.")
        _last_request = time.monotonic()
    try:
        response = _request(BASE + path, params=params, timeout=30, allow_redirects=False,
                                headers={"Accept": "application/json", "Referer": "https://www.sofascore.com/football/tournament/england/premier-league/17"})
    except requests.RequestsError as exc:
        raise Unavailable(f"Falha ao buscar JSON do Sofascore: {exc}") from exc
    if response.status_code in (403, 429):
        ratelimit.register_block(getattr(response, "headers", {}).get("Retry-After"))
        raise PageBlocked(f"JSON do Sofascore: HTTP {response.status_code}. A fonte bloqueou a coleta direta; os últimos dados válidos foram preservados. Diagnóstico: {block_diagnostics(response)}")
    if response.status_code == 404 and re.fullmatch(r"/event/\d+/[a-z-]+(?:/[a-z]+)?|/team/\d+/players", path):
        raise NotProvided("A fonte não tem este recurso para a partida (HTTP 404).")
    # Copas de mata-mata puro não têm tabela nem artilharia: 404 aqui é "não existe", não falha.
    if response.status_code == 404 and re.fullmatch(r"/unique-tournament/\d+/season/\d+/(?:standings/total|top-players/overall)", path):
        raise NotProvided("A competição não tem este recurso (HTTP 404).")
    if response.status_code != 200:
        raise Unavailable(f"JSON do Sofascore: HTTP {response.status_code}.")
    try:
        data = response.json()
    except ValueError as exc:
        raise Unavailable("A fonte não devolveu um JSON válido.") from exc
    if not isinstance(data, dict):
        raise Unavailable("Formato JSON inesperado.")
    if live_request and not isinstance(data.get("events"), list):
        raise Unavailable("O JSON ao vivo não trouxe uma lista válida de partidas.")
    if data.get("event") and not scope.event_allowed(data["event"]):
        raise Unavailable("O JSON da partida pertence a outra competição/temporada.")
    if isinstance(data.get("events"), list):
        if live_request:
            pairs = set(TrackedLeague.objects.filter(is_active=True).values_list("tournament_id", "season_id"))
            data["events"] = [e for e in data["events"] if (e.get("tournament", {}).get("uniqueTournament", {}).get("id"), e.get("season", {}).get("id")) in pairs]
        elif any(not scope.event_allowed(e) for e in data["events"]):
            raise Unavailable("O JSON contém partidas de outra competição/temporada.")
    return data
