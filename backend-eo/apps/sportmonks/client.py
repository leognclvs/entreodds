"""
Cliente HTTP + camada de cache da SportMonks (API v3 Football).

O plano é pago, mas tem teto de chamadas e includes grandes são lentos, então
NENHUMA view chama a API direto: tudo passa por `get_cached`, que só gasta
uma chamada quando o dado passou do TTL (ou num refresh manual do admin). Se
a API falhar mas houver cópia no cache, devolve a antiga (`stale=True`).

Auth: `?api_token=` na query. Toda resposta traz `rate_limit`
(`remaining`, `resets_in_seconds`) — guardamos o último visto pra mostrar no
admin sem gastar chamada.
"""

from datetime import timedelta

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .models import ApiCache

BASE_URL = "https://api.sportmonks.com/v3"
TIMEOUT = 30
PER_PAGE = 50
MAX_PAGES = 20  # trava de segurança pra paginação (50*20 = 1000 itens)

TTL = {
    "seasons": timedelta(days=1),
    "standings": timedelta(hours=6),
    "fixtures": timedelta(hours=3),
    "topscorers": timedelta(hours=12),
    "odds": timedelta(hours=2),
    "predictions": timedelta(hours=6),
    "livescores": timedelta(seconds=45),
    "fixture": timedelta(minutes=30),
    "team": timedelta(days=3),
    "player": timedelta(days=3),
}

#: ids de métrica dos topscorers da SportMonks. O endpoint sem filtro devolve
#: só o ranking de cartões vermelhos — é preciso filtrar por tipo.
TOPSCORER_GOALS_TYPE = 208   # code "goal-topscorer"
TOPSCORER_ASSISTS_TYPE = 209  # code "assist-topscorer"

_RATE_CACHE_KEY = "sportmonks:rate_limit"


class SportmonksError(Exception):
    """Erro amigável — as views capturam e devolvem 400/502 com mensagem clara."""


def _require_key() -> str:
    key = getattr(settings, "SPORTMONKS_KEY", "") or ""
    if not key:
        raise SportmonksError(
            "SPORTMONKS_KEY não configurada — defina no .env do backend "
            "(chave em https://my.sportmonks.com)."
        )
    return key


def selected_bookmakers() -> list[int]:
    raw = getattr(settings, "SPORTMONKS_BOOKMAKERS", "") or ""
    return [int(x) for x in str(raw).replace(" ", "").split(",") if x]


def _request(path: str, params: dict | None = None) -> dict:
    params = dict(params or {})
    params["api_token"] = _require_key()
    try:
        res = requests.get(f"{BASE_URL}{path}", params=params, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise SportmonksError(f"Falha de rede ao chamar a SportMonks: {exc}") from exc

    try:
        data = res.json()
    except ValueError:
        data = {}

    if res.status_code == 429:
        raise SportmonksError("SportMonks: limite de requisições atingido — tente de novo mais tarde.")
    if res.status_code >= 400:
        msg = data.get("message") or res.text[:300]
        raise SportmonksError(f"SportMonks respondeu HTTP {res.status_code}: {msg}")

    if isinstance(data.get("rate_limit"), dict):
        cache.set(_RATE_CACHE_KEY, {**data["rate_limit"], "seen_at": timezone.now().isoformat()}, 3600)
    return data


def _request_paginated(path: str, params: dict | None = None) -> list:
    """Segue `pagination.next_page` (a SportMonks devolve a URL completa) até esgotar ou bater em `MAX_PAGES`."""
    params = dict(params or {})
    params.setdefault("per_page", PER_PAGE)
    out: list = []
    data = _request(path, params)
    out.extend(data.get("data", []) or [])
    pages = 1
    nxt = (data.get("pagination") or {}).get("next_page")
    while nxt and pages < MAX_PAGES:
        try:
            res = requests.get(nxt, params={"api_token": _require_key()}, timeout=TIMEOUT)
            page = res.json()
        except (requests.RequestException, ValueError) as exc:
            raise SportmonksError(f"Falha ao paginar a SportMonks: {exc}") from exc
        out.extend(page.get("data", []) or [])
        nxt = (page.get("pagination") or {}).get("next_page")
        pages += 1
    return out


# ── Cache-through ─────────────────────────────────────────────────────────────
def get_cached(cache_key: str, loader, kind: str):
    """
    `loader()` faz a(s) chamada(s) à API e devolve o payload cru.
    Devolve `(payload, fetched_at, stale)`. Serve do cache enquanto dentro do
    TTL de `kind`; passou, tenta recarregar — se a API falhar mas houver cópia
    antiga, devolve a antiga com `stale=True`.
    """
    row = ApiCache.objects.filter(cache_key=cache_key).first()
    if row and timezone.now() < row.fetched_at + TTL[kind]:
        return row.payload, row.fetched_at, False

    try:
        payload = loader()
        row, _ = ApiCache.objects.update_or_create(
            cache_key=cache_key,
            defaults={"endpoint": kind, "payload": payload, "fetched_at": timezone.now()},
        )
        return payload, row.fetched_at, False
    except SportmonksError:
        if row:
            return row.payload, row.fetched_at, True
        raise


def force_refresh(cache_key: str, loader, kind: str):
    payload = loader()
    ApiCache.objects.update_or_create(
        cache_key=cache_key,
        defaults={"endpoint": kind, "payload": payload, "fetched_at": timezone.now()},
    )
    return payload


def rate_snapshot() -> dict:
    """Último `rate_limit` visto numa resposta (não gasta chamada). Vazio se nada foi chamado ainda."""
    return cache.get(_RATE_CACHE_KEY) or {}


# ── Loaders por recurso (payload cru; a transformação é na leitura) ──────────
def league_meta(league_id: int) -> dict:
    """`{name, country, logo, seasons:[{id,name,finished,is_current}]}` — pra montar/validar a TrackedLeague."""
    data = _request(f"/football/leagues/{league_id}", {"include": "country;seasons"})
    lg = data.get("data") or {}
    if not lg:
        raise SportmonksError(f"Liga {league_id} não encontrada na SportMonks (id errado ou fora do plano).")
    seasons = sorted(
        ({"id": s["id"], "name": s.get("name"), "finished": s.get("finished"), "is_current": s.get("is_current")}
         for s in (lg.get("seasons") or [])),
        key=lambda s: str(s["name"]),
        reverse=True,
    )
    return {
        "name": lg.get("name") or "",
        "country": (lg.get("country") or {}).get("name") or "",
        "logo": lg.get("image_path") or "",
        "seasons": seasons,
    }


def load_standings(season_id: int) -> list:
    return _request(
        f"/football/standings/seasons/{season_id}",
        {"include": "participant;details.type;rule.type;group;form"},
    ).get("data", []) or []


def load_fixtures(season_id: int) -> list:
    return _request_paginated(
        "/football/fixtures",
        {"filters": f"fixtureSeasons:{season_id}", "include": "participants;scores;state;round;stage.type;group"},
    )


def load_topscorers(season_id: int) -> list:
    """Ranking de gols + assistências (tipos 208/209) — o endpoint sem filtro só traz cartões."""
    return _request_paginated(
        f"/football/topscorers/seasons/{season_id}",
        {
            "include": "player;participant;type",
            "filters": f"seasonTopscorerTypes:{TOPSCORER_GOALS_TYPE},{TOPSCORER_ASSISTS_TYPE}",
        },
    )


def load_livescores_inplay() -> list:
    """`/livescores/inplay` — TODAS as partidas em andamento agora (uma chamada). Filtrar por liga rastreada é responsabilidade do transform."""
    return _request(
        "/football/livescores/inplay",
        {"include": "participants;scores;state;league;round"},
    ).get("data", []) or []


def load_fixture_predictions(fixture_id: int) -> list:
    """`/predictions/probabilities/fixtures/{id}` — probabilidades por mercado (add-on Odds & Predictions)."""
    return _request(
        f"/football/predictions/probabilities/fixtures/{fixture_id}",
        {"include": "type"},
    ).get("data", []) or []


def load_prematch_odds(fixture_id: int) -> list:
    params = {"include": "bookmaker;market"}
    books = selected_bookmakers()
    if books:
        params["filters"] = f"bookmakers:{','.join(str(b) for b in books)}"
    return _request_paginated(f"/football/odds/pre-match/fixtures/{fixture_id}", params)


def load_fixture_detail(fixture_id: int) -> dict:
    return _request(
        f"/football/fixtures/{fixture_id}",
        {"include": "participants;scores;state;round;stage;group;league;venue;"
                    "referees.referee;coaches;formations;periods;"
                    "events.type;lineups.player.position;lineups.details.type;statistics.type"},
    ).get("data", {}) or {}


def load_head_to_head(team_a: int, team_b: int) -> list:
    return _request(
        f"/football/fixtures/head-to-head/{team_a}/{team_b}",
        {"include": "participants;scores;state;league"},
    ).get("data", []) or []


def load_fixtures_multi(fixture_ids: list[int]) -> list:
    """Várias fixtures numa chamada só — `/fixtures/multi/{id,id,...}`. Usado pra resolver os jogos das últimas partidas de um jogador."""
    if not fixture_ids:
        return []
    csv = ",".join(str(i) for i in fixture_ids[:50])
    return _request(
        f"/football/fixtures/multi/{csv}",
        {"include": "participants;scores;state;league"},
    ).get("data", []) or []


def load_team(team_id: int) -> dict:
    return _request(
        f"/football/teams/{team_id}",
        {"include": "country;venue;players.player.position;"
                    "latest.participants;latest.scores;latest.state;latest.league;latest.round;"
                    "upcoming.participants;upcoming.scores;upcoming.state;upcoming.league;upcoming.round"},
    ).get("data", {}) or {}


def load_team_season_stats(team_id: int) -> list:
    """
    Chamada enxuta (só estes 2 includes → `season.league` hidrata; com mais
    includes a SportMonks descarta o aninhado) pras estatísticas por
    temporada do time.
    """
    return (
        _request(f"/football/teams/{team_id}", {"include": "statistics.details.type;statistics.season.league"})
        .get("data", {}) or {}
    ).get("statistics", []) or []


def load_player(player_id: int) -> dict:
    return _request(
        f"/football/players/{player_id}",
        {"include": "country;nationality;position;detailedPosition;"
                    "statistics.details.type;statistics.season.league;"
                    "latest.details.type"},
    ).get("data", {}) or {}
