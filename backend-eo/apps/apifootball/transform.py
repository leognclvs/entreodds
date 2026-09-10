"""
Traduz o `response` cru da api-football pros formatos que o frontend já
consome (`TeamStanding`, `MatchListItem`, `TopScorer` de
`frontend-eo/src/types/catalog.ts`) — assim os componentes da tela de
Estatísticas (`StandingsTable`, `MatchesByRound`, `ScorersTable`) não
precisam ser reescritos.

Nada aqui chama a API — recebe o payload já cacheado (ver `client.py`).
"""

import re

# ── Status ────────────────────────────────────────────────────────────────────
_STATUS_MAP = {
    # não começou / adiado / cancelado → "scheduled" (fica fora das agregações de "finished")
    "TBD": "scheduled", "NS": "scheduled", "PST": "scheduled", "CANC": "scheduled",
    "ABD": "scheduled", "AWD": "scheduled", "WO": "scheduled",
    # em andamento
    "1H": "live", "HT": "live", "2H": "live", "ET": "live", "BT": "live",
    "P": "live", "SUSP": "live", "INT": "live", "LIVE": "live",
    # encerrado
    "FT": "finished", "AET": "finished", "PEN": "finished",
}


def _match_status(short: str) -> str:
    return _STATUS_MAP.get(short or "", "scheduled")


# ── Classificação ─────────────────────────────────────────────────────────────
#: palavra na `description` da api-football → cor da faixa na tabela. Bater por
#: substring, minúsculas (as descrições variam: "Promotion - CONMEBOL
#: Libertadores (Group Stage)", "Relegation", "Championship Round"...).
_ZONE_COLORS = [
    ("libertadores", "#10b981"),
    ("champions league", "#10b981"),
    ("promotion", "#10b981"),
    ("sudamericana", "#3b82f6"),
    ("europa league", "#3b82f6"),
    ("conference", "#8b5cf6"),
    ("relegation", "#ef4444"),
    ("playoff", "#f59e0b"),
]


def _zone(description: str | None):
    if not description:
        return None, None
    low = description.lower()
    for palavra, cor in _ZONE_COLORS:
        if palavra in low:
            return cor, description
    return None, description


def _empty_advanced() -> dict:
    """Os campos "avançados" de `TeamStanding` (xg, posse, desarmes...) — a api-football não os traz no endpoint de classificação do plano free, então ficam zerados (o frontend degrada pra 0 sem quebrar)."""
    zeros = [
        "xg", "xga", "shots", "shots_on_target", "possession", "corners", "fouls",
        "yellow_cards", "red_cards", "passes", "pass_accuracy", "big_chances",
        "big_chances_scored", "big_chances_missed", "touches_in_box", "offsides",
        "dribbles", "dribbles_won", "duels_won", "accurate_crosses", "passes_final_third",
        "accurate_passes", "accurate_long_balls", "tackles", "interceptions", "clearances",
        "ball_losses", "fouls_suffered", "saves", "goals_conceded", "goals_prevented",
        "big_saves", "punches",
    ]
    return {k: 0 for k in zeros}


def standings(payload: list) -> list[dict]:
    if not payload:
        return []
    grupos = payload[0].get("league", {}).get("standings", []) or []
    linhas = [row for grupo in grupos for row in grupo]  # achata; ligas de grupo (UCL antiga) viram uma tabela só
    out = []
    for row in linhas:
        alls = row.get("all", {}) or {}
        gols = alls.get("goals", {}) or {}
        cor, desc = _zone(row.get("description"))
        out.append({
            "team_id": str(row.get("team", {}).get("id")) if row.get("team", {}).get("id") is not None else None,
            "team_name": row.get("team", {}).get("name") or "",
            "team_logo": row.get("team", {}).get("logo") or None,
            "played": alls.get("played") or 0,
            "wins": alls.get("win") or 0,
            "draws": alls.get("draw") or 0,
            "losses": alls.get("lose") or 0,
            "goals_for": gols.get("for") or 0,
            "goals_against": gols.get("against") or 0,
            "goal_diff": row.get("goalsDiff") or 0,
            "points": row.get("points") or 0,
            "form": row.get("form") or "",
            "zone_color": cor,
            "zone_description": desc,
            **_empty_advanced(),
        })
    return out


# ── Partidas ─────────────────────────────────────────────────────────────────
_ROUND_NUM = re.compile(r"(\d+)")


def _matchday(round_label: str, ordem_por_round: dict) -> int:
    """
    Extrai o número da rodada de "Regular Season - 12" → 12. Fases de
    mata-mata ("8th Finals", "Final") não têm número — recebem uma posição
    sequencial na ordem em que aparecem nas partidas (`ordem_por_round`).
    """
    m = _ROUND_NUM.search(round_label or "")
    if m:
        return int(m.group(1))
    return ordem_por_round.get(round_label, 1)


def fixtures(payload: list, competition_name: str, season: int) -> list[dict]:
    # ordem de aparição de cada `round` sem número (pra dar um matchday estável a fases de mata-mata)
    ordem_por_round: dict[str, int] = {}
    for item in payload:
        rnd = item.get("league", {}).get("round") or ""
        if not _ROUND_NUM.search(rnd) and rnd not in ordem_por_round:
            ordem_por_round[rnd] = len(ordem_por_round) + 1

    out = []
    for item in payload:
        fx = item.get("fixture", {}) or {}
        teams = item.get("teams", {}) or {}
        gols = item.get("goals", {}) or {}
        rnd = item.get("league", {}).get("round") or ""
        out.append({
            "id": str(fx.get("id")),
            "competition": None,
            "competition_name": competition_name,
            "season": str(season),
            "home_team": str(teams.get("home", {}).get("id")) if teams.get("home", {}).get("id") is not None else None,
            "away_team": str(teams.get("away", {}).get("id")) if teams.get("away", {}).get("id") is not None else None,
            "home_team_name": teams.get("home", {}).get("name") or "",
            "away_team_name": teams.get("away", {}).get("name") or "",
            "home_team_logo": teams.get("home", {}).get("logo") or None,
            "away_team_logo": teams.get("away", {}).get("logo") or None,
            "home_score": gols.get("home") if gols.get("home") is not None else 0,
            "away_score": gols.get("away") if gols.get("away") is not None else 0,
            "date": fx.get("date"),
            "matchday": _matchday(rnd, ordem_por_round),
            "status": _match_status(fx.get("status", {}).get("short")),
            "group_name": rnd if "group" in rnd.lower() else None,
            "round_label": rnd,
            "oddspedia_url": None,
        })
    return out


# ── Artilheiros ──────────────────────────────────────────────────────────────
def top_scorers(payload: list) -> list[dict]:
    out = []
    for item in payload:
        st = (item.get("statistics") or [{}])[0]
        gols = st.get("goals", {}) or {}
        jogos = st.get("games", {}) or {}
        out.append({
            "player_name": item.get("player", {}).get("name") or "",
            "team_name": st.get("team", {}).get("name") or "",
            "goals": gols.get("total") or 0,
            "assists": gols.get("assists") or 0,
            "participacoes": jogos.get("appearences") or 0,
        })
    return out
