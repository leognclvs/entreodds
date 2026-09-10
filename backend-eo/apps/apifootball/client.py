"""
Cliente HTTP + camada de cache da api-football.

Regra de ouro: o plano free só dá 100 requisições/dia. Nenhuma view chama a
API diretamente — todas passam por `get_cached`, que só gasta uma requisição
quando o dado passou do TTL (ou quando `refresh_league` é chamado de
propósito pelo admin). Se a API falhar mas houver uma cópia antiga no cache,
devolve a antiga (`stale=True`) em vez de estourar — melhor um dado velho que
uma tela quebrada.
"""

from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

from .models import ApiCache

BASE_URL = "https://v3.football.api-sports.io"
TIMEOUT = 20

TTL = {
    "standings": timedelta(hours=12),
    "fixtures": timedelta(hours=6),
    "topscorers": timedelta(hours=12),
    "status": timedelta(minutes=10),
}


class ApiFootballError(Exception):
    """Erro amigável — as views capturam e devolvem 400/502 com mensagem clara."""


def _require_key() -> str:
    key = getattr(settings, "APIFOOTBALL_KEY", "") or ""
    if not key:
        raise ApiFootballError(
            "APIFOOTBALL_KEY não configurada — defina no .env do backend "
            "(chave da api-football, https://dashboard.api-football.com)."
        )
    return key


def _request(path: str, params: dict) -> dict:
    try:
        res = requests.get(
            f"{BASE_URL}{path}",
            params=params,
            headers={"x-apisports-key": _require_key()},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise ApiFootballError(f"Falha de rede ao chamar a api-football: {exc}") from exc

    if res.status_code != 200:
        raise ApiFootballError(f"api-football respondeu HTTP {res.status_code}: {res.text[:300]}")

    data = res.json()
    # A api-football devolve 200 mesmo em erro de plano/limite/parâmetro — o
    # campo `errors` vem `[]` quando ok, ou dict/lista com a mensagem.
    errors = data.get("errors")
    if errors and not (isinstance(errors, list) and len(errors) == 0):
        raise ApiFootballError(f"api-football recusou a requisição ({path}): {errors}")
    return data


def status_snapshot() -> dict:
    """`{plan, active, requests_today, requests_limit}` — cache curto (10min), pra não gastar requisição só pra mostrar o contador no admin."""
    row = ApiCache.objects.filter(cache_key="status").first()
    if row and timezone.now() - row.fetched_at < TTL["status"]:
        return row.payload

    resp = _request("/status", {}).get("response", {})
    snapshot = {
        "plan": resp.get("subscription", {}).get("plan"),
        "active": resp.get("subscription", {}).get("active"),
        "requests_today": resp.get("requests", {}).get("current"),
        "requests_limit": resp.get("requests", {}).get("limit_day"),
    }
    ApiCache.objects.update_or_create(
        cache_key="status",
        defaults={"endpoint": "/status", "payload": snapshot, "fetched_at": timezone.now()},
    )
    return snapshot


def get_cached(cache_key: str, path: str, params: dict, kind: str):
    """
    Devolve `(payload, fetched_at, stale)`. Serve do cache enquanto dentro do
    TTL de `kind`; passou do prazo, tenta atualizar — se a API falhar mas
    houver cópia antiga, devolve a antiga com `stale=True`.
    """
    row = ApiCache.objects.filter(cache_key=cache_key).first()
    if row and timezone.now() < row.fetched_at + TTL[kind]:
        return row.payload, row.fetched_at, False

    try:
        payload = _request(path, params).get("response", [])
        row, _ = ApiCache.objects.update_or_create(
            cache_key=cache_key,
            defaults={"endpoint": path, "payload": payload, "fetched_at": timezone.now()},
        )
        return payload, row.fetched_at, False
    except ApiFootballError:
        if row:
            return row.payload, row.fetched_at, True
        raise


def fetch_league_meta(api_league_id: int, season: int) -> dict:
    """`/leagues?id=&season=` → `{name, country, logo}` pra preencher a `TrackedLeague` ao cadastrar."""
    resp = _request("/leagues", {"id": api_league_id, "season": season}).get("response", [])
    if not resp:
        raise ApiFootballError(
            f"Liga {api_league_id} / temporada {season} não encontrada na api-football "
            "(id errado, ou temporada fora do plano free — o free só serve 2022–2024)."
        )
    league = resp[0].get("league", {}) or {}
    country = resp[0].get("country", {}) or {}
    return {"name": league.get("name") or "", "country": country.get("name") or "", "logo": league.get("logo") or ""}


#: `kind` → (sufixo do cache_key, caminho na API). O `cache_key` completo é
#: `f"{sufixo}:{league_id}:{season}"`.
LEAGUE_ENDPOINTS = {
    "standings": ("standings", "/standings"),
    "fixtures": ("fixtures", "/fixtures"),
    "topscorers": ("topscorers", "/players/topscorers"),
}


def cache_key_for(kind: str, api_league_id: int, season: int) -> str:
    prefix, _ = LEAGUE_ENDPOINTS[kind]
    return f"{prefix}:{api_league_id}:{season}"


def get_league_data(tracked, kind: str):
    """Wrapper de `get_cached` pros 3 endpoints por liga."""
    prefix, path = LEAGUE_ENDPOINTS[kind]
    return get_cached(
        cache_key_for(kind, tracked.api_league_id, tracked.season),
        path,
        {"league": tracked.api_league_id, "season": tracked.season},
        kind,
    )


def refresh_league(tracked, kinds=("standings", "fixtures", "topscorers")) -> dict:
    """Força a atualização (ignora o TTL) dos endpoints da liga. Devolve `{kind: 'ok' | mensagem de erro}`."""
    out = {}
    for kind in kinds:
        _, path = LEAGUE_ENDPOINTS[kind]
        try:
            payload = _request(path, {"league": tracked.api_league_id, "season": tracked.season}).get("response", [])
            ApiCache.objects.update_or_create(
                cache_key=cache_key_for(kind, tracked.api_league_id, tracked.season),
                defaults={"endpoint": path, "payload": payload, "fetched_at": timezone.now()},
            )
            out[kind] = "ok"
        except ApiFootballError as exc:
            out[kind] = str(exc)
    return out
