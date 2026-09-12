"""
Cliente HTTP + camada de cache do Sofascore (API pública, sem chave).

A API não é documentada nem oficial — protegida por Cloudflare, bloqueia
qualquer cliente HTTP "normal" (`requests` puro leva 403 mesmo com headers
de navegador). `curl_cffi` contorna isso imitando a impressão digital TLS
de um Chrome de verdade (`impersonate="chrome120"`), sem precisar abrir
navegador nenhum (bem mais leve que o scraper Playwright antigo).

NENHUMA view chama a API direto: tudo passa por `get_cached`, que só gasta
uma chamada quando o dado passou do TTL (ou num refresh manual do admin).
Se a chamada falhar mas houver cópia no cache, devolve a antiga
(`stale=True`) — a fonte pode ficar instável (Cloudflare pode endurecer a
proteção a qualquer momento), então degradar pro último dado bom é melhor
que quebrar a tela.
"""

from datetime import timedelta

from curl_cffi import requests as curl_requests
from django.conf import settings
from django.utils import timezone

from .models import ApiCache

BASE_URL = "https://api.sofascore.com/api/v1"
TIMEOUT = 20
IMPERSONATE = "chrome120"
MAX_ROUNDS = 50  # trava de segurança ao varrer rodadas de uma temporada

TTL = {
    "seasons": timedelta(days=1),
    "standings": timedelta(hours=3),
    "fixtures": timedelta(hours=1),
    "topscorers": timedelta(hours=6),
    "rounds": timedelta(days=1),
    "event": timedelta(minutes=15),
    "live": timedelta(seconds=45),
    "team": timedelta(days=2),
    "player": timedelta(days=2),
    "search": timedelta(hours=6),
}


class SofascoreError(Exception):
    """Erro amigável — as views capturam e devolvem 502 com mensagem clara."""


def _get(path: str, params: dict | None = None) -> dict:
    try:
        res = curl_requests.get(f"{BASE_URL}{path}", params=params or {}, impersonate=IMPERSONATE, timeout=TIMEOUT)
    except Exception as exc:  # curl_cffi levanta seus próprios tipos de erro de rede
        raise SofascoreError(f"Falha de rede ao chamar o Sofascore: {exc}") from exc

    if res.status_code == 404:
        raise SofascoreError("Não encontrado no Sofascore (id errado ou recurso não existe).")
    if res.status_code == 403:
        raise SofascoreError("Sofascore bloqueou a chamada (proteção anti-bot) — tente de novo em instantes.")
    if res.status_code >= 400:
        raise SofascoreError(f"Sofascore respondeu HTTP {res.status_code}.")

    try:
        return res.json()
    except ValueError as exc:
        raise SofascoreError(f"Resposta inesperada do Sofascore: {exc}") from exc


# ── Cache-through ─────────────────────────────────────────────────────────────
def get_cached(cache_key: str, loader, kind: str):
    """Devolve `(payload, fetched_at, stale)`. Serve do cache dentro do TTL de `kind`; passou, recarrega — se falhar e houver cópia antiga, devolve com `stale=True`."""
    row = ApiCache.objects.filter(cache_key=cache_key).first()
    if row and timezone.now() < row.fetched_at + TTL[kind]:
        return row.payload, row.fetched_at, False

    try:
        payload = loader()
        row, _ = ApiCache.objects.update_or_create(
            cache_key=cache_key, defaults={"kind": kind, "payload": payload, "fetched_at": timezone.now()},
        )
        return payload, row.fetched_at, False
    except SofascoreError:
        if row:
            return row.payload, row.fetched_at, True
        raise


def force_refresh(cache_key: str, loader, kind: str):
    payload = loader()
    ApiCache.objects.update_or_create(
        cache_key=cache_key, defaults={"kind": kind, "payload": payload, "fetched_at": timezone.now()},
    )
    return payload


# ── Loaders por recurso (payload cru; a transformação é na leitura) ──────────
def search_tournaments(query: str) -> list:
    """`/search/all?q=` — usado pelo admin pra achar o `tournament_id` certo a partir de um nome."""
    data = _get("/search/all", {"q": query})
    return [r["entity"] for r in (data.get("results") or []) if r.get("type") == "uniqueTournament"]


def tournament_meta(tournament_id: int) -> dict:
    """`{name, country, logo, seasons:[{id,name,year}]}` — pra montar/validar a TrackedLeague."""
    ut = _get(f"/unique-tournament/{tournament_id}").get("uniqueTournament") or {}
    if not ut:
        raise SofascoreError(f"Torneio {tournament_id} não encontrado no Sofascore.")
    seasons = sorted(tournament_seasons(tournament_id), key=lambda s: str(s.get("year") or s.get("name")), reverse=True)
    return {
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
        return {}


def load_rounds_info(tournament_id: int, season_id: int) -> dict:
    """`{rounds:[{round}], currentRound:{round}}` — pra saber até qual rodada varrer/qual mostrar primeiro."""
    try:
        return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/rounds")
    except SofascoreError:
        return {}


def load_round_events(tournament_id: int, season_id: int, round_number: int) -> list:
    return _get(f"/unique-tournament/{tournament_id}/season/{season_id}/events/round/{round_number}").get("events", []) or []


def load_all_fixtures(tournament_id: int, season_id: int) -> list:
    """Varre todas as rodadas da temporada (via `rounds`) e concatena — uma chamada por rodada, cacheadas juntas como um payload só."""
    info = load_rounds_info(tournament_id, season_id)
    rounds = info.get("rounds") or []
    total = max((r.get("round", 0) for r in rounds), default=0) or (info.get("currentRound") or {}).get("round", 0)
    total = min(total or 1, MAX_ROUNDS)

    eventos: list = []
    for numero in range(1, total + 1):
        try:
            eventos.extend(load_round_events(tournament_id, season_id, numero))
        except SofascoreError:
            continue
    return eventos


def load_event(event_id: int) -> dict:
    return _get(f"/event/{event_id}").get("event", {}) or {}


def load_event_statistics(event_id: int) -> list:
    try:
        return _get(f"/event/{event_id}/statistics").get("statistics", []) or []
    except SofascoreError:
        return []


def load_event_lineups(event_id: int) -> dict:
    try:
        return _get(f"/event/{event_id}/lineups")
    except SofascoreError:
        return {}


def load_event_incidents(event_id: int) -> list:
    try:
        return _get(f"/event/{event_id}/incidents").get("incidents", []) or []
    except SofascoreError:
        return []


def load_h2h(event_id: int) -> list:
    try:
        return _get(f"/event/{event_id}/h2h/events").get("events", []) or []
    except SofascoreError:
        return []


def load_live_events() -> list:
    return _get("/sport/football/events/live").get("events", []) or []


def load_team(team_id: int) -> dict:
    return _get(f"/team/{team_id}").get("team", {}) or {}


def load_team_players(team_id: int) -> list:
    return _get(f"/team/{team_id}/players").get("players", []) or []


def load_team_events(team_id: int, upcoming: bool) -> list:
    path = f"/team/{team_id}/events/{'next' if upcoming else 'last'}/0"
    try:
        return _get(path).get("events", []) or []
    except SofascoreError:
        return []


def load_player(player_id: int) -> dict:
    return _get(f"/player/{player_id}").get("player", {}) or {}


def load_player_events(player_id: int) -> list:
    """Últimas partidas do jogador (id do time é resolvido via `player.team`, ver transform)."""
    try:
        return _get(f"/player/{player_id}/events/last/0").get("events", []) or []
    except SofascoreError:
        return []


def fetch_image(path: str) -> tuple[bytes, str]:
    """Busca uma imagem crua do Sofascore (`path` relativo, ex.: '/team/5981/image') — devolve `(bytes, content_type)`. Usado pelo proxy de imagens (ver `views.ImageProxyView`): o navegador do visitante NÃO consegue baixar direto do Sofascore (mesmo bloqueio anti-bot dos endpoints JSON), então o backend busca com `curl_cffi` e repassa."""
    try:
        res = curl_requests.get(f"{BASE_URL}{path}", impersonate=IMPERSONATE, timeout=TIMEOUT)
    except Exception as exc:
        raise SofascoreError(f"Falha de rede ao buscar imagem do Sofascore: {exc}") from exc
    if res.status_code != 200:
        raise SofascoreError(f"Sofascore respondeu HTTP {res.status_code} pra imagem.")
    return res.content, res.headers.get("content-type", "image/png")


#: URL pública do NOSSO backend (não do Sofascore) — usada só pra montar as
#: URLs de imagem que o navegador do visitante vai carregar via
#: `ImageProxyView` (ver `fetch_image` acima). Precisa ser a URL real de
#: produção pra imagem aparecer fora do localhost — configurável via env
#: porque muda por ambiente (igual o `VITE_API_BASE_URL` do frontend, que
#: aponta pro mesmo backend).
def _public_base_url() -> str:
    return getattr(settings, "PUBLIC_BASE_URL", "") or "http://127.0.0.1:8000"


def team_logo_url(team_id: int) -> str:
    return f"{_public_base_url()}/api/sofascore/image/team/{team_id}/"


def player_photo_url(player_id: int) -> str:
    return f"{_public_base_url()}/api/sofascore/image/player/{player_id}/"


def tournament_logo_url(tournament_id: int) -> str:
    return f"{_public_base_url()}/api/sofascore/image/tournament/{tournament_id}/"
