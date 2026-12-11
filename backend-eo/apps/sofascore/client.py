"""Loaders backed exclusively by public HTML and the local database cache.

Legacy resource paths are internal labels; they are never requested as URLs.
All network traffic lives in public_pages.py, which rejects API addresses.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import ApiCache, TrackedLeague
from . import public_pages

MAX_ROUNDS = 50  # trava de segurança ao varrer rodadas de uma temporada

TTL = {
    "seasons": timedelta(days=1),
    "standings": timedelta(hours=3),
    "fixtures": timedelta(hours=1),
    "topscorers": timedelta(hours=6),
    "rounds": timedelta(days=1),
    "cuptrees": timedelta(hours=1),
    "event": timedelta(minutes=15),
    "live": timedelta(seconds=45),
    "team": timedelta(days=2),
    "player": timedelta(days=2),
    "search": timedelta(hours=6),
}


SofascoreError = public_pages.Unavailable


def _get(path: str, params: dict | None = None) -> dict:
    if getattr(settings, "SOFASCORE_JSON_ENABLED", False):
        from .json_client import read
        return read(path, params)
    return public_pages.read_resource(path, params)


# ── Cache-through ─────────────────────────────────────────────────────────────
def get_cached(cache_key: str, loader, kind: str):
    """Devolve `(payload, fetched_at, stale)`. Serve do cache dentro do TTL de `kind`; passou, recarrega — se falhar e houver cópia antiga, devolve com `stale=True`."""
    row = ApiCache.objects.filter(cache_key=cache_key).first()
    # Modo "só do banco" (SOFASCORE_OFFLINE=True): o site nunca chama o
    # Sofascore — serve o que o `sync_sofascore` gravou, sem olhar o TTL.
    if getattr(settings, "SOFASCORE_OFFLINE", False):
        if row:
            return row.payload, row.fetched_at, timezone.now() >= row.fetched_at + TTL[kind]
        raise SofascoreError("Dado ainda não sincronizado — rode `python manage.py sync_sofascore`.")
    if row and timezone.now() < row.fetched_at + TTL[kind]:
        return row.payload, row.fetched_at, False

    try:
        payload = loader()
        row, _ = ApiCache.objects.update_or_create(
            cache_key=cache_key, defaults={"kind": kind, "payload": payload, "fetched_at": timezone.now()},
        )
        from .catalog_sync import project_saved_cache
        project_saved_cache(row)
        return payload, row.fetched_at, False
    except SofascoreError:
        if row:
            return row.payload, row.fetched_at, True
        raise


def force_refresh(cache_key: str, loader, kind: str):
    payload = loader()
    row, _ = ApiCache.objects.update_or_create(
        cache_key=cache_key, defaults={"kind": kind, "payload": payload, "fetched_at": timezone.now()},
    )
    from .catalog_sync import project_saved_cache
    project_saved_cache(row)
    return payload


# ── Loaders por recurso (payload cru; a transformação é na leitura) ──────────
def search_tournaments(query: str) -> list:
    """`/search/all?q=` — usado pelo admin pra achar o `tournament_id` certo a partir de um nome."""
    if query.strip().startswith("https://"):
        p = public_pages.read_page(query)["props"]
        return [p["uniqueTournament"]] if p.get("uniqueTournament") else []
    rows = TrackedLeague.objects.filter(name__icontains=query).order_by("tournament_id").values("tournament_id", "name", "country").distinct()
    return [{"id": row["tournament_id"], "name": row["name"], "category": {"name": row["country"]}} for row in rows]


def tournament_meta(tournament_id: int, source_url: str = "") -> dict:
    """`{name, country, logo, seasons:[{id,name,year}]}` — pra montar/validar a TrackedLeague."""
    if not source_url:
        source_url = TrackedLeague.objects.filter(tournament_id=tournament_id).exclude(source_url="").values_list("source_url", flat=True).first() or ""
    if source_url:
        p = public_pages.read_page(source_url, metadata_only=True)["props"]
        ut = p.get("uniqueTournament") or {}
        if tournament_id and ut.get("id") != tournament_id:
            raise SofascoreError("O link não corresponde ao campeonato informado.")
        tournament_id = ut.get("id")
    else:
        ut = _get(f"/unique-tournament/{tournament_id}").get("uniqueTournament") or {}
    if not ut:
        raise SofascoreError(f"Torneio {tournament_id} não encontrado no Sofascore.")
    seasons = sorted(p.get("seasons", []) if source_url else tournament_seasons(tournament_id), key=lambda s: str(s.get("year") or s.get("name")), reverse=True)
    return {
        "tournament_id": tournament_id,
        "name": ut.get("name") or "",
        "country": (ut.get("category") or {}).get("name") or "",
        "logo": tournament_logo_url(tournament_id),
        "seasons": seasons,
    }


def tournament_seasons(tournament_id: int) -> list:
    """`{seasons:[{id,name,year}]}` — todas as temporadas que o Sofascore ainda expõe pra esse torneio."""
    return _get(f"/unique-tournament/{tournament_id}/seasons").get("seasons", []) or []


def load_standings(tournament_id: int, season_id: int) -> list:
    return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/standings/total").get("standings", []) or []


def load_top_scorers(tournament_id: int, season_id: int) -> dict:
    try:
        return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/top-players/overall").get("topPlayers", {}) or {}
    except SofascoreError:
        raise


def load_rounds_info(tournament_id: int, season_id: int) -> dict:
    """`{rounds:[{round}], currentRound:{round}}` — pra saber até qual rodada varrer/qual mostrar primeiro."""
    try:
        return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/rounds")
    except SofascoreError:
        raise


def load_round_events(tournament_id: int, season_id: int, round_number: int, slug: str = "", prefix: str = "") -> list:
    """Jogos de uma rodada. Fases de copa têm nome (`slug`) e, nas eliminatórias, um `prefix` (ex.: 'Qualification')."""
    path = f"/unique-tournament/{tournament_id}/season/{season_id}/events/round/{round_number}"
    if slug:
        path += f"/slug/{slug}"
        if prefix:
            path += f"/prefix/{prefix}"
    return _get(path).get("events", []) or []


def load_cuptrees(tournament_id: int, season_id: int) -> list:
    """Chaves de mata-mata da temporada (`cupTrees`): fases, confrontos, agregado e quem avançou."""
    return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/cuptrees").get("cupTrees", []) or []


def load_all_fixtures(tournament_id: int, season_id: int) -> list:
    """Discover the subset of fixtures linked in public HTML; never an API crawl."""
    return public_pages.discover_events(tournament_id, season_id)


def load_event(event_id: int) -> dict:
    return _get(f"/event/{event_id}").get("event", {}) or {}


def load_event_statistics(event_id: int) -> list:
    try:
        return _get(f"/event/{event_id}/statistics").get("statistics", []) or []
    except SofascoreError:
        raise


def load_event_lineups(event_id: int) -> dict:
    try:
        return _get(f"/event/{event_id}/lineups")
    except SofascoreError:
        raise


def load_event_incidents(event_id: int) -> list:
    try:
        return _get(f"/event/{event_id}/incidents").get("incidents", []) or []
    except SofascoreError:
        raise


def load_event_extra(event_id: int, suffix: str) -> dict:
    """Finalizações, posições médias e momentum: mesmo payload bruto que a coleta pós-jogo grava em `event-extra`."""
    return _get(f"/event/{event_id}/{suffix}")


def load_h2h(event_id: int) -> list:
    row = ApiCache.objects.filter(cache_key=f"event:{event_id}").first()
    if not row:
        raise SofascoreError("Partida ainda não coletada.")
    team_ids = {(row.payload.get(side) or {}).get("id") for side in ("homeTeam", "awayTeam")}
    return [ev for ev in _known_events(team_ids) if {ev.get("homeTeam", {}).get("id"), ev.get("awayTeam", {}).get("id")} == team_ids]


def load_live_events() -> list:
    if getattr(settings, "SOFASCORE_JSON_ENABLED", False):
        return _get("/sport/football/events/live").get("events", [])
    return [ev for ev in _known_events() if ev.get("status", {}).get("type") == "inprogress"]


def _known_events(team_ids=None, both=False):
    """Eventos conhecidos. `team_ids` restringe no banco às partidas desses times (`both`: o confronto entre eles)."""
    from .scope import allowed_pairs
    pairs = allowed_pairs()
    if pairs is not None:
        from apps.catalog.models import Match
        from django.db.models import Q
        from apps.catalog.premier_league import match_event
        query = Q(pk__in=[])
        for t, s in pairs:
            query |= Q(competition__sofascore_id=t, season__sofascore_id=s)
        from apps.catalog.visibility import hide_superseded
        games = Match.objects.filter(query)
        if team_ids:
            ids = list(team_ids)
            if both:
                games = games.filter(home_team__sofascore_id__in=ids, away_team__sofascore_id__in=ids)
            else:
                games = games.filter(Q(home_team__sofascore_id__in=ids) | Q(away_team__sofascore_id__in=ids))
        # As colunas de estatísticas completas (JSON grande) não entram no formato de evento: não precisam trafegar.
        games = hide_superseded(games).select_related("home_team", "away_team", "competition", "season").defer("stats_total", "stats_first_half", "stats_second_half")
        return [match_event(m) for m in games]
    events = {}
    for payload in ApiCache.objects.filter(cache_key__startswith="fixtures:").values_list("payload", flat=True).iterator():
        for event in payload if isinstance(payload, list) else []:
            if event.get("id"):
                events[event["id"]] = event
    return list(events.values())


def load_team(team_id: int) -> dict:
    return _get(f"/team/{team_id}").get("team", {}) or {}


def load_team_players(team_id: int) -> list:
    return _get(f"/team/{team_id}/players").get("players", []) or []


def load_team_events(team_id: int, upcoming: bool) -> list:
    events = [ev for ev in _known_events([team_id]) if team_id in ((ev.get("homeTeam") or {}).get("id"), (ev.get("awayTeam") or {}).get("id"))
              and ((ev.get("status") or {}).get("type") == "notstarted") == upcoming]
    return sorted(events, key=lambda ev: ev.get("startTimestamp", 0), reverse=not upcoming)


def load_player(player_id: int) -> dict:
    return _get(f"/player/{player_id}").get("player", {}) or {}


def load_player_events(player_id: int) -> list:
    """Últimas partidas do jogador (id do time é resolvido via `player.team`, ver transform)."""
    try:
        return _get(f"/player/{player_id}/events/last/0").get("events", []) or []
    except SofascoreError:
        raise


def fetch_image(path: str) -> tuple[bytes, str]:
    """Disabled: Sofascore image URLs are API endpoints as well."""
    raise SofascoreError("Imagens do Sofascore usam endpoints de API e estão desabilitadas nesta integração.")


#: URL pública do NOSSO backend (não do Sofascore) — usada só pra montar as
#: URLs de imagem que o navegador do visitante vai carregar via
#: `ImageProxyView` (ver `fetch_image` acima). Precisa ser a URL real de
#: produção pra imagem aparecer fora do localhost — configurável via env
#: porque muda por ambiente (igual o `VITE_API_BASE_URL` do frontend, que
#: aponta pro mesmo backend).
def _public_base_url() -> str:
    return getattr(settings, "PUBLIC_BASE_URL", "") or "http://127.0.0.1:8000"


def team_logo_url(team_id: int) -> str:
    return _catalog_image("team", team_id, "logo")


def player_photo_url(player_id: int) -> str:
    return _catalog_image("player", player_id, "photo")


def tournament_logo_url(tournament_id: int) -> str:
    return _catalog_image("competition", tournament_id, "logo")


def image_url(image) -> str:
    """URL pública de um ImageField já carregado (sem consultar o banco)."""
    if not image:
        return ""
    url = image if isinstance(image, str) else image.url
    return url if url.startswith(("https://", "http://")) else f"{_public_base_url().rstrip('/')}/{url.lstrip('/')}"


_IMAGE_MAPS: dict = {}


def _catalog_image(kind, rid, field):
    """Uma consulta por tipo (cache de alguns segundos) em vez de uma por imagem."""
    import time
    from apps.catalog import models as catalog
    model = {"team": catalog.Team, "player": catalog.Player, "competition": catalog.Competition}[kind]
    ttl = getattr(settings, "PUBLIC_CACHE_SECONDS", 0)
    hit = _IMAGE_MAPS.get(kind)
    if not (ttl and hit and time.monotonic() - hit[0] < ttl):
        names = dict(model.objects.exclude(**{field: ""}).exclude(**{field + "__isnull": True})
                     .values_list("sofascore_id", field).order_by("name" if kind != "player" else "pk"))
        hit = _IMAGE_MAPS[kind] = (time.monotonic(), names)
    name = hit[1].get(rid)
    if not name:
        return ""
    return image_url(model._meta.get_field(field).storage.url(name))
