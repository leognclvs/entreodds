"""
Traduz o payload cru da SportMonks pros formatos que o frontend já consome
(`TeamStanding`, `MatchListItem`, `TopScorer` de
`frontend-eo/src/types/catalog.ts`) — assim os componentes da tela de
Estatísticas (`StandingsTable`, `MatchesByRound`, `ScorersTable`) não mudam.

Nada aqui chama a API — recebe o payload já cacheado (ver `client.py`).
"""

import re
from datetime import date

#: Só as 3 temporadas mais recentes (é o que o plano cobre e o que interessa
#: nas telas de time/jogador). "2024", "2024/2025" → ano 2024.
_ANO_MIN = date.today().year - 2
_ANO_RE = re.compile(r"(19|20)\d{2}")


def _temporada_recente(nome: str | None) -> bool:
    m = _ANO_RE.search(str(nome or ""))
    return bool(m) and int(m.group(0)) >= _ANO_MIN


def _iso_utc(starting_at: str | None) -> str | None:
    """
    `"2026-09-06 19:00:00"` (UTC, formato da SportMonks) → `"2026-09-06T19:00:00Z"`.
    O `Z` é essencial: sem ele o `new Date()` do browser interpreta como
    horário LOCAL. O frontend formata sempre em America/Sao_Paulo
    (ver `lib/format.formatHoraBR`).
    """
    s = (starting_at or "").strip()
    if not s:
        return None
    s = s.replace(" ", "T")
    if not s.endswith("Z") and "+" not in s[10:]:
        s += "Z"
    return s


# ── Status ────────────────────────────────────────────────────────────────────
_FINISHED = {"FT", "AET", "FT_PEN", "AWARDED", "WO"}
_LIVE = {"1H", "2H", "HT", "ET", "BREAK", "PEN_LIVE", "LIVE", "INT", "SUSP", "AWaiting_ET", "ET_BREAK"}


def _match_status(state: dict | None) -> str:
    code = ((state or {}).get("developer_name") or (state or {}).get("state") or "").upper()
    if code in _FINISHED:
        return "finished"
    if code in _LIVE:
        return "live"
    return "scheduled"


# ── Classificação ─────────────────────────────────────────────────────────────
#: palavra na descrição da regra (`rule.type.name` da SportMonks) → cor da
#: faixa na tabela. Casa por substring (minúsculas); a ORDEM importa — o mais
#: específico primeiro (ex.: "libertadores qualifiers" antes de "libertadores",
#: "champions league play-off" antes de "champions league").
_ZONE_COLORS = [
    ("libertadores qualifiers", "#34d399"),   # pré-Libertadores (verde claro)
    ("libertadores", "#10b981"),
    ("sudamericana", "#3b82f6"),
    ("sud-americana", "#3b82f6"),
    ("champions league play", "#f59e0b"),
    ("champions league", "#10b981"),
    ("8th finals", "#10b981"),                 # UCL/UEL fase de liga → oitavas direto
    ("round of 16", "#10b981"),
    ("knockout", "#10b981"),
    ("promotion", "#10b981"),
    ("europa league", "#3b82f6"),
    ("conference", "#8b5cf6"),
    ("relegation", "#ef4444"),
    ("rebaixamento", "#ef4444"),
    ("play-off", "#f59e0b"),
    ("playoff", "#f59e0b"),
    ("play off", "#f59e0b"),
]


def _zone(description: str | None):
    if not description:
        return None, None
    low = description.lower()
    for palavra, cor in _ZONE_COLORS:
        if palavra in low:
            return cor, description
    return None, description


_ADVANCED_KEYS = [
    "xg", "xga", "shots", "shots_on_target", "possession", "corners", "fouls",
    "yellow_cards", "red_cards", "passes", "pass_accuracy", "big_chances",
    "big_chances_scored", "big_chances_missed", "touches_in_box", "offsides",
    "dribbles", "dribbles_won", "duels_won", "accurate_crosses", "passes_final_third",
    "accurate_passes", "accurate_long_balls", "tackles", "interceptions", "clearances",
    "ball_losses", "fouls_suffered", "saves", "goals_conceded", "goals_prevented",
    "big_saves", "punches",
]


def _empty_advanced() -> dict:
    """Campos "avançados" de `TeamStanding` — a classificação da SportMonks não os traz por time, ficam zerados (o frontend degrada pra 0)."""
    return {k: 0 for k in _ADVANCED_KEYS}


def _detail(details: list, code: str, default=0):
    for d in details or []:
        if (d.get("type") or {}).get("code") == code:
            return d.get("value", default)
    return default


def _form_string(form: list) -> str:
    ordenado = sorted(form or [], key=lambda f: f.get("sort_order", 0))
    return "".join((f.get("form") or "")[:1] for f in ordenado)[-5:]


def standings(payload: list) -> list[dict]:
    out = []
    for row in payload or []:
        det = row.get("details", []) or []
        team = row.get("participant", {}) or {}
        desc = ((row.get("rule") or {}).get("type") or {}).get("name")
        cor, desc = _zone(desc)
        gf = _detail(det, "overall-goals-for")
        ga = _detail(det, "overall-goals-against")
        out.append({
            "team_id": str(team.get("id")) if team.get("id") is not None else None,
            "team_name": team.get("name") or "",
            "team_logo": team.get("image_path") or None,
            "played": _detail(det, "overall-matches-played"),
            "wins": _detail(det, "overall-won"),
            "draws": _detail(det, "overall-draw"),
            "losses": _detail(det, "overall-lost"),
            "goals_for": gf,
            "goals_against": ga,
            "goal_diff": _detail(det, "goal-difference", gf - ga),
            "points": row.get("points") if row.get("points") is not None else _detail(det, "overall-points"),
            "form": _form_string(row.get("form", [])),
            "position": row.get("position"),
            "zone_color": cor,
            "zone_description": desc,
            **_empty_advanced(),
        })
    out.sort(key=lambda r: r["position"] or 999)
    return out


# ── Partidas ─────────────────────────────────────────────────────────────────
_ROUND_NUM = re.compile(r"\d+")

#: Fase de mata-mata (nome do `stage`) → (ordem, rótulo). A ordem entra
#: depois da fase de liga/grupos (base 100) pra não colidir com as rodadas
#: numeradas. Checar "semi"/"quarter" ANTES de "final" (contêm "final").
#: Fases eliminatórias NUMERADAS ("1st Round"…) usam o próprio número (1-9),
#: que fica antes destes.
_KO_STAGES = [
    ("knockout round", (10, "Playoffs")),
    ("play-off", (10, "Playoffs")),
    ("play off", (10, "Playoffs")),
    ("playoff", (10, "Playoffs")),
    ("round of 16", (11, "Oitavas de final")),
    ("8th finals", (11, "Oitavas de final")),
    ("last 16", (11, "Oitavas de final")),
    ("quarter", (12, "Quartas de final")),
    ("semi", (13, "Semifinais")),
    ("3rd place", (14, "Disputa de 3º lugar")),
    ("third place", (14, "Disputa de 3º lugar")),
    ("final", (15, "Final")),
]


def _knockout(item: dict):
    """`(ordem, rótulo)` se a fixture é de mata-mata; senão `None`."""
    st = item.get("stage") or {}
    tipo = ((st.get("type") or {}).get("name") or "").lower()
    nome = (st.get("name") or "").lower()
    alvo = f"{nome} {tipo}"
    if "knock" not in tipo and not any(k in alvo for k, _ in _KO_STAGES):
        return None
    for chave, val in _KO_STAGES:
        if chave in alvo:
            return val
    m = _ROUND_NUM.search(nome)  # ex.: "1st Round", "2nd Round"
    if m:
        n = int(m.group(0))
        return (n, st.get("name") or f"{n}ª fase")
    return (0, st.get("name") or "Mata-mata")


def _matchday(round_obj: dict | None, ordem: dict, ko=None) -> int:
    if ko is not None:
        return 100 + ko[0]
    nome = (round_obj or {}).get("name") or ""
    m = _ROUND_NUM.search(str(nome))
    if m:
        return int(m.group(0))
    return ordem.get(str(nome), 1)


def _score(scores: list, participant_id, current: bool = True) -> int:
    """Gols do participante. `CURRENT` = placar corrente (inclui prorrogação); senão soma 1T+2T."""
    total = None
    for s in scores or []:
        if s.get("participant_id") != participant_id:
            continue
        desc = (s.get("description") or "").upper()
        val = (s.get("score") or {}).get("goals")
        if val is None:
            continue
        if current and desc == "CURRENT":
            return val
        if not current and desc in ("1ST_HALF", "2ND_HALF"):
            total = (total or 0) + val
    return total or 0


def _is_qualifying(item: dict) -> bool:
    """Fixture de fase preliminar/qualificatória (ex.: pré-Champions) — fica FORA da tela."""
    st = item.get("stage") or {}
    tipo = ((st.get("type") or {}).get("name") or "").lower()
    nome = (st.get("name") or "").lower()
    return "qualif" in tipo or "qualif" in nome or "preliminar" in nome or "preliminary" in nome


def fixtures(payload: list, competition_name: str, season_label: str) -> list[dict]:
    partidas = [item for item in payload or [] if not _is_qualifying(item)]

    ordem: dict[str, int] = {}
    for item in partidas:
        if _knockout(item):
            continue
        nome = str((item.get("round") or {}).get("name") or "")
        if nome and not _ROUND_NUM.search(nome) and nome not in ordem:
            ordem[nome] = len(ordem) + 1

    out = []
    for item in partidas:
        parts = item.get("participants", []) or []
        home = next((p for p in parts if (p.get("meta") or {}).get("location") == "home"), None)
        away = next((p for p in parts if (p.get("meta") or {}).get("location") == "away"), None)
        rnd = item.get("round") or {}
        rnd_name = str(rnd.get("name") or "")
        stage_name = ((item.get("stage") or {}).get("name") or "")
        group_name = ((item.get("group") or {}).get("name") or "") or None
        ko = _knockout(item)
        matchday = _matchday(rnd, ordem, ko)
        if ko:
            round_label = ko[1]
        elif _ROUND_NUM.search(rnd_name):
            round_label = f"Rodada {matchday}"
        else:
            round_label = rnd_name or stage_name or f"Rodada {matchday}"
        hid = home.get("id") if home else None
        aid = away.get("id") if away else None
        out.append({
            "id": str(item.get("id")),
            "competition": None,
            "competition_name": competition_name,
            "season": str(season_label),
            "home_team": str(hid) if hid is not None else None,
            "away_team": str(aid) if aid is not None else None,
            "home_team_name": (home or {}).get("name") or "",
            "away_team_name": (away or {}).get("name") or "",
            "home_team_logo": (home or {}).get("image_path") or None,
            "away_team_logo": (away or {}).get("image_path") or None,
            "home_score": _score(item.get("scores", []), hid),
            "away_score": _score(item.get("scores", []), aid),
            "date": _iso_utc(item.get("starting_at")),
            "matchday": matchday,
            "status": _match_status(item.get("state")),
            "group_name": group_name or (stage_name if "group" in stage_name.lower() else None),
            "round_label": round_label,
            "oddspedia_url": None,
        })
    return out


# ── Artilheiros ──────────────────────────────────────────────────────────────
def top_scorers(payload: list) -> list[dict]:
    gols = [x for x in payload or [] if (x.get("type") or {}).get("code") == "goal-topscorer"]
    assist_por_jogador = {
        x.get("player_id"): x.get("total") or 0
        for x in payload or []
        if (x.get("type") or {}).get("code") == "assist-topscorer"
    }
    out = []
    for x in sorted(gols, key=lambda r: r.get("position") or 999)[:40]:
        pl = x.get("player", {}) or {}
        out.append({
            "player_name": pl.get("display_name") or pl.get("name") or "",
            "team_name": (x.get("participant", {}) or {}).get("name") or "",
            "goals": x.get("total") or 0,
            "assists": assist_por_jogador.get(x.get("player_id"), 0),
            "participacoes": 0,  # a SportMonks não traz jogos disputados no ranking de artilheiros
        })
    return out


# ── Detalhe de partida (header + stats + escalação + eventos) ────────────────
def _participants(item: dict):
    parts = item.get("participants", []) or []
    home = next((p for p in parts if (p.get("meta") or {}).get("location") == "home"), None)
    away = next((p for p in parts if (p.get("meta") or {}).get("location") == "away"), None)
    return home, away


def _penalties(scores: list, participant_id):
    for s in scores or []:
        if s.get("participant_id") != participant_id:
            continue
        if "PENALT" in (s.get("description") or "").upper():
            return (s.get("score") or {}).get("goals")
    return None


def _coach_name(coaches: list, participant_id):
    for c in coaches or []:
        if (c.get("meta") or {}).get("participant_id") == participant_id:
            return c.get("display_name") or c.get("name")
    return None


def _main_referee(referees: list):
    ref = next((r for r in referees or [] if r.get("type_id") == 6), (referees or [None])[0])
    if not ref:
        return None
    r = ref.get("referee") or {}
    return r.get("display_name") or r.get("name")


_STAT_CODE_MAP = {
    "ball-possession": "possession",
    "shots-total": "shots",
    "shots-on-target": "shots_on_target",
    "corners": "corners",
    "fouls": "fouls",
    "offsides": "offsides",
    "yellowcards": "yellow_cards",
    "redcards": "red_cards",
    "saves": "saves",
    "passes": "passes",
    "accurate-passes": "accurate_passes",
    "accurate-crosses": "accurate_crosses",
    "shots-blocked": "big_saves",
    "expected-goals": "xg",
}


def _team_stat_block(name, logo, goals_for, goals_against):
    base = {k: 0 for k in _ADVANCED_KEYS}
    base.update({
        "team_id": None, "team_name": name or "", "played": 1,
        "wins": 0, "draws": 0, "losses": 0,
        "goals_for": goals_for, "goals_against": goals_against,
        "goal_diff": goals_for - goals_against, "points": 0, "form": "",
        "zone_color": None, "zone_description": None,
    })
    return base


def _event_type(code: str, addition: str | None) -> str | None:
    c = (code or "").lower()
    add = (addition or "").lower()
    if "owngoal" in c or "own goal" in add:
        return "own_goal"
    if "penalty" in c and "missed" not in c:
        return "penalty"
    if c == "goal":
        return "goal"
    if c in ("yellowcard", "yellowred") or "yellow" in c:
        return "red_card" if "red" in c else "yellow_card"
    if "redcard" in c:
        return "red_card"
    if "substitution" in c:
        return "substitution"
    return None


def match_bundle(item: dict) -> dict:
    """Do payload cru de UMA fixture → `{match, stats, lineups, events}` (formatos de `types/catalog.ts`)."""
    if not item:
        return {"match": None, "stats": None, "lineups": [], "events": []}

    home, away = _participants(item)
    hid = (home or {}).get("id")
    aid = (away or {}).get("id")
    scores = item.get("scores", []) or []
    hs = _score(scores, hid)
    as_ = _score(scores, aid)
    formations = {f.get("participant_id"): f.get("formation") for f in item.get("formations", []) or []}
    venue = item.get("venue") or {}
    rnd = item.get("round") or {}

    match = {
        "id": str(item.get("id")),
        "competition": None,
        "competition_name": (item.get("league") or {}).get("name") or "",
        "season": None,
        "group_name": ((item.get("group") or {}).get("name")) or None,
        "home_team": str(hid) if hid is not None else None,
        "away_team": str(aid) if aid is not None else None,
        "home_team_name": (home or {}).get("name") or "",
        "away_team_name": (away or {}).get("name") or "",
        "home_team_logo": (home or {}).get("image_path") or None,
        "away_team_logo": (away or {}).get("image_path") or None,
        "home_score": hs,
        "away_score": as_,
        "home_penalties": _penalties(scores, hid),
        "away_penalties": _penalties(scores, aid),
        "date": _iso_utc(item.get("starting_at")),
        "matchday": _matchday(rnd, {}),
        "status": _match_status(item.get("state")),
        "home_formation": formations.get(hid),
        "away_formation": formations.get(aid),
        "referee_name": _main_referee(item.get("referees", [])),
        "venue_name": venue.get("name"),
        "venue_city": venue.get("city_name"),
        "home_coach": _coach_name(item.get("coaches", []), hid),
        "away_coach": _coach_name(item.get("coaches", []), aid),
        "odds_home": None,
        "odds_draw": None,
        "odds_away": None,
    }

    # ── stats casa × fora ──────────────────────────────────────────────
    stats = None
    raw_stats = item.get("statistics", []) or []
    if raw_stats:
        h = _team_stat_block((home or {}).get("name"), None, hs, as_)
        a = _team_stat_block((away or {}).get("name"), None, as_, hs)
        for s in raw_stats:
            alvo = h if s.get("location") == "home" else a
            campo = _STAT_CODE_MAP.get((s.get("type") or {}).get("code"))
            if campo:
                alvo[campo] = (s.get("data") or {}).get("value") or 0
        stats = {"home": h, "away": a}

    # ── escalação (PlayerMatchStatRow) ────────────────────────────────
    lineups = []
    for lu in item.get("lineups", []) or []:
        det = {(x.get("type") or {}).get("code"): x for x in lu.get("details", []) or []}

        def _d(code, key="value"):
            v = (det.get(code) or {}).get("data") or (det.get(code) or {}).get(key)
            if isinstance(v, dict):
                return v.get("total") or v.get("value") or 0
            return v or 0

        lado = "home" if lu.get("team_id") == hid else "away"
        pl = lu.get("player") or {}
        lineups.append({
            "id": str(lu.get("id")),
            "match": str(item.get("id")),
            "player": str(lu.get("player_id")) if lu.get("player_id") is not None else None,
            "player_name": lu.get("player_name") or pl.get("display_name") or pl.get("name") or "",
            "position": (pl.get("position") or {}).get("name") or "",
            "jersey_number": lu.get("jersey_number"),
            "team": lado,
            "team_name": (home if lado == "home" else away or {}).get("name") or "" if (home or away) else "",
            "is_starter": lu.get("type_id") == 11,
            "is_captain": bool(lu.get("captain")),
            "minutes_played": _d("minutes-played"),
            "rating": float(_d("rating") or 0),
            "goals": _d("goals"),
            "assists": _d("assists"),
            "shots": _d("shots-total"),
            "shots_on_target": _d("shots-on-target"),
            "xg": float(_d("expected-goals") or 0),
            "xa": float(_d("expected-assists") or 0),
            "key_passes": _d("key-passes"),
            "passes": _d("passes"),
            "pass_accuracy": float(_d("passes-accuracy") or 0),
            "dribbles": _d("dribbles"),
            "dribbles_won": _d("successful-dribbles"),
            "duels_won": _d("duels-won"),
            "big_chances": 0, "big_chances_scored": 0, "big_chances_missed": 0,
            "touches_in_box": 0, "offsides": _d("offsides"),
            "saves": _d("saves"), "goals_conceded": _d("goals-conceded"),
            "goals_prevented": 0, "big_saves": 0,
            "tackles": _d("tackles"), "interceptions": _d("interceptions"),
            "clearances": _d("clearances"),
            "yellow_cards": _d("yellowcards"), "red_cards": _d("redcards"),
        })

    # ── eventos (MatchEvent) ──────────────────────────────────────────
    events = []
    for e in sorted(item.get("events", []) or [], key=lambda x: (x.get("minute") or 0, x.get("sort_order") or 0)):
        tipo = _event_type((e.get("type") or {}).get("code"), e.get("addition"))
        if not tipo:
            continue
        events.append({
            "id": str(e.get("id")),
            "match": str(item.get("id")),
            "type": tipo,
            "minute": (e.get("minute") or 0) + (e.get("extra_minute") or 0),
            "team": "home" if e.get("participant_id") == hid else "away",
            "player_name": e.get("player_name") or "",
            "player": str(e.get("player_id")) if e.get("player_id") is not None else None,
            "assist_player_name": e.get("related_player_name") or None,
            "description": e.get("addition") or None,
        })

    return {"match": match, "stats": stats, "lineups": lineups, "events": events}


def head_to_head(payload: list, home_id, away_id, home_name: str, away_name: str) -> dict:
    """Lista de confrontos diretos → `HeadToHead` (retrospecto por NOME de time + partidas)."""
    pontos = {home_name: 0, away_name: 0}
    saldo = {home_name: 0, away_name: 0}
    gols = {home_name: 0, away_name: 0}
    partidas = []
    for item in payload or []:
        h, a = _participants(item)
        hid = (h or {}).get("id")
        aid = (a or {}).get("id")
        hs = _score(item.get("scores", []), hid)
        as_ = _score(item.get("scores", []), aid)
        # mapeia os dois times do confronto pros nomes fixos (home_name/away_name)
        for pid, gf, ga in ((hid, hs, as_), (aid, as_, hs)):
            nome = home_name if pid == home_id else away_name if pid == away_id else None
            if nome is None:
                continue
            gols[nome] += gf
            saldo[nome] += gf - ga
            pontos[nome] += 3 if gf > ga else 1 if gf == ga else 0
        partidas.append({
            "id": str(item.get("id")), "competition": None,
            "competition_name": (item.get("league") or {}).get("name") or "",
            "season": None,
            "home_team": str(hid) if hid is not None else None,
            "away_team": str(aid) if aid is not None else None,
            "home_team_name": (h or {}).get("name") or "",
            "away_team_name": (a or {}).get("name") or "",
            "home_team_logo": (h or {}).get("image_path") or None,
            "away_team_logo": (a or {}).get("image_path") or None,
            "home_score": hs, "away_score": as_,
            "date": _iso_utc(item.get("starting_at")),
            "matchday": 0, "status": _match_status(item.get("state")),
            "group_name": None, "oddspedia_url": None,
        })
    partidas.sort(key=lambda m: m["date"] or "", reverse=True)
    return {"retrospecto": {"pontos": pontos, "saldo": saldo, "gols": gols}, "partidas": partidas}


# ── Ao vivo ────────────────────────────────────────────────────────────────
def live_matches(payload: list, allowed_league_ids: set | None = None) -> list[dict]:
    """`/livescores/inplay` cru → `MatchListItem[]` (status sempre 'live'), opcionalmente só das ligas rastreadas."""
    out = []
    for item in payload or []:
        if allowed_league_ids is not None and item.get("league_id") not in allowed_league_ids:
            continue
        h, a = _participants(item)
        hid = (h or {}).get("id")
        aid = (a or {}).get("id")
        out.append({
            "id": str(item.get("id")),
            "competition": None,
            "competition_name": (item.get("league") or {}).get("name") or "",
            "season": None,
            "home_team": str(hid) if hid is not None else None,
            "away_team": str(aid) if aid is not None else None,
            "home_team_name": (h or {}).get("name") or "",
            "away_team_name": (a or {}).get("name") or "",
            "home_team_logo": (h or {}).get("image_path") or None,
            "away_team_logo": (a or {}).get("image_path") or None,
            "home_score": _score(item.get("scores", []), hid),
            "away_score": _score(item.get("scores", []), aid),
            "date": _iso_utc(item.get("starting_at")),
            "matchday": _matchday(item.get("round"), {}),
            "status": "live",
            "group_name": None,
            "oddspedia_url": None,
        })
    return out


# ── Time (header + elenco + partidas) ───────────────────────────────────────
def _fixture_list(items: list) -> list[dict]:
    out = []
    for item in items or []:
        h, a = _participants(item)
        hid = (h or {}).get("id")
        aid = (a or {}).get("id")
        out.append({
            "id": str(item.get("id")), "competition": None,
            "competition_name": (item.get("league") or {}).get("name") or "",
            "season": None,
            "home_team": str(hid) if hid is not None else None,
            "away_team": str(aid) if aid is not None else None,
            "home_team_name": (h or {}).get("name") or "",
            "away_team_name": (a or {}).get("name") or "",
            "home_team_logo": (h or {}).get("image_path") or None,
            "away_team_logo": (a or {}).get("image_path") or None,
            "home_score": _score(item.get("scores", []), hid),
            "away_score": _score(item.get("scores", []), aid),
            "date": _iso_utc(item.get("starting_at")),
            "matchday": _matchday(item.get("round"), {}),
            "status": _match_status(item.get("state")),
            "group_name": None, "oddspedia_url": None,
        })
    out.sort(key=lambda m: m["date"] or "", reverse=True)
    return out


def team_bundle(t: dict, season_stat_blocks: list | None = None) -> dict:
    if not t:
        return {"team": None, "matches": [], "squad": []}
    team = {
        "id": str(t.get("id")),
        "name": t.get("name") or "",
        "short_name": t.get("short_code") or "",
        "country": (t.get("country") or {}).get("name") or "",
        "logo": t.get("image_path") or None,
        "history": "",
        "founded_year": t.get("founded"),
        "stadium": (t.get("venue") or {}).get("name") or "",
        "colors": "",
    }
    squad = []
    for sq in t.get("players", []) or []:
        pl = sq.get("player") or {}
        squad.append({
            "id": str(pl.get("id")),
            "name": pl.get("display_name") or pl.get("name") or "",
            "team": str(t.get("id")),
            "position": (pl.get("position") or {}).get("name") or "",
            "nationality": "",
            "age": None,
            "number": sq.get("jersey_number"),
            "photo": pl.get("image_path") or None,
        })
    # finished mais recentes primeiro, depois os agendados mais próximos primeiro
    passadas = _fixture_list(t.get("latest", []) or [])
    futuras = _fixture_list(t.get("upcoming", []) or [])
    futuras.sort(key=lambda m: m["date"] or "")
    return {
        "team": team,
        "matches": passadas + futuras,
        "squad": squad,
        "season_stats": _team_season_stats(season_stat_blocks or []),
    }


#: code da estatística de time (SportMonks) → campo do `TeamCareerStanding`,
#: e se o valor vem do `count` (soma) ou `average` (média).
_TEAM_SEASON_STAT_MAP = {
    "team-wins": ("wins", "count"),
    "team-draws": ("draws", "count"),
    "team-lost": ("losses", "count"),
    "goals": ("goals_for", "count"),
    "goals-conceded": ("goals_against", "count"),
    "ball-possession": ("possession", "average"),
    "shots": ("shots", "average"),
    "corners": ("corners", "average"),
    "fouls": ("fouls", "average"),
}


def _team_season_stats(blocks: list) -> list[dict]:
    out = []
    for b in blocks:
        season = b.get("season") or {}
        liga = (season.get("league") or {}).get("name")
        if not b.get("has_values") or not season.get("name") or not liga:
            continue
        if not _temporada_recente(season.get("name")):
            continue
        row = {k: 0 for k in _ADVANCED_KEYS}
        row.update({
            "team_id": str(b.get("team_id")) if b.get("team_id") is not None else None,
            "team_name": "", "played": 0, "wins": 0, "draws": 0, "losses": 0,
            "goals_for": 0, "goals_against": 0, "goal_diff": 0, "points": 0, "form": "",
            "zone_color": None, "zone_description": None,
            "competition_name": f"{liga} — {season['name']}",
        })
        for d in b.get("details", []) or []:
            code = (d.get("type") or {}).get("code")
            mapa = _TEAM_SEASON_STAT_MAP.get(code)
            if not mapa:
                continue
            campo, chave = mapa
            val = d.get("value") or {}
            if isinstance(val.get("all"), dict):  # ex.: team-wins/goals vêm como {all:{count,...}, home:{}, away:{}}
                val = val["all"]
            row[campo] = val.get(chave) or val.get("count") or val.get("average") or val.get("value") or 0
        row["played"] = row["wins"] + row["draws"] + row["losses"]
        row["goal_diff"] = row["goals_for"] - row["goals_against"]
        row["points"] = row["wins"] * 3 + row["draws"]
        if row["played"]:
            out.append(row)
    out.sort(key=lambda r: r["competition_name"])
    return out


# ── Jogador (header + estatísticas por temporada) ──────────────────────────
_PLAYER_STAT_MAP = {
    "goals": "goals", "assists": "assists",
    "shots-total": "shots", "shots-on-target": "shots_on_target",
    "expected-goals": "xg", "expected-assists": "xa",
    "key-passes": "key_passes", "passes": "passes", "accurate-passes": "accurate_passes",
    "successful-dribbles": "dribbles_won", "dribbles": "dribbles",
    "tackles": "tackles", "interceptions": "interceptions", "clearances": "clearances",
    "fouls": "fouls_committed", "fouls-drawn": "fouls_suffered",
    "saves": "saves", "goals-conceded": "goals_conceded",
    "yellowcards": "yellow_cards", "redcards": "red_cards",
    "minutes-played": "minutes_played", "appearances": "matches_played",
    "rating": "rating",
}
_PLAYER_ZERO_KEYS = [
    "matches_played", "minutes_played", "goals", "assists", "shots", "shots_on_target",
    "xg", "xa", "big_chances", "big_chances_scored", "big_chances_missed", "touches_in_box",
    "offsides", "key_passes", "passes", "accurate_passes", "pass_accuracy", "accurate_crosses",
    "accurate_long_balls", "passes_final_third", "dribbles", "dribbles_won", "duels_won",
    "duels_won_pct", "aerial_duels_won_pct", "tackles", "interceptions", "clearances",
    "ball_losses", "fouls_committed", "fouls_suffered", "saves", "goals_conceded",
    "goals_prevented", "big_saves", "punches", "yellow_cards", "red_cards", "rating",
]


def _detail_value(d: dict):
    v = d.get("value")
    if isinstance(v, dict):
        return v.get("total", v.get("average", v.get("value", 0))) or 0
    return v or 0


def _player_season_row(block: dict) -> dict:
    season = block.get("season") or {}
    liga = (season.get("league") or {}).get("name")
    row = {k: 0 for k in _PLAYER_ZERO_KEYS}
    row["competition_name"] = liga or (f"Liga {season.get('league_id')}" if season.get("league_id") else "—")
    row["season_name"] = season.get("name") or ""
    for d in block.get("details", []) or []:
        code = (d.get("type") or {}).get("code")
        campo = _PLAYER_STAT_MAP.get(code)
        if campo:
            row[campo] = _detail_value(d)
    return row


_PLAYER_MATCH_MAP = {
    "minutes-played": "minutes_played",
    "goals": "goals",
    "assists": "assists",
    "shots-total": "shots",
    "shots-on-target": "shots_on_target",
    "expected-goals": "xg",
    "expected-assists": "xa",
    "rating": "rating",
    "yellowcards": "yellow_cards",
}


def player_recent_matches(latest_rows: list, fixtures_by_id: dict) -> list[dict]:
    """`p['latest']` (linhas de escalação com stats) + fixtures resolvidas → `PlayerRecentMatch[]`."""
    out = []
    for lu in latest_rows or []:
        fx = fixtures_by_id.get(lu.get("fixture_id"))
        if not fx:
            continue
        home, away = _participants(fx)
        hid = (home or {}).get("id")
        lado = "home" if lu.get("team_id") == hid else "away"
        det = {(x.get("type") or {}).get("code"): (x.get("data") or {}).get("value")
               for x in lu.get("details", []) or []}
        linha = {
            "match_id": str(lu.get("fixture_id")),
            "date": _iso_utc(fx.get("starting_at")),
            "competition": (fx.get("league") or {}).get("name") or "",
            "home_team": (home or {}).get("name") or "",
            "away_team": (away or {}).get("name") or "",
            "home_score": _score(fx.get("scores", []), hid),
            "away_score": _score(fx.get("scores", []), (away or {}).get("id")),
            "team": lado,
            "goals": 0, "assists": 0, "rating": 0.0, "minutes_played": 0,
            "shots": 0, "shots_on_target": 0, "xg": 0.0, "xa": 0.0, "yellow_cards": 0,
        }
        for code, campo in _PLAYER_MATCH_MAP.items():
            if code in det and det[code] is not None:
                linha[campo] = det[code]
        linha["rating"] = float(linha["rating"] or 0)
        linha["xg"] = float(linha["xg"] or 0)
        linha["xa"] = float(linha["xa"] or 0)
        out.append(linha)
    out.sort(key=lambda m: m["date"] or "", reverse=True)
    return out[:15]


def player_bundle(p: dict, fixtures_by_id: dict | None = None) -> dict:
    if not p:
        return {"player": None, "stats": None}
    player = {
        "id": str(p.get("id")),
        "name": p.get("display_name") or p.get("name") or "",
        "team": None,
        "position": (p.get("position") or {}).get("name") or "",
        "nationality": (p.get("nationality") or {}).get("name") or "",
        "age": _age(p.get("date_of_birth")),
        "number": None,
        "photo": p.get("image_path") or None,
    }
    blocos = [
        b for b in p.get("statistics", []) or []
        if b.get("details") and _temporada_recente((b.get("season") or {}).get("name"))
    ]
    por_competicao = [r for r in (_player_season_row(b) for b in blocos)
                      if r["matches_played"] or r["goals"] or r["assists"] or r["minutes_played"]]
    geral = {k: 0 for k in _PLAYER_ZERO_KEYS}
    for row in por_competicao:
        for k in _PLAYER_ZERO_KEYS:
            if k == "rating":
                continue
            geral[k] += row.get(k, 0) or 0
    ratings = [r["rating"] for r in por_competicao if r.get("rating")]
    geral["rating"] = round(sum(ratings) / len(ratings), 2) if ratings else 0
    geral["competition_name"] = ""
    geral["season_name"] = "Carreira"
    recentes = player_recent_matches(p.get("latest", []) or [], fixtures_by_id or {})
    stats = {"geral": geral, "por_competicao": por_competicao, "partidas_recentes": recentes}
    return {"player": player, "stats": stats}


def _age(dob: str | None):
    if not dob:
        return None
    try:
        from datetime import date
        y, m, d = (int(x) for x in dob[:10].split("-"))
        hoje = date.today()
        return hoje.year - y - ((hoje.month, hoje.day) < (m, d))
    except (ValueError, TypeError):
        return None


# ── Previsões (SportMonks Predictions) → forma de `MatchPrediction` ─────────
_PRED_LABELS = {
    "home": "Casa", "away": "Fora", "draw": "Empate",
    "yes": "Sim", "no": "Não", "equal": "Exato",
}
#: Dupla Chance usa estas chaves (duas seleções OU-lógica).
_DC_LABELS = {"draw_home": "Casa ou Empate", "home_away": "Casa ou Fora", "draw_away": "Empate ou Fora"}
_HT_HALF = {"home": "Casa", "away": "Fora", "draw": "Empate"}
#: developer_name da SportMonks → (nome exibido, categoria do painel). Só os
#: mercados que valem a pena mostrar (o endpoint traz ~25).
_PRED_MARKETS = {
    "FULLTIME_RESULT_PROBABILITY": ("Resultado Final", "resultado"),
    "DOUBLE_CHANCE_PROBABILITY": ("Dupla Chance", "resultado"),
    "CORRECT_SCORE_PROBABILITY": ("Placar Exato (top 8)", "resultado"),
    "BOTH_TEAMS_TO_SCORE_PROBABILITY": ("Ambas Marcam", "gols"),
    "BTTS_PROBABILITY": ("Ambas Marcam", "gols"),
    "OVER_UNDER_1_5_PROBABILITY": ("Mais/Menos 1.5 Gols", "gols"),
    "OVER_UNDER_2_5_PROBABILITY": ("Mais/Menos 2.5 Gols", "gols"),
    "OVER_UNDER_3_5_PROBABILITY": ("Mais/Menos 3.5 Gols", "gols"),
    "FIRST_HALF_WINNER_PROBABILITY": ("Vencedor 1º Tempo", "tempos"),
    "HTFT_PROBABILITY": ("Intervalo / Final", "tempos"),
    "TEAM_TO_SCORE_FIRST_PROBABILITY": ("Marca Primeiro", "especiais"),
    "CORNERS_OVER_UNDER_8_PROBABILITY": ("Escanteios +8.5", "especiais"),
    "CORNERS_OVER_UNDER_9_PROBABILITY": ("Escanteios +9.5", "especiais"),
}


def _pred_label(chave: str, modo: str) -> str:
    if modo == "htft" and "_" in chave:
        a, b = chave.split("_", 1)
        return f"{_HT_HALF.get(a, a)} / {_HT_HALF.get(b, b)}"
    if modo == "dc":
        return _DC_LABELS.get(chave, chave.replace("_", " ").title())
    return _PRED_LABELS.get(chave, chave.replace("_", " ").title())


def _pred_outcomes(valores: dict, modo: str = "") -> list[dict]:
    out = []
    for chave, pct in valores.items():
        try:
            p = float(pct)
        except (TypeError, ValueError):
            continue
        prob = max(0.0, min(1.0, p / 100))
        out.append({
            "label": _pred_label(chave, modo),
            "probability": round(prob, 4),
            "fair_odd": f"{(1 / prob):.2f}" if prob > 0 else "—",
        })
    out.sort(key=lambda o: o["probability"], reverse=True)
    return out


def _lambdas_from_correct_score(scores: dict) -> tuple[float, float]:
    lh = la = total = 0.0
    for placar, pct in (scores or {}).items():
        try:
            h, a = (int(x) for x in placar.split("-"))
            p = float(pct)
        except (ValueError, TypeError):
            continue
        lh += h * p
        la += a * p
        total += p
    if total <= 0:
        return 0.0, 0.0
    return round(lh / total, 2), round(la / total, 2)


def fixture_predictions(payload: list, home_name: str, away_name: str) -> dict | None:
    por_dev = {}
    for p in payload or []:
        dev = (p.get("type") or {}).get("developer_name")
        if dev:
            por_dev[dev] = p.get("predictions") or {}
    if not por_dev:
        return None

    markets = []
    for dev, (nome, categoria) in _PRED_MARKETS.items():
        preds = por_dev.get(dev)
        if not preds:
            continue
        if dev == "CORRECT_SCORE_PROBABILITY":
            outcomes = _pred_outcomes(preds.get("scores") or {})[:8]
        elif dev == "HTFT_PROBABILITY":
            outcomes = _pred_outcomes(preds, "htft")[:6]
        elif dev == "DOUBLE_CHANCE_PROBABILITY":
            outcomes = _pred_outcomes(preds, "dc")
        else:
            outcomes = _pred_outcomes(preds)
        if outcomes:
            markets.append({"id": dev.lower(), "name": nome, "category": categoria, "outcomes": outcomes})

    lh, la = _lambdas_from_correct_score((por_dev.get("CORRECT_SCORE_PROBABILITY") or {}).get("scores") or {})
    return {
        "home_team": home_name,
        "away_team": away_name,
        "matches_used": {"home": 0, "away": 0},  # 0/0 = fonte SportMonks (o painel troca o texto)
        "lambda_home": lh,
        "lambda_away": la,
        "home_strength": {},
        "away_strength": {},
        "markets": markets,
    }


# ── Odds pré-jogo ────────────────────────────────────────────────────────────
def prematch_odds(payload: list) -> dict:
    """
    Agrupa as linhas planas da SportMonks por mercado → casa → seleções.
    `{ markets: [{ id, name, bookmakers: [{ id, name, selections: [{label, value, probability}] }] }] }`
    """
    mercados: dict = {}
    for o in payload or []:
        mkt_id = o.get("market_id")
        mkt = mercados.setdefault(mkt_id, {
            "id": mkt_id,
            "name": o.get("market_description") or (o.get("market") or {}).get("name") or f"Mercado {mkt_id}",
            "bookmakers": {},
        })
        bk_id = o.get("bookmaker_id")
        bk = mkt["bookmakers"].setdefault(bk_id, {
            "id": bk_id,
            "name": (o.get("bookmaker") or {}).get("name") or f"Casa {bk_id}",
            "selections": [],
        })
        bk["selections"].append({
            "label": o.get("label"),
            "value": o.get("value"),
            "probability": o.get("probability"),
            "handicap": o.get("handicap"),
            "total": o.get("total"),
            "updated_at": o.get("latest_bookmaker_update"),
            "suspended": bool(o.get("stopped")),
        })
    return {
        "markets": [
            {**m, "bookmakers": list(m["bookmakers"].values())}
            for m in sorted(mercados.values(), key=lambda m: str(m["name"]))
        ]
    }
