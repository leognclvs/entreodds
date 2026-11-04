"""Public HTML transport. No API, Next data endpoints, JS or image API calls.

Keep complete structured page props and discover links from those pages. Missing
client-side resources raise Unavailable rather than becoming successful empties.
"""
import hashlib
import json
import re
import time
from contextvars import ContextVar
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

from curl_cffi import requests
from django.utils import timezone

from . import ratelimit
from .models import ApiCache, TrackedLeague


class Unavailable(Exception):
    pass


class NotProvided(Unavailable):
    """A fonte respondeu 404 num recurso opcional da partida (ex.: momentum): o dado não existe, não é falha."""


class PageBlocked(Unavailable):
    """Stop the current job on a challenge or rate limit, without retries."""


_scope = ContextVar("sofascore_pages", default=None)
_last_request = 0.0


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.scripts = []
        self._script = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag == "script" and (attrs.get("id") == "__NEXT_DATA__" or attrs.get("type") == "application/ld+json"):
            self._script = []

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            try:
                self.scripts.append(json.loads("".join(self._script)))
            except ValueError:
                pass
            self._script = None


def validate_url(url, *, canonical_host=True):
    parts = urlsplit(url.strip())
    try:
        port = parts.port
    except ValueError as exc:
        raise Unavailable("Porta inválida na URL.") from exc
    if (parts.scheme != "https" or parts.hostname not in {"www.sofascore.com", "sofascore.com"}
            or port not in (None, 443) or parts.username or parts.password):
        raise Unavailable("Use uma página HTTPS pública de www.sofascore.com.")
    if not re.fullmatch(r"/(?:[a-z]{2}(?:-[a-z]{2})?/)?football/(?:tournament|team|player|match)/[\w/.-]+/?", parts.path):
        raise Unavailable("URL inválida: informe uma página de futebol, campeonato, time, jogador ou partida; APIs são proibidas.")
    return urlunsplit(("https", "www.sofascore.com" if canonical_host else parts.hostname, parts.path, parts.query, ""))


def _page_identity(url):
    path = urlsplit(url).path.rstrip("/")
    return re.search(r"/football/(tournament|team|player|match)/", path)[1], path.rsplit("/", 1)[-1]


def fetch_public_html(url):
    """Follow canonical page redirects, validating each hop before requesting it."""
    global _last_request
    current = validate_url(url)
    if ratelimit.shared_block_until():
        raise PageBlocked("Bloqueio recente do Sofascore neste computador: pedidos suspensos para não agravar o bloqueio.")
    identity = _page_identity(current)
    visited = set()
    deadline = time.monotonic() + 25  # Leave room for the web server's request timeout.
    for hop in range(4):  # Initial request plus at most three redirects.
        if current in visited:
            raise Unavailable("O Sofascore retornou um ciclo de redirecionamentos para esta página.")
        visited.add(current)
        time.sleep(max(0, 1.0 - (time.monotonic() - _last_request)))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise Unavailable("A consulta da página excedeu o tempo limite após os redirecionamentos.")
        try:
            response = requests.get(current, impersonate="chrome", timeout=min(20, remaining), allow_redirects=False,
                                    headers={"Accept": "text/html", "Accept-Language": "en"})
        except requests.RequestsError as exc:
            raise Unavailable(f"Falha ao buscar página pública: {exc}") from exc
        finally:
            _last_request = time.monotonic()
        if response.status_code in (301, 302, 303, 307, 308):
            headers = getattr(response, "headers", {})
            location = headers.get("location") or headers.get("Location")
            if not location:
                raise Unavailable(f"A página respondeu HTTP {response.status_code} sem informar o destino do redirecionamento.")
            if "captcha" in location.lower():  # o desafio anti-robô é um bloqueio, não um redirecionamento comum
                ratelimit.register_block()
                raise PageBlocked("Página pública redirecionou para o CAPTCHA; a fonte bloqueou a consulta. Os dados anteriores foram preservados.")
            try:
                destination = validate_url(urljoin(current, location), canonical_host=False)
            except (Unavailable, ValueError) as exc:
                raise Unavailable("O Sofascore redirecionou para fora das páginas públicas de futebol permitidas.") from exc
            if _page_identity(destination) != identity:
                raise Unavailable("O Sofascore redirecionou para outro campeonato, time, jogador ou partida.")
            if hop == 3:
                raise Unavailable("O Sofascore excedeu o limite de três redirecionamentos desta página.")
            current = destination
            continue
        if response.status_code in (403, 429):
            ratelimit.register_block()
            raise PageBlocked(f"Página pública respondeu HTTP {response.status_code}; a fonte bloqueou a consulta. Os dados anteriores foram preservados.")
        if response.status_code != 200:
            raise Unavailable(f"Página pública respondeu HTTP {response.status_code}.")
        if "text/html" not in response.headers.get("content-type", ""):
            raise Unavailable("A fonte não retornou HTML.")
        response.encoding = "utf-8"
        if "<title>Just a moment" in response.text or "cf-chl-" in response.text:
            raise PageBlocked("A página exige verificação manual; coleta interrompida.")
        return response.text, current


def parse_document(html, url):
    doc = Document()
    doc.feed(html)
    props = next((s.get("props", {}).get("pageProps") for s in doc.scripts if isinstance(s, dict) and "props" in s), None)
    if not isinstance(props, dict):
        raise Unavailable("A página não trouxe dados estruturados no HTML (ou exige JavaScript).")
    # Operational tracing is not sporting data.
    props = {k: v for k, v in props.items() if not k.startswith("_sentry")}
    return {"url": url, "props": props, "links": list(dict.fromkeys(doc.links)),
            "structured": [s for s in doc.scripts if isinstance(s, dict) and "@context" in s]}


def read_page(url, *, metadata_only=False):
    url = validate_url(url)
    if metadata_only and "/tournament/" not in url:
        raise Unavailable("Informe a página pública de um campeonato para consultar as temporadas.")
    from . import scope as scope_policy
    if not metadata_only and scope_policy.allowed_pairs() is not None:
        parts = urlsplit(url).path.rstrip("/").split("/")
        rid = int(parts[-1]) if parts[-1].isdigit() else None
        if "/tournament/" in url and not scope_policy.allows(rid):
            raise Unavailable("Campeonato fora do escopo autorizado.")
        if "/team/" in url and rid not in scope_policy.team_ids():
            raise Unavailable("Time fora das ligas selecionadas no admin.")
    scope = None if metadata_only else _scope.get()
    if scope is not None and url in scope:
        return scope[url]
    key = "page:" + hashlib.sha256(url.encode()).hexdigest()
    row = None if metadata_only else ApiCache.objects.filter(cache_key=key, fetched_at__gte=timezone.now() - timedelta(minutes=5)).first()
    if row:
        page = row.payload
    else:
        html, final_url = fetch_public_html(url)
        page = parse_document(html, final_url)
        if metadata_only:
            # Form lookup must not register sources, cache sporting data, or project entities.
            if not page["props"].get("uniqueTournament"):
                raise Unavailable("A página não trouxe os metadados do campeonato.")
            return page
        if scope_policy.allowed_pairs() is not None:
            p = page["props"]
            if p.get("event") and not scope_policy.event_allowed(p["event"]):
                raise Unavailable("A partida não pertence às ligas selecionadas no admin.")
            if p.get("uniqueTournament") and not scope_policy.allows(p["uniqueTournament"].get("id"), p.get("info", {}).get("season", {}).get("id")):
                raise Unavailable("A página não corresponde à temporada autorizada.")
        page = scope_policy.restrict_page(page)
        row, _ = ApiCache.objects.update_or_create(cache_key=key, defaults={
            "kind": "page", "payload": page, "fetched_at": timezone.now(),
        })
        from .catalog_sync import project_saved_cache
        project_saved_cache(row)
    index_page(page)
    if scope is not None:
        scope[url] = page
    return page


def remember(kind, rid, url):
    if rid and url:
        ApiCache.objects.update_or_create(cache_key=f"source:{kind}:{rid}", defaults={
            "kind": "source", "payload": {"url": validate_url(url)}, "fetched_at": timezone.now(),
        })


def entity_url(kind, obj):
    rid, slug = obj.get("id"), obj.get("slug")
    if not rid or not slug:
        return None
    if kind == "tournament":
        category = (obj.get("category") or {}).get("slug")
        return f"https://www.sofascore.com/football/tournament/{category}/{slug}/{rid}" if category else None
    return f"https://www.sofascore.com/football/{kind}/{slug}/{rid}"


def index_page(page):
    p = page["props"]
    from . import scope
    allowed_teams = scope.team_ids()
    if allowed_teams is not None:
        from apps.catalog.models import Player
        allowed_players = set(Player.objects.filter(team__sofascore_id__in=allowed_teams).values_list("sofascore_id", flat=True))
    else:
        allowed_players = None
    for key, kind in (("uniqueTournament", "tournament"), ("teamDetails", "team"), ("player", "player")):
        if isinstance(p.get(key), dict):
            rid = p[key].get("id")
            if (kind == "tournament" and scope.allows(rid)
                    or kind == "team" and (allowed_teams is None or rid in allowed_teams)
                    or kind == "player" and (allowed_players is None or rid in allowed_players)):
                remember(kind, rid, page["url"])

    def walk(value, parent=""):
        if isinstance(value, dict):
            kinds = {"team": "team", "homeTeam": "team", "awayTeam": "team", "player": "player", "uniqueTournament": "tournament"}
            if parent in kinds and value.get("id"):
                kind = kinds[parent]
                permitted = (kind == "team" and (allowed_teams is None or value["id"] in allowed_teams)
                             or kind == "player" and (allowed_players is None or value["id"] in allowed_players)
                             or kind == "tournament" and scope.allows(value["id"]))
                if permitted:
                    remember(kind, value["id"], entity_url(kind, value))
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for item in value:
                walk(item, parent)
    walk(p)
    event = p.get("event")
    if isinstance(event, dict) and event.get("id"):
        remember("event", event["id"], page["url"])


def lookup_url(kind, rid):
    row = ApiCache.objects.filter(cache_key=f"source:{kind}:{rid}").first()
    if row:
        return row.payload["url"]
    if kind == "tournament":
        league = TrackedLeague.objects.filter(tournament_id=rid).exclude(source_url="").first()
        if league:
            return league.source_url
    raise Unavailable("Página pública ainda não identificada. Cadastre o link do campeonato no admin e sincronize.")


def tournament_page(tid, sid=None):
    page = read_page(lookup_url("tournament", tid))
    if page["props"].get("uniqueTournament", {}).get("id") != tid:
        raise Unavailable("O HTML retornou outro campeonato.")
    if sid is not None and page["props"].get("info", {}).get("season", {}).get("id") != sid:
        raise Unavailable("Esta temporada não foi entregue no HTML público. Os dados da temporada atual não serão usados no lugar dela.")
    return page


def event_page(eid):
    page = read_page(lookup_url("event", eid))
    if page["props"].get("event", {}).get("id") != eid:
        raise Unavailable("A página entregou outra partida; o identificador no fragmento não seleciona jogos históricos no servidor.")
    return page


def present(props, *names):
    for name in names:
        if name in props and props[name] is not None:
            return props[name]
    raise Unavailable("Recurso ausente do HTML público; pode depender da API/JavaScript do Sofascore.")


def team_page(tid):
    page = read_page(lookup_url("team", tid))
    if page["props"].get("teamDetails", {}).get("id") != tid:
        raise Unavailable("O HTML retornou outro time.")
    return page


def discover_events(tid, sid):
    from .scope import allowed_pairs
    if allowed_pairs() == {(17, 96668)} and (tid, sid) == (17, 96668):
        from .client import _known_events
        return _known_events()
    page = tournament_page(tid, sid)
    p = page["props"]
    events = {}
    # Only links from this competition's teams, never the global popular footer.
    teams = {row["team"]["id"] for table in p.get("standings", []) for row in table.get("rows", []) if row.get("team", {}).get("id")}
    known = ApiCache.objects.filter(cache_key=f"fixtures:{tid}:{sid}").first()
    urls = {}
    for ev in (known.payload if known else []):
        try:
            urls[ev["id"]] = lookup_url("event", ev["id"])
        except Unavailable:
            pass
    for team_id in sorted(teams):
        tp = team_page(team_id)
        # SEO body contains the relevant next/previous match; footer has unrelated sports.
        seo = Document()
        seo.feed(tp["props"].get("seoContent", {}).get("about", ""))
        for href in seo.links:
            m = re.search(r"#id:(\d+)", href)
            if m and "/football/match/" in href:
                eid = int(m[1])
                url = validate_url(urljoin(tp["url"], href))
                urls[eid] = url
                # Register an event only after its returned competition/season is verified.
    for eid in urls:
        try:
            ep = read_page(urls[eid])
            if ep["props"].get("event", {}).get("id") != eid:
                continue
        except PageBlocked:
            raise
        except Unavailable:
            continue
        ev = ep["props"]["event"]
        ut = (ev.get("tournament") or {}).get("uniqueTournament") or {}
        if ut.get("id") == tid and (ev.get("season") or {}).get("id") == sid:
            events[eid] = ev
    if not events:
        raise Unavailable("Nenhuma partida desta temporada foi encontrada nos links do HTML público. Histórico completo não está exposto nesta página.")
    # Preserve historical cached matches, updating current ones by id.
    merged = {ev["id"]: ev for ev in (known.payload if known else []) if ev.get("id")}
    merged.update(events)
    return list(merged.values())


def read_resource(path, params=None):
    """Compatibility adapter for existing loaders. Paths here are labels, NOT URLs."""
    m = re.fullmatch(r"/unique-tournament/(\d+)(.*)", path)
    if m:
        tid, suffix = int(m[1]), m[2]
        if suffix in ("", "/seasons"):
            p = tournament_page(tid)["props"]
            return {"uniqueTournament": p.get("uniqueTournament"), "seasons": p.get("seasons", [])}
        sm = re.fullmatch(r"/season/(\d+)/(.*)", suffix)
        if sm:
            sid, resource = int(sm[1]), sm[2]
            p = tournament_page(tid, sid)["props"]
            if resource == "standings/total":
                return {"standings": present(p, "standings")}
            if resource == "top-players/overall":
                return {"topPlayers": present(p, "topPlayers")}
    m = re.fullmatch(r"/event/(\d+)(.*)", path)
    if m:
        p = event_page(int(m[1]))["props"]
        suffix = m[2]
        key = {"": "event", "/statistics": "statistics", "/lineups": "lineups", "/incidents": "incidents", "/h2h/events": "events"}.get(suffix)
        if key:
            return {key: present(p, key)} if key != "lineups" else present(p, key)
    m = re.fullmatch(r"/team/(\d+)(.*)", path)
    if m:
        p = team_page(int(m[1]))["props"]
        if not m[2]:
            return {"team": p["teamDetails"]}
        if m[2] == "/players":
            value = present(p, "players")
            return value if isinstance(value, dict) else {"players": value}
    m = re.fullmatch(r"/player/(\d+)", path)
    if m:
        p = read_page(lookup_url("player", int(m[1])))["props"]
        if p.get("player", {}).get("id") != int(m[1]):
            raise Unavailable("O HTML retornou outro jogador.")
        return {"player": present(p, "player")}
    raise Unavailable("Recurso não disponível pela coleta de HTML público. Nenhuma API será acessada.")
