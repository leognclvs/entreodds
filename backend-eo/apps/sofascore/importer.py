"""
Importa para o banco (ApiCache) respostas do Sofascore baixadas FORA do
servidor — por exemplo pelo navegador do admin, quando a API bloqueia as
chamadas do backend (ver `client.py`). Cada item é `{"path": "/event/123/statistics", "data": {...resposta crua...}}`;
o `path` é o caminho da API (com ou sem o prefixo `https://api.sofascore.com/api/v1`).

Grava exatamente o mesmo formato que os loaders de `client.py` gravariam,
então as telas leem como se o backend tivesse baixado.
"""

import re
import json
import base64
from urllib.parse import urlparse

from django.utils import timezone

from .models import ApiCache
from .catalog_sync import backfill
from . import scope

# (regex do caminho, chave do cache, kind, função que extrai o payload da resposta crua)
_ROTAS = [
    (r"^/unique-tournament/(\d+)/season/(\d+)/standings/total$", lambda m: f"standings:{m[0]}:{m[1]}", "standings", lambda d: d.get("standings", []) or []),
    (r"^/unique-tournament/(\d+)/season/(\d+)/top-players/overall$", lambda m: f"topscorers:{m[0]}:{m[1]}", "topscorers", lambda d: d.get("topPlayers", {}) or {}),
    (r"^/event/(\d+)$", lambda m: f"event:{m[0]}", "event", lambda d: d.get("event", {}) or {}),
    (r"^/event/(\d+)/statistics$", lambda m: f"event-stats:{m[0]}", "event", lambda d: d.get("statistics", []) or []),
    (r"^/event/(\d+)/lineups$", lambda m: f"event-lineups:{m[0]}", "event", lambda d: d),
    (r"^/event/(\d+)/incidents$", lambda m: f"event-incidents:{m[0]}", "event", lambda d: d.get("incidents", []) or []),
    (r"^/event/(\d+)/h2h/events$", lambda m: f"h2h:{m[0]}", "fixtures", lambda d: d.get("events", []) or []),
    (r"^/team/(\d+)$", lambda m: f"team:{m[0]}", "team", lambda d: d.get("team", {}) or {}),
    (r"^/team/(\d+)/players$", lambda m: f"team-players:{m[0]}", "team", lambda d: d.get("players", []) or []),
    (r"^/team/(\d+)/events/last/\d+$", lambda m: f"team-last:{m[0]}", "fixtures", lambda d: d.get("events", []) or []),
    (r"^/team/(\d+)/events/next/\d+$", lambda m: f"team-next:{m[0]}", "fixtures", lambda d: d.get("events", []) or []),
    (r"^/player/(\d+)$", lambda m: f"player:{m[0]}", "player", lambda d: d.get("player", {}) or {}),
    (r"^/sport/football/events/live$", lambda m: "live", "live", lambda d: d.get("events", []) or []),
]
_ROTA_RODADA = re.compile(r"^/unique-tournament/(\d+)/season/(\d+)/events/round/(\d+)$")


def normalize_browser_file(document):
    """Accept our JSON package or a browser HAR. Never retain headers/cookies."""
    if isinstance(document, list):
        if not all(isinstance(item, dict) for item in document):
            raise ValueError("Cada item do JSON precisa conter path e data.")
        return document
    if not isinstance(document, dict) or not isinstance(document.get("log"), dict):
        raise ValueError("Envie um pacote JSON com path/data ou um arquivo HAR exportado com conteúdo.")
    entries = document["log"].get("entries")
    if not isinstance(entries, list):
        raise ValueError("O HAR não contém uma lista de requisições.")
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        url = entry.get("request", {}).get("url", "")
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in {"www.sofascore.com", "api.sofascore.com", "sofascore.com"}:
            continue
        response = entry.get("response", {})
        if response.get("status") != 200:
            continue
        content = response.get("content") or {}
        text = content.get("text")
        if not isinstance(text, str) or len(text) > 16 * 1024 * 1024:
            continue
        if content.get("encoding") == "base64":
            try:
                text = base64.b64decode(text, validate=True).decode("utf-8")
            except (ValueError, UnicodeError):
                continue
        if parsed.path.startswith("/api/v1/"):
            try:
                data = json.loads(text)
            except ValueError:
                continue
            if isinstance(data, dict):
                result.append({"path": _caminho(parsed.path), "data": data})
        elif re.search(r"/football/match/", parsed.path):
            # Public HTML contains the identity needed to validate associated JSON.
            from .public_pages import parse_document, Unavailable
            try:
                props = parse_document(text, url)["props"]
            except Unavailable:
                continue
            event = props.get("event")
            if event and scope.event_allowed(event):
                result.append({"path": f"/event/{event['id']}", "data": {"event": event}})
                if isinstance(props.get("incidents"), list):
                    result.append({"path": f"/event/{event['id']}/incidents", "data": {"incidents": props["incidents"]}})
    if not result:
        raise ValueError("Nenhuma resposta do Sofascore com conteúdo foi encontrada. Exporte o HAR com o conteúdo das respostas após carregar as abas do jogo.")
    return result


def _caminho(path: str) -> str:
    """Aceita URL completa ou caminho; remove prefixo `/api/v1` e query string."""
    p = urlparse(path.strip()).path
    return p.split("/api/v1", 1)[-1] if "/api/v1" in p else p


def _gravar(chave: str, kind: str, payload) -> None:
    ApiCache.objects.update_or_create(
        cache_key=chave, defaults={"kind": kind, "payload": payload, "fetched_at": timezone.now()},
    )


def importar_item(path: str, data: dict) -> str | None:
    """Importa UMA resposta. Devolve a chave gravada, ou None se o caminho não é reconhecido."""
    caminho = _caminho(path)
    if scope.allowed_pairs() is not None:
        if match := re.match(r"^/unique-tournament/(\d+)/season/(\d+)/", caminho):
            if not scope.allows(int(match[1]), int(match[2])):
                return None
        elif match := re.match(r"^/event/(\d+)(.*)$", caminho):
            if not match[2]:
                if not scope.event_allowed(data.get("event") or {}) or data.get("event", {}).get("id") != int(match[1]):
                    return None
            else:
                from apps.catalog.models import Match
                header = ApiCache.objects.filter(cache_key=f"event:{match[1]}").first()
                game = Match.objects.filter(sofascore_id=int(match[1])).values_list("competition__sofascore_id", "season__sofascore_id").first()
                if not (header and scope.event_allowed(header.payload)) and not (game and scope.allows(*game)):
                    return None
        elif match := re.match(r"^/team/(\d+)", caminho):
            if int(match[1]) not in scope.team_ids():
                return None
        else:
            return None
        if isinstance(data.get("events"), list):
            data = {**data, "events": [e for e in data["events"] if scope.event_allowed(e)]}

    rodada = _ROTA_RODADA.match(caminho)
    if rodada:
        t, s, _ = rodada.groups()
        chave = f"fixtures:{t}:{s}"
        # As rodadas chegam uma a uma; junta tudo (sem duplicar) no mesmo payload de partidas da temporada.
        existente = ApiCache.objects.filter(cache_key=chave).first()
        eventos = {e["id"]: e for e in (existente.payload if existente else []) if isinstance(e, dict) and "id" in e}
        for e in data.get("events", []) or []:
            eventos[e["id"]] = e
        _gravar(chave, "fixtures", list(eventos.values()))
        return chave

    for padrao, chave_fn, kind, extrair in _ROTAS:
        m = re.match(padrao, caminho)
        if m:
            chave = chave_fn(m.groups())
            _gravar(chave, kind, extrair(data))
            return chave
    extra = re.fullmatch(r"/event/(\d+)/(shotmap|average-positions|graph/momentum|heatmap/\d+|player/\d+/(?:heatmap|statistics))", caminho)
    if extra:
        chave = f"event-extra:{extra[1]}:{extra[2]}"
        _gravar(chave, "event", data)
        return chave
    return None


def importar_pacote(itens: list[dict]) -> dict:
    """Importa uma lista de `{"path", "data"}`. Devolve `{importados, ignorados: [paths]}`."""
    itens = normalize_browser_file(itens)
    importados, ignorados, chaves = 0, [], []
    # Headers establish the authorized competition before any dependent JSON.
    for item in sorted(itens, key=lambda item: not bool(re.fullmatch(r"/event/\d+", _caminho(str(item.get("path", "")))))):
        path, data = item.get("path"), item.get("data")
        if not path or not isinstance(data, dict):
            ignorados.append(str(path))
            continue
        chave = importar_item(path, data)
        if chave:
            importados += 1
            chaves.append(chave)
        else:
            ignorados.append(path)
    # Process dependencies after the entire local package is saved; no HTTP.
    catalog = backfill(cache_keys=chaves)
    return {"importados": importados, "ignorados": ignorados, "catalogo": catalog}
