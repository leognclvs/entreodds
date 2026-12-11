"""
Traduz o payload cru do Sofascore pros formatos que o frontend já consome
(`TeamStanding`, `MatchListItem`, `MatchDetail`... de `frontend-eo/src/types/
catalog.ts`) — assim os componentes da tela de Estatísticas (`StandingsTable`,
`MatchesByRound`, `MatchStatsPanel`...) não precisam saber de onde o dado
veio (mesma convenção usada quando a fonte era a SportMonks).

Nada aqui chama a API — recebe o payload já cacheado (ver `client.py`).
"""

import re
import unicodedata

from apps.catalog.decreed import walkover_payload
from apps.catalog.visibility import is_postponed_like
from datetime import datetime, timezone as dt_timezone

from .client import player_photo_url, team_logo_url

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
    return {k: 0 for k in _ADVANCED_KEYS}


def _iso(timestamp: int | None) -> str | None:
    """Sofascore usa timestamp Unix (segundos, UTC) — vira ISO com 'Z' (o frontend formata sempre em America/Sao_Paulo)."""
    if not timestamp:
        return None
    return datetime.fromtimestamp(timestamp, tz=dt_timezone.utc).isoformat().replace("+00:00", "Z")


_FINISHED = {"finished"}
_LIVE = {"inprogress"}


def _match_status(status: dict | None) -> str:
    tipo = (status or {}).get("type")
    if tipo in _FINISHED:
        return "finished"
    if tipo in _LIVE:
        return "live"
    return "scheduled"


# ── Classificação ─────────────────────────────────────────────────────────────
_ZONE_COLORS = [
    ("libertadores", "#10b981"),
    ("sudamericana", "#3b82f6"),
    ("sul-americana", "#3b82f6"),
    ("champions league", "#10b981"),
    ("europa league", "#3b82f6"),
    ("conference", "#8b5cf6"),
    ("relegation", "#ef4444"),
    ("rebaixamento", "#ef4444"),
    ("promotion", "#10b981"),
    ("championship round", "#10b981"),
    ("main round", "#10b981"),
    ("next round", "#10b981"),
    ("segunda fase", "#10b981"),
    ("2a fase", "#10b981"),
    ("play-off", "#f59e0b"),
    ("playoff", "#f59e0b"),
]

_ZONE_INDIRECT_COLORS = {
    "#10b981": "#84cc16",  # acesso/classificação: verde → lima
    "#3b82f6": "#93c5fd",  # Europa/Sul-Americana: azul → azul claro
    "#8b5cf6": "#c4b5fd",  # Conference: roxo → lavanda
    "#ef4444": "#f59e0b",  # rebaixamento: vermelho → âmbar
}


def _zone(text: str | None):
    if not text:
        return None, None
    low = "".join(char for char in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(char))
    if low.strip() in {"playoffs", "play-offs", "classificado ao mata-mata"}:
        return "#10b981", text
    indirect = bool(re.search(r"play[\s-]*offs?|qualif|preliminar|repescagem|\bpre[\s-]", low))
    for palavra, cor in _ZONE_COLORS:
        if palavra in low:
            return _ZONE_INDIRECT_COLORS.get(cor, cor) if indirect else cor, text
    return ("#f59e0b" if indirect else None), text


#: Termos de zona da fonte, em português.
_ZONE_TEXT = {"main round": "Classificado à 2ª fase", "relegation": "Rebaixamento", "promotion": "Acesso",
              "championship round": "Classificado à fase seguinte",
              "playoffs": "Classificado ao mata-mata", "play-offs": "Classificado ao mata-mata",
              "promotion playoffs": "Playoff de acesso (disputa a vaga na divisão acima)",
              "relegation playoffs": "Playoff de permanência"}
#: Regra específica por competição e fase (conferida no regulamento): (torneio, fase) -> texto da zona.
_ZONE_OVERRIDES = {(1281, "Segunda fase"): "Acesso à Série B (os líderes dos grupos disputam o título)"}
#: A fonte usa os mesmos rótulos ("Playoffs", "Qualification Playoffs") com sentidos diferentes em cada torneio:
#: (torneio, rótulo da fonte em minúsculas) -> texto da zona.
_UEFA_LEAGUE_PHASE = {"playoffs": "Oitavas de final (classificação direta)",
                      "qualification playoffs": "Playoff do mata-mata (disputa vaga nas oitavas)"}
_ZONE_BY_SOURCE = {
    **{(tid, 'qualification playoffs'): 'Playoff de acesso (fase preliminar)' for tid in (18, 53)},
    (53, 'relegation playoffs'): 'Playoff de permanência (entre clubes da Série B)',
    (382, 'relegation playoffs'): 'Descenso (playoff de rebaixamento)',
    **{(tid, label): text for tid in (7, 679, 17015) for label, text in _UEFA_LEAGUE_PHASE.items()},
    (384, "playoffs"): "Oitavas de final", (384, "copa sudamericana"): "Vai aos playoffs da Sudamericana",
    (480, "playoffs"): "Oitavas de final", (480, "qualification playoffs"): "Playoff das oitavas (contra um 3º da Libertadores)",
}
_ZONE_COLOR_BY_SOURCE = {(tid, 'qualification playoffs'): '#84cc16' for tid in (18, 53)}


def _natural(value: str):
    """'Grupo A2' antes de 'Grupo A10': ordena as partes numéricas como número."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value or "")]


#: Torneios cuja 1ª fase com grupos tem nome oficial próprio (Libertadores e Sudamericana: "Fase de grupos").
_GROUP_STAGE_NAME = {384: "Fase de grupos", 480: "Fase de grupos"}


def _phase_of(name, has_ungrouped: bool) -> str:
    """Fase da tabela: se existe uma tabela sem grupo (pontos corridos) e outras com grupo, os grupos são a 2ª fase."""
    grouped = bool(re.search(r"Group\s", str(name or "")))
    return "Segunda fase" if grouped and has_ungrouped else "Primeira fase"


def _points_penalty(row):
    """Explain explicit source deductions; never change the supplied points."""
    penalties = {}
    for description in row.get('descriptions') or []:
        text = str(description.get('text') or '') if isinstance(description, dict) else ''
        match = re.search(r'\b(\d+)\s+points?\s+deducted\b', text, re.I)
        if match:
            penalties[text.strip().casefold()] = int(match[1])
    deducted = sum(penalties.values())
    if not deducted:
        return 0, None
    note = '1 ponto descontado na classificação.' if deducted == 1 else f'{deducted} pontos descontados na classificação.'
    return -deducted, note


def standings(payload: list) -> list[dict]:
    """`payload` = `standings` cru (uma ou mais tabelas — grupos; achata todas numa lista só, ordenada por posição)."""
    out = []
    grouped = len(payload or []) > 1  # várias tabelas = fase de grupos
    has_ungrouped = any(not re.search(r"Group\s", str(t.get("name") or "")) for t in payload or [])
    for tabela in payload or []:
        group = _group_label(tabela.get("name")) if grouped else None
        phase = _phase_of(tabela.get("name"), has_ungrouped) if grouped else None
        tid_comp = ((tabela.get("tournament") or {}).get("uniqueTournament") or {}).get("id")
        if phase == "Primeira fase" and tid_comp in _GROUP_STAGE_NAME:
            phase = _GROUP_STAGE_NAME[tid_comp]
        for row in tabela.get("rows", []) or []:
            points_adjustment, points_note = _points_penalty(row)
            team = row.get("team") or {}
            raw_zone = (row.get("promotion") or {}).get("text")
            cor, desc = _zone(raw_zone)
            if desc:
                source = str(raw_zone or "").strip().lower()
                desc = _ZONE_OVERRIDES.get((tid_comp, phase)) or _ZONE_BY_SOURCE.get((tid_comp, source)) or _ZONE_TEXT.get(desc.strip().lower(), desc)
                cor = _ZONE_COLOR_BY_SOURCE.get((tid_comp, source), cor)
            gf = row.get("scoresFor") or 0
            ga = row.get("scoresAgainst") or 0
            tid = team.get("id")
            out.append({
                "team_id": str(tid) if tid is not None else None,
                "team_name": team.get("name") or "",
                "team_logo": team_logo_url(tid) if tid else None,
                "played": row.get("matches") or 0,
                "wins": row.get("wins") or 0,
                "draws": row.get("draws") or 0,
                "losses": row.get("losses") or 0,
                "goals_for": gf,
                "goals_against": ga,
                "goal_diff": gf - ga,
                "points": row.get("points") or 0,
                "points_adjustment": points_adjustment,
                "points_note": points_note,
                "form": "",
                "position": row.get("position") or 999,
                "group": group,
                "phase": phase,
                "zone_color": cor,
                "zone_description": desc,
                **_empty_advanced(),
            })
    out.sort(key=lambda r: (r["phase"] != "Primeira fase" if r.get("phase") else False, _natural(r["group"] or ""), r["position"]))
    return out


# ── Partidas ─────────────────────────────────────────────────────────────────
def _source_goals(score: dict):
    """Gols do jogo como a fonte informa, sem validar. Em jogos decididos nos pênaltis a fonte soma a disputa ao `current`
    (ex.: 1 gol + 4 pênaltis = 5; ou 0 gol + 5 pênaltis = 5); aí vale o `display`, ou o tempo normal."""
    current, penalties = score.get("current"), score.get("penalties")
    if penalties is None or current is None:
        return current
    if score.get("display") is not None:
        return score["display"]
    if score.get("normaltime") is not None:
        return score["normaltime"] + (score.get("extra1") or 0) + (score.get("extra2") or 0)
    return max(current - penalties, 0)


def _goals_are_coherent(score: dict, goals) -> bool:
    """Falso se o placar é negativo ou se, num jogo com pênaltis, é menor que o do tempo normal do MESMO bloco."""
    if goals is None or goals < 0:
        return False
    normal = score.get("normaltime")
    return not (score.get("penalties") is not None and normal is not None and goals < normal)


def _normal_time_goals(score: dict):
    """Tempo normal + prorrogação do bloco; `None` se o bloco não traz o tempo normal ou o valor é negativo."""
    if score.get("normaltime") is None:
        return None
    goals = score["normaltime"] + (score.get("extra1") or 0) + (score.get("extra2") or 0)
    return goals if goals >= 0 else None


def regular_goals(score: dict | None):
    """Gols do jogo (tempo normal + prorrogação), sem os pênaltis. Um valor inválido da fonte (negativo, ou menor que o tempo
    normal do próprio bloco num jogo com pênaltis) nunca é devolvido: vale o tempo normal do bloco e, sem ele, `None`."""
    score = score or {}
    goals = _source_goals(score)
    if goals is None or _goals_are_coherent(score, goals):
        return goals
    return _normal_time_goals(score)


def goals_from_incidents(incidents) -> tuple[int, int] | None:
    """Placar (casa, fora) segundo os incidentes da fonte, sem a disputa de pênaltis. Só devolve quando os DOIS sinais concordam:
    o marcador do fim do jogo (período `ET`, se houve prorrogação, senão `FT`) e o marcador do último gol. Incidentes
    incompletos ou contraditórios devolvem `None` (não servem de prova contra o placar)."""
    items = [i for i in incidents or [] if isinstance(i, dict)]

    def pair(item):
        home, away = item.get("homeScore"), item.get("awayScore")
        return (home, away) if isinstance(home, int) and isinstance(away, int) and home >= 0 and away >= 0 else None

    periods = {i.get("text"): pair(i) for i in items if i.get("incidentType") == "period"}
    final = periods.get("ET") or periods.get("FT")
    if final is None:
        return None
    goals = [pair(i) for i in items if i.get("incidentType") == "goal"]
    if any(g is None for g in goals):
        return None
    last = max(goals, key=sum) if goals else (0, 0)
    return final if final == last else None


def resolve_score(home_score: dict | None, away_score: dict | None, incidents=None):
    """Placar a gravar e a ORIGEM dele: (casa, fora, origem). O bloco de placar da fonte vale, salvo se for inválido (negativo,
    ausente, menor que o próprio tempo normal num jogo com pênaltis) ou contrariar incidentes que concordam entre si; nesse caso
    valem os incidentes e, sem eles, o tempo normal do bloco. Sem nenhuma fonte válida devolve (None, None, "sem_placar_valido")."""
    blocks = (home_score or {}, away_score or {})
    informed = tuple(_source_goals(b) for b in blocks)
    coherent = all(_goals_are_coherent(b, g) for b, g in zip(blocks, informed))
    events = goals_from_incidents(incidents)
    if coherent and (events is None or events == informed):
        return (*informed, "placar_da_fonte")
    if events is not None:
        return (*events, "incidentes_da_fonte")
    fallback = tuple(regular_goals(b) for b in blocks)
    if None not in fallback:
        return (*fallback, "tempo_normal_do_bloco")
    return None, None, "sem_placar_valido"


def _event_to_match_item(item: dict) -> dict:
    home = item.get("homeTeam") or {}
    away = item.get("awayTeam") or {}
    hs = regular_goals(item.get("homeScore"))
    as_ = regular_goals(item.get("awayScore"))
    tournament = item.get("tournament") or {}
    hid = home.get("id")
    aid = away.get("id")
    return {
        "id": str(item.get("id")),
        "competition": None,
        "competition_name": _competition_name(tournament),
        "season": (item.get("season") or {}).get("year") or None,
        "home_team": str(hid) if hid is not None else None,
        "away_team": str(aid) if aid is not None else None,
        "home_team_name": home.get("name") or "",
        "away_team_name": away.get("name") or "",
        "home_team_logo": team_logo_url(hid) if hid else None,
        "away_team_logo": team_logo_url(aid) if aid else None,
        "home_score": hs if hs is not None else 0,
        "away_score": as_ if as_ is not None else 0,
        "home_penalties": (item.get("homeScore") or {}).get("penalties"),
        "away_penalties": (item.get("awayScore") or {}).get("penalties"),
        "date": _iso(item.get("startTimestamp")),
        "matchday": (item.get("roundInfo") or {}).get("round") or 0,
        "status": _match_status(item.get("status")),
        "postponed": is_postponed_like((item.get("status") or {}).get("type"), item.get("id")),
        "walkover": walkover_payload(item.get("id")),
        "live_time": live_clock(item),
        "group_name": (item.get("roundInfo") or {}).get("name") or None,
        "round_label": f"Rodada {(item.get('roundInfo') or {}).get('round')}" if (item.get("roundInfo") or {}).get("round") else None,
        "oddspedia_url": None,
        "kickoff_tbc": not item.get("source_coverage", {}).get("official_calendar", {}).get("kickoff_confirmed", True) and (item.get("status") or {}).get("type") != "finished",
    }


def _group_label(name) -> str | None:
    """'Group A' -> 'Grupo A'."""
    if not name:
        return None
    m = re.search(r"Group\s+([A-Za-z0-9]+)", str(name))
    # Sem "Group X" no nome: é a tabela única da primeira fase (ex.: Série C, 20 clubes, antes dos quadrangulares).
    return f"Grupo {m.group(1)}" if m else "Primeira fase"


def stage_label(info: dict | str | None) -> str | None:
    """Nome da fase de uma copa em português (a partir de `roundInfo.name` ou da descrição da chave)."""
    name = (info.get("name") if isinstance(info, dict) else info) or ""
    low = name.strip().lower()
    if not low:
        return None
    fixed = {"final": "Final", "semifinals": "Semifinais", "semifinal": "Semifinal", "quarterfinals": "Quartas de final",
             "quarterfinal": "Quartas de final", "round of 16": "Oitavas de final", "round of 32": "16-avos de final",
             "round of 64": "32-avos de final", "round of 128": "64-avos de final", "3rd place": "Disputa do 3º lugar",
             "match for 3rd place": "Disputa do 3º lugar", "play-offs": "Playoffs", "playoffs": "Playoffs",
             "knockout round play-offs": "Playoffs", "knockout phase play-offs": "Playoffs", "league phase": "Fase de liga",
             "preliminary round": "Fase preliminar", "preliminary": "Fase preliminar",
             "playoff round": "Playoff de qualificação", "play-off round": "Playoff de qualificação"}
    if low in fixed:
        return fixed[low]
    if m := re.fullmatch(r"1/(\d+)", low):  # "1/8" = oitavas; "1/4" = quartas; "1/2" = semifinais
        return {"2": "Semifinais", "4": "Quartas de final", "8": "Oitavas de final", "16": "16-avos de final", "32": "32-avos de final"}.get(m.group(1), name)
    if m := re.fullmatch(r"round (\d+)", low):
        return f"{m.group(1)}ª fase"
    if m := re.fullmatch(r"(?:qualification|qualifying) round (\d+)", low):
        return f"Qualificação {m.group(1)}"
    if m := re.fullmatch(r"(\d+)(?:st|nd|rd|th) round(?: proper)?", low):
        return f"{m.group(1)}ª fase"
    return name


def _competition_name(tournament: dict) -> str:
    """Nome de exibição do campeonato: o definido em COMPETITION_NAME_OVERRIDES, senão o da fonte."""
    from django.conf import settings
    tid = (tournament.get("uniqueTournament") or {}).get("id")
    return getattr(settings, "COMPETITION_NAME_OVERRIDES", {}).get(tid) or tournament.get("name") or ""


def is_cross_division(name) -> bool:
    """'Relegation/Promotion Playoffs': confronto entre o 16º de uma divisão e o 3º da de baixo.
    O site o mostra só na divisão de BAIXO (é o playoff de acesso dela), nunca na de cima."""
    return bool(re.search(r"relegation\s*/\s*promotion|promotion\s*/\s*relegation", str(name or ""), re.I))


def playoff_kind(tournament_name) -> str | None:
    """'Promotion playoffs' -> 'Playoffs de acesso'; 'Relegation play-offs' -> 'Playoffs de rebaixamento'."""
    low = str(tournament_name or "").lower()
    # "Relegation/Promotion Playoffs": confronto entre o 16º desta divisão e o 3º da de baixo; o site o trata como o acesso à esta divisão.
    if re.search(r"relegation\s*/\s*promotion|promotion\s*/\s*relegation", low):
        return "Playoffs de acesso"
    if re.search(r"promotion\s+play-?offs?", low):
        return "Playoffs de acesso"
    if re.search(r"relegation\s+play-?offs?", low):
        return "Playoffs de rebaixamento"
    return None


def _group_of(raw) -> str | None:
    match = re.search(r"Group\s+([A-Za-z0-9]+)", (raw.get("tournament") or {}).get("name") or "")
    return f"Grupo {match.group(1)}" if match else None


def _mark_legs(items: list[dict]) -> None:
    """Confrontos de ida e volta (mesmo par de times na mesma fase): marca `leg` e `tie_start` para a lista agrupá-los."""
    ties: dict = {}
    for item in items:
        if item.get("stage") and not item.get("group") and item.get("home_team") and item.get("away_team"):
            key = (item["matchday"], frozenset((item["home_team"], item["away_team"])))
            ties.setdefault(key, []).append(item)
    for games in ties.values():
        if len(games) < 2:
            continue
        games.sort(key=lambda g: g["date"] or "")
        for position, game in enumerate(games):
            game["leg"] = "Ida" if position == 0 else "Volta" if position == len(games) - 1 else f"Jogo {position + 1}"
            game["tie_start"] = games[0]["date"]


def fixtures(payload: list) -> list[dict]:
    raws = payload or []
    items = [_event_to_match_item(item) for item in raws]
    slugged = [bool((e.get("roundInfo") or {}).get("slug")) for e in raws]
    # Tabela única seguida de grupos (ex.: Série C): os grupos são a 2ª fase e reaproveitam os números das rodadas.
    mixed = any(_group_of(e) for e in raws) and any(not _group_of(e) and not sl for e, sl in zip(raws, slugged))
    if not any(slugged) and not mixed and not any(_group_of(e) for e in raws):
        return items

    def phase(raw, sl):
        if sl:
            return playoff_kind((raw.get("tournament") or {}).get("name"))
        return "Segunda fase" if mixed and _group_of(raw) else "Primeira fase"

    # A mesma "rodada" numérica pode ser fases diferentes (ex.: "Round 5" e "Oitavas"). Cada fase vira um passo,
    # na ordem do primeiro jogo, com o nome em português.
    first = {}
    for raw, sl in zip(raws, slugged):
        info = raw.get("roundInfo") or {}
        key = (phase(raw, sl), info.get("round"), info.get("slug") or "")
        first[key] = min(first.get(key, 10**12), raw.get("startTimestamp") or 10**12)
    # Fases de pontos corridos/grupos em ordem de rodada (um jogo adiado não troca a ordem); as eliminatórias, pela data.
    rank = {None: 2, "Playoffs de acesso": 2, "Playoffs de rebaixamento": 2, "Playoffs de acesso e rebaixamento": 2, "Primeira fase": 0, "Segunda fase": 1}
    order = {key: i + 1 for i, key in enumerate(sorted(first, key=lambda k: (rank[k[0]], (k[1] or 0) if rank[k[0]] < 2 else first[k])))}
    for raw, item, sl in zip(raws, items, slugged):
        info = raw.get("roundInfo") or {}
        ph = phase(raw, sl)
        item["matchday"] = order[(ph, info.get("round"), info.get("slug") or "")]
        group = _group_of(raw)
        if sl:
            label = stage_label(info)
            if ph:  # repescagem de acesso (ex.: Série D): "Playoffs de acesso · Final"
                label = f"{ph} · {label}" if label else ph
            item["round_label"] = label or item["round_label"]
            item["stage"] = label
        elif group or mixed:
            number = info.get("round")
            item["round_label"] = f"{ph} · Rodada {number}" if number else ph
            item["stage"] = ph
        else:
            item["round_label"] = stage_label(info) or item["round_label"]
            item["stage"] = stage_label(info)
        item["group"] = group
        unique_id = ((raw.get("tournament") or {}).get("uniqueTournament") or {}).get("id")
        if unique_id in _GROUP_STAGE_NAME and item.get("stage") == "Primeira fase":
            item["round_label"] = (item["round_label"] or "").replace("Primeira fase", _GROUP_STAGE_NAME[unique_id], 1)
            item["stage"] = _GROUP_STAGE_NAME[unique_id]
        # Playoffs de acesso da Série D (REC 2026, art. 21): decididos por pontos nos dois jogos; empate em pontos ->
        # saldo de gols -> melhor posição na classificação final ("vantagem do empate"), que também decide em casa.
        if ph == "Playoffs de acesso" and re.search(r"Serie D", (raw.get("tournament") or {}).get("name") or "", re.I):
            item["tie_rule"] = "pontos_campanha"
    _mark_legs(items)
    return items


_TREE_TITLES = [(r"Relegation\s*/\s*Promotion|Promotion\s*/\s*Relegation", "Playoffs de acesso"),
                (r"Promotion\s+play-?offs?", "Playoffs de acesso"), (r"Relegation\s+play-?offs?", "Playoffs de rebaixamento"),
                (r"Qualification", "Qualificação"), (r"Play-?offs?\s+Round", "Playoff de qualificação"),
                (r"Knockout", "Mata-mata"), (r"Play-?offs?", "Playoffs")]


def _tree_title(name: str) -> str:
    for pattern, title in _TREE_TITLES:
        if re.search(pattern, name or "", re.I):
            return title
    return name or "Chave"


def _tree(tree: dict, events: dict | None = None) -> dict:
    rounds = []
    source_blocks = {part.get("sourceBlockId") for rnd in tree["rounds"] for block in rnd.get("blocks") or []
                     for part in block.get("participants") or [] if part.get("sourceBlockId") is not None}
    for rnd in sorted(tree["rounds"], key=lambda r: r.get("order") or 0):
        blocks = []
        for block in sorted(rnd.get("blocks") or [], key=lambda b: b.get("order") or 0):
            # A fonte inclui blocos de espaçamento; vagas futuras com origem ou jogos continuam na chave.
            has_participant = any((p.get("team") or {}).get("id") is not None or (p.get("team") or {}).get("name")
                                  or p.get("sourceBlockId") is not None for p in block.get("participants") or [])
            if (not has_participant and not block.get("events") and not block.get("seriesStartDateTimestamp")
                    and block.get("homeTeamScore") is None and block.get("awayTeamScore") is None
                    and not block.get("finished") and not block.get("eventInProgress")
                    and (block.get("blockId") or block.get("id")) not in source_blocks):
                continue
            participants = []
            for part in sorted(block.get("participants") or [], key=lambda p: p.get("order") or 0):
                team = part.get("team") or {}
                tid = team.get("id")
                participants.append({
                    "team_id": str(tid) if tid is not None else None, "name": team.get("name") or "",
                    "logo": team_logo_url(tid) if tid else None, "winner": bool(part.get("winner")),
                    "source_block_id": part.get("sourceBlockId"),
                })
            home, home_pens = _score_with_penalties(block.get("homeTeamScore"))
            away, away_pens = _score_with_penalties(block.get("awayTeamScore"))
            if events and block.get("finished") and not any(p["winner"] for p in participants) and len(participants) == 2:
                home, away, home_pens, away_pens = _decide_by_penalties(block, participants, events, home, away, home_pens, away_pens)
            blocks.append({
                "id": block.get("blockId") or block.get("id"), "order": block.get("order") or 0,
                "finished": bool(block.get("finished")), "in_progress": bool(block.get("eventInProgress")),
                "legs": block.get("matchesInRound") or 1,
                "aggregate": {"home": home, "away": away, "home_penalties": home_pens, "away_penalties": away_pens} if home is not None and away is not None else None,
                "participants": participants, "events": [str(e) for e in block.get("events") or []],
                "starts_at": _iso(block.get("seriesStartDateTimestamp")),
            })
        rounds.append({"id": rnd.get("id"), "order": rnd.get("order") or 0, "type": rnd.get("type"),
                       "name": stage_label(rnd.get("description")) or rnd.get("description") or "", "blocks": blocks})
    return {"name": tree.get("name") or "", "title": _tree_title(tree.get("name") or ""), "rounds": rounds,
            "cross_division": is_cross_division(tree.get("name"))}


def bracket(payload: list, events: dict | None = None) -> dict | None:
    """Chaves de mata-mata (`cupTrees` cru) no formato do site: fases com confrontos, agregado e quem avançou.
    `rounds` é a primeira chave (compatível com o que já existia); `trees` traz todas (ex.: mata-mata e playoffs de acesso)."""
    trees = [_tree(t, events) for t in payload or [] if t.get("rounds")]
    if not trees:
        return None
    # Uma única chave chamada "Playoffs" é a decisão do título (ex.: a final da Série C); ao lado de um mata-mata,
    # "Playoffs" é uma repescagem. Playoffs de acesso/rebaixamento ganham menu próprio no site (`kind`).
    raw = [t["title"] for t in trees]
    for tree in trees:
        others = [t for t in raw if t != "Playoffs"]
        if tree["title"] == "Playoffs" and others and all(t in ("Playoffs de rebaixamento", "Playoffs de acesso") for t in others) and "Playoffs de acesso" not in others:
            # Ao lado só de um playoff de rebaixamento, "Playoffs" é o mata-mata do título (ex.: Paranaense), não uma repescagem de acesso.
            tree["title"] = "Final" if len(tree["rounds"]) == 1 else "Mata-mata"
        elif tree["title"] == "Playoffs" and len(trees) > 1:
            tree["title"] = "Playoffs de acesso"
        elif tree["title"] == "Playoffs":
            tree["title"] = "Final" if len(tree["rounds"]) == 1 else "Mata-mata"
        tree["kind"] = "playoffs" if tree["title"].startswith("Playoffs") else "chave"
    return {"name": trees[0]["name"], "rounds": trees[0]["rounds"], "trees": trees}


def _decide_by_penalties(block, participants, events, home, away, home_pens, away_pens):
    """O chaveamento nem sempre marca o vencedor de um confronto empatado no agregado (ex.: final decidida nos pênaltis).
    Quando os jogos mostram a disputa, marca quem venceu e completa os pênaltis do agregado. Muda `participants` no lugar."""
    games = sorted((events[int(e)] for e in block.get("events") or [] if int(e) in events and (events[int(e)].get("status") or {}).get("type") == "finished"),
                   key=lambda e: e.get("startTimestamp") or 0)
    if not games:
        return home, away, home_pens, away_pens
    last = games[-1]
    pens = {str((last.get(side + "Team") or {}).get("id")): (last.get(side + "Score") or {}).get("penalties") for side in ("home", "away")}
    first, second = (pens.get(p["team_id"]) for p in participants)
    if first is None or second is None or first == second:
        return home, away, home_pens, away_pens
    participants[0]["winner"], participants[1]["winner"] = first > second, second > first
    if home is None and away is None:  # sem agregado vindo da chave: soma os jogos
        totals = {p["team_id"]: 0 for p in participants}
        for game in games:
            for side in ("home", "away"):
                team, goals = str((game.get(side + "Team") or {}).get("id")), regular_goals(game.get(side + "Score"))
                if team in totals and goals is not None:
                    totals[team] += goals
        home, away = (totals[p["team_id"]] for p in participants)
    return home, away, first, second


def _score_with_penalties(value):
    """O chaveamento manda o agregado como número ou como texto "2 (3)" = 2 gols e 3 nos pênaltis. Devolve (gols, pênaltis)."""
    match = re.fullmatch(r"\s*(\d+)\s*(?:\((\d+)\))?\s*", str(value)) if value is not None else None
    return (int(match[1]), int(match[2]) if match[2] is not None else None) if match else (None, None)


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def live_clock(item, now=None):
    """Use the provider period clock; kickoff alone cannot account for halftime."""
    status = item.get("status") or {}
    if status.get("type") != "inprogress":
        return None
    if now is None and item.get('_live_confirmed_at'):
        from django.utils.dateparse import parse_datetime
        stamp = parse_datetime(item['_live_confirmed_at'])
        if stamp:
            now = stamp.timestamp()
    code = status.get("code")
    description = str(status.get("description") or "").lower()
    if code == 31 or description in {"halftime", "half time", "interval", "intervalo"}:
        return "INT"
    if code == 50 or "penalt" in description or "pênalti" in description:
        return "PÊN"
    if code in {32, 33} or "break" in description:
        return "PAUSA"
    clock = item.get("time") or {}
    minute = None
    start = clock.get("currentPeriodStartTimestamp")
    initial = clock.get("initial")
    if isinstance(start, (int, float)) and not isinstance(start, bool):
        current = now if now is not None else datetime.now(dt_timezone.utc).timestamp()
        offsets = {6: 0, 7: 2700, 41: 5400, 42: 6300}
        initial = initial if isinstance(initial, (int, float)) else offsets.get(code)
        elapsed = current - start
        if initial is not None and 0 <= elapsed < 7200:
            minute = int((initial + elapsed) // 60)
    if minute is None:
        explicit = item.get("minute", clock.get("played"))
        if isinstance(explicit, (int, float)) and 0 <= explicit <= 180:
            minute = int(explicit)
    if minute is None:
        return "AO VIVO"
    boundary = {6: 45, 7: 90, 41: 105, 42: 120}.get(code)
    return f"{boundary}+{minute - boundary}′" if boundary is not None and minute > boundary else f"{minute}′"


#: Sem confirmação da fonte há mais que isso, o placar ao vivo é mostrado como parado (o coletor relê a lista a cada 15 a 30 s).
LIVE_STALE_SECONDS = 120


def live_matches(payload: list, allowed_tournament_ids: set | None = None) -> list[dict]:
    out = []
    for item in payload or []:
        if (item.get("status") or {}).get("type") != "inprogress":
            continue
        tid = ((item.get("tournament") or {}).get("uniqueTournament") or {}).get("id")
        if allowed_tournament_ids is not None and tid not in allowed_tournament_ids:
            continue
        row = _event_to_match_item(item)
        row["status"] = "live"
        from django.utils.dateparse import parse_datetime
        stamp = parse_datetime(item['_live_confirmed_at']) if item.get('_live_confirmed_at') else None
        row["live_time"] = live_clock(item, now=stamp.timestamp() if stamp else None)
        row["live_confirmed_at"] = item.get('_live_confirmed_at')
        row["live_stale"] = bool(stamp) and (datetime.now(dt_timezone.utc) - stamp).total_seconds() > LIVE_STALE_SECONDS
        out.append(row)
    return out


# ── Artilheiros ──────────────────────────────────────────────────────────────
def top_scorers(payload: dict) -> list[dict]:
    """`payload` = `topPlayers` cru — combina o ranking de gols com as assistências do mesmo jogador (rankings separados no Sofascore)."""
    gols = payload.get("goals", []) or []
    assist_por_jogador = {row["player"]["id"]: (row.get("statistics") or {}).get("assists") for row in payload.get("assists", []) or [] if (row.get('player') or {}).get('id')}
    out = []
    for row in gols:
        pl = row.get("player") or {}
        st = row.get("statistics") or {}
        out.append({
            "player_name": pl.get("name") or "",
            "player_id": pl.get("id"),
            "photo": player_photo_url(pl["id"]) if pl.get("id") else None,
            "team_name": (row.get("team") or {}).get("name") or "",
            "team_id": (row.get("team") or {}).get("id"),
            "team_logo": team_logo_url(row['team']['id']) if (row.get('team') or {}).get('id') else None,
            "goals": st.get("goals", 0) or 0,
            "assists": st.get("assists") if st.get("assists") is not None else assist_por_jogador.get(pl.get("id")),
            "participacoes": st.get("appearances"),
        })
    return out[:40]


# ── Detalhe de partida ────────────────────────────────────────────────────────
#: `key` do item de estatística do Sofascore (estável entre idiomas — o
#: `name` vem localizado, por isso NÃO usamos ele pra casar) → campo de
#: `TeamStanding`/`MatchStatsComparison`. Cobre os 3 grupos que a API
#: devolve (Match overview / Shots / Attack / Passes / Duels / Defending /
#: Goalkeeping) — sem isso, boa parte da tela de estatísticas ficava zerada.
_STAT_KEY_MAP = {
    "ballPossession": "possession",
    "totalShotsOnGoal": "shots",
    "shotsOnGoal": "shots_on_target",
    "cornerKicks": "corners",
    "fouls": "fouls",
    "offsides": "offsides",
    "yellowCards": "yellow_cards",
    "redCards": "red_cards",
    "goalkeeperSaves": "saves",
    "passes": "passes",
    "expectedGoals": "xg",
    "bigChanceCreated": "big_chances",
    "bigChanceScored": "big_chances_scored",
    "bigChanceMissed": "big_chances_missed",
    "touchesInOppBox": "touches_in_box",
    "accurateCross": "accurate_crosses",
    "accuratePasses": "accurate_passes",
    "accurateLongBalls": "accurate_long_balls",
    "finalThirdEntries": "passes_final_third",
    "fouledFinalThird": "fouls_suffered",
    "dispossessed": "ball_losses",
    "totalTackle": "tackles",
    "interceptionWon": "interceptions",
    "totalClearance": "clearances",
    "diveSaves": "big_saves",
    "punches": "punches",
    "goalsPrevented": "goals_prevented",
}


def _extrair_stats_grupo(grupos: list, lado: str) -> dict:
    """`lado` = "home" ou "away" — lê todos os itens de todos os grupos (Match overview/Shots/Attack/...) num dict só, por campo NOSSO (já mapeado via `_STAT_KEY_MAP`)."""
    out: dict[str, float] = {}
    chave_valor = "homeValue" if lado == "home" else "awayValue"
    chave_bruta = "home" if lado == "home" else "away"
    chave_total = "homeTotal" if lado == "home" else "awayTotal"
    for grupo in grupos or []:
        for item in grupo.get("statisticsItems", []) or []:
            key = item.get("key")
            if key == "dribblesPercentage":
                # "5/13 (38%)" — homeValue=acertados, homeTotal=tentados.
                out["dribbles_won"] = _pct_or_num(item.get(chave_valor))
                out["dribbles"] = _pct_or_num(item.get(chave_total))
                continue
            if key == "duelWonPercent":
                # Sofascore só dá o % (não uma contagem) — guarda o % mesmo, melhor que zero.
                out["duels_won"] = _pct_or_num(item.get(chave_valor))
                continue
            campo = _STAT_KEY_MAP.get(key)
            if not campo or campo in out:  # primeira ocorrência vence (ex.: "Total shots" aparece em 2 grupos, mesmo valor)
                continue
            out[campo] = _pct_or_num(item.get(chave_valor, item.get(chave_bruta)))
    # Precisão de passe: o Sofascore não expõe isso como item próprio — deriva de accurate_passes/passes.
    if out.get("passes"):
        out["pass_accuracy"] = round(100 * out.get("accurate_passes", 0) / out["passes"], 1)
    return out


def _pct_or_num(value) -> float:
    if isinstance(value, str):
        value = value.replace("%", "").strip()
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _team_stat_block(name, tid, goals_for, goals_against) -> dict:
    base = _empty_advanced()
    base.update({
        "team_id": str(tid) if tid else None, "team_name": name or "", "played": 1,
        "wins": 0, "draws": 0, "losses": 0,
        "goals_for": goals_for, "goals_against": goals_against,
        "goal_diff": goals_for - goals_against, "points": 0, "form": "",
        "zone_color": None, "zone_description": None,
    })
    return base


def match_bundle(event: dict, statistics: list, lineups: dict, incidents: list) -> dict:
    if not event:
        return {"match": None, "stats": None, "lineups": [], "events": []}

    home = event.get("homeTeam") or {}
    away = event.get("awayTeam") or {}
    hid, aid = home.get("id"), away.get("id")
    hs = regular_goals(event.get("homeScore")) or 0
    as_ = regular_goals(event.get("awayScore")) or 0
    venue = event.get("venue") or {}
    tournament = event.get("tournament") or {}

    match = {
        "id": str(event.get("id")),
        "competition": None,
        "competition_name": _competition_name(tournament),
        "season": (event.get("season") or {}).get("year") or None,
        "group_name": None,
        "home_team": str(hid) if hid is not None else None,
        "away_team": str(aid) if aid is not None else None,
        "home_team_name": home.get("name") or "",
        "away_team_name": away.get("name") or "",
        "home_team_logo": team_logo_url(hid) if hid else None,
        "away_team_logo": team_logo_url(aid) if aid else None,
        "home_score": hs,
        "away_score": as_,
        "home_penalties": (event.get("homeScore") or {}).get("penalties"),
        "away_penalties": (event.get("awayScore") or {}).get("penalties"),
        "date": _iso(event.get("startTimestamp")),
        "matchday": (event.get("roundInfo") or {}).get("round") or 0,
        "status": _match_status(event.get("status")),
        "postponed": is_postponed_like((event.get("status") or {}).get("type"), event.get("id")),
        "walkover": walkover_payload(event.get("id")),
        "home_formation": (lineups.get("home") or {}).get("formation"),
        "away_formation": (lineups.get("away") or {}).get("formation"),
        "referee_name": (event.get("referee") or {}).get("name"),
        "venue_name": venue.get("name"),
        "venue_city": (venue.get("city") or {}).get("name"),
        "home_coach": None,
        "away_coach": None,
        "odds_home": None,
        "odds_draw": None,
        "odds_away": None,
    }

    stats = None
    grupos_all = next((s.get("groups") or [] for s in statistics or [] if s.get("period") == "ALL"), None)
    if grupos_all is None and statistics:
        grupos_all = statistics[0].get("groups") or []
    if grupos_all:
        h = _team_stat_block(home.get("name"), hid, hs, as_)
        a = _team_stat_block(away.get("name"), aid, as_, hs)
        h.update(_extrair_stats_grupo(grupos_all, "home"))
        a.update(_extrair_stats_grupo(grupos_all, "away"))
        # xG SOFRIDO de um lado = xG do OUTRO lado (é a mesma partida — o
        # Sofascore não expõe "xGA" como item próprio por time).
        h["xga"], a["xga"] = a.get("xg", 0), h.get("xg", 0)
        stats = {"home": h, "away": a}

    lineup_rows = []
    for lado, tid in (("home", hid), ("away", aid)):
        bloco = lineups.get(lado) or {}
        nome_time = home.get("name") if lado == "home" else away.get("name")
        for jog in bloco.get("players", []) or []:
            pl = jog.get("player") or {}
            st = jog.get("statistics") or {}
            lineup_rows.append({
                "id": f"{event.get('id')}-{pl.get('id')}",
                "match": str(event.get("id")),
                "player": str(pl.get("id")) if pl.get("id") is not None else None,
                "player_name": pl.get("name") or "",
                "position": jog.get("position") or pl.get("position") or "",
                "jersey_number": jog.get("jerseyNumber"),
                "team": lado,
                "team_name": nome_time or "",
                "is_starter": not jog.get("substitute", False),
                "is_captain": bool(jog.get("captain")),
                "minutes_played": st.get("minutesPlayed", 0) or 0,
                "rating": float(st.get("rating") or 0),
                "goals": st.get("goals", 0) or 0,
                "assists": st.get("goalAssist", 0) or 0,
                "shots": st.get("totalShots", 0) or 0,
                "shots_on_target": st.get("onTargetScoringAttempt", 0) or 0,
                "xg": float(st.get("expectedGoals") or 0),
                "xa": float(st.get("expectedAssists") or 0),
                "key_passes": st.get("keyPass", 0) or 0,
                "passes": st.get("totalPass", 0) or 0,
                "pass_accuracy": (
                    round(100 * st.get("accuratePass", 0) / st["totalPass"], 1)
                    if st.get("totalPass") else 0
                ),
                "dribbles": st.get("totalContest", 0) or 0,
                "dribbles_won": st.get("wonContest", 0) or 0,
                "duels_won": (st.get("duelWon", 0) or 0) + (st.get("aerialWon", 0) or 0),
                "big_chances": 0, "big_chances_scored": 0, "big_chances_missed": 0,
                "touches_in_box": 0, "offsides": st.get("offsideGiven", 0) or 0,
                "saves": st.get("saves", 0) or 0, "goals_conceded": st.get("goalsConceded", 0) or 0,
                "goals_prevented": 0, "big_saves": 0,
                "tackles": st.get("totalTackle", 0) or 0, "interceptions": st.get("interceptionWon", 0) or 0,
                "clearances": st.get("totalClearance", 0) or 0,
                "yellow_cards": st.get("yellowCards", 0) or 0, "red_cards": st.get("redCards", 0) or 0,
            })

    events = []
    for inc in incidents or []:
        tipo = inc.get("incidentType")
        if tipo == "goal":
            e_tipo = "own_goal" if inc.get("incidentClass") == "own" else "goal"
        elif tipo == "card":
            e_tipo = "red_card" if inc.get("incidentClass") == "red" else "yellow_card"
        elif tipo == "substitution":
            e_tipo = "substitution"
        else:
            continue
        jogador = inc.get("player") or inc.get("playerIn") or {}
        events.append({
            "id": str(inc.get("id")),
            "match": str(event.get("id")),
            "type": e_tipo,
            "minute": (inc.get("time") or 0) + (inc.get("addedTime") or 0),
            "team": "home" if inc.get("isHome") else "away",
            "player_name": jogador.get("name") or inc.get("playerName") or "",
            "player": str(jogador.get("id")) if jogador.get("id") is not None else None,
            "assist_player_name": (inc.get("playerOut") or {}).get("name"),
            "description": inc.get("reason"),
        })

    return {"match": match, "stats": stats, "lineups": lineup_rows, "events": events}


def head_to_head(payload: list, home_id, away_id, home_name: str, away_name: str) -> dict:
    pontos = {home_name: 0, away_name: 0}
    saldo = {home_name: 0, away_name: 0}
    gols = {home_name: 0, away_name: 0}
    partidas = []
    for item in payload or []:
        row = _event_to_match_item(item)
        partidas.append(row)
        h_id_ev = (item.get("homeTeam") or {}).get("id")
        a_id_ev = (item.get("awayTeam") or {}).get("id")
        decision = row.get('walkover')
        hs, as_ = (decision['home_score'], decision['away_score']) if decision else (row['home_score'], row['away_score'])
        for pid, gf, ga in ((h_id_ev, hs, as_), (a_id_ev, as_, hs)):
            nome = home_name if pid == home_id else away_name if pid == away_id else None
            if nome is None:
                continue
            gols[nome] += gf
            saldo[nome] += gf - ga
            pontos[nome] += 3 if gf > ga else 1 if gf == ga else 0
    partidas.sort(key=lambda m: m["date"] or "", reverse=True)
    return {"retrospecto": {"pontos": pontos, "saldo": saldo, "gols": gols}, "partidas": partidas}


# ── Time ──────────────────────────────────────────────────────────────────────
def team_bundle(t: dict, players: list, recentes: list, proximas: list) -> dict:
    if not t:
        return {"team": None, "matches": [], "squad": [], "season_stats": []}
    tid = t.get("id")
    team = {
        "id": str(tid),
        "name": t.get("name") or "",
        "short_name": t.get("shortName") or "",
        "country": (t.get("country") or {}).get("name") or "",
        "logo": team_logo_url(tid) if tid else None,
        "history": "",
        "founded_year": None,
        "stadium": (t.get("venue") or {}).get("stadium", {}).get("name") if isinstance(t.get("venue"), dict) else "",
        "colors": (t.get("teamColors") or {}).get("primary") or "",
    }
    squad = []
    for sq in players or []:
        pl = sq.get("player") or {}
        pid = pl.get("id")
        squad.append({
            "id": str(pid) if pid is not None else None,
            "name": pl.get("name") or "",
            "team": str(tid),
            "position": pl.get("position") or "",
            "nationality": (pl.get("country") or {}).get("name") or "",
            "age": None,
            "number": pl.get("jerseyNumber"),
            "photo": player_photo_url(pid) if pid else None,
        })
    passadas = sorted((_event_to_match_item(m) for m in recentes or []), key=lambda m: m["date"] or "", reverse=True)
    futuras = sorted((_event_to_match_item(m) for m in proximas or []), key=lambda m: m["date"] or "")
    return {"team": team, "matches": passadas + futuras, "squad": squad, "season_stats": []}


# ── Jogador ───────────────────────────────────────────────────────────────────
def player_bundle(p: dict) -> dict:
    if not p:
        return {"player": None, "stats": None}
    pid = p.get("id")
    team = p.get("team") or {}
    player = {
        "id": str(pid),
        "name": p.get("name") or "",
        "team": str(team.get("id")) if team.get("id") is not None else None,
        "position": p.get("position") or "",
        "nationality": (p.get("country") or {}).get("name") or "",
        "age": _age(p.get("dateOfBirthTimestamp")),
        "number": p.get("jerseyNumber"),
        "photo": player_photo_url(pid) if pid else None,
    }
    zero = {k: 0 for k in [
        "matches_played", "minutes_played", "goals", "assists", "shots", "shots_on_target",
        "xg", "xa", "big_chances", "big_chances_scored", "big_chances_missed", "touches_in_box",
        "offsides", "key_passes", "passes", "accurate_passes", "pass_accuracy", "accurate_crosses",
        "accurate_long_balls", "passes_final_third", "dribbles", "dribbles_won", "duels_won",
        "duels_won_pct", "aerial_duels_won_pct", "tackles", "interceptions", "clearances",
        "ball_losses", "fouls_committed", "fouls_suffered", "saves", "goals_conceded",
        "goals_prevented", "big_saves", "punches", "yellow_cards", "red_cards", "rating",
    ]}
    geral = {**zero, "competition_name": "", "season_name": "Carreira"}
    stats = {"geral": geral, "por_competicao": [], "partidas_recentes": []}
    return {"player": player, "stats": stats}


def _age(ts: int | None):
    if not ts:
        return None
    try:
        nascimento = datetime.fromtimestamp(ts, tz=dt_timezone.utc)
        hoje = datetime.now(dt_timezone.utc)
        return hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))
    except (ValueError, OSError):
        return None
