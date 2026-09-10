"""
Persistência do ÚNICO dado de domínio da integração SportMonks:
`PlayerFixtureStat` (stats de jogador por partida, com contexto da partida).

`store_fixture_player_stats` recebe o payload cru de UMA fixture (o mesmo que
a tela de partida já baixa) e faz upsert de uma linha por jogador escalado.
Não faz nenhuma chamada à API.
"""

from datetime import timezone as dt_timezone

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import PlayerFixtureStat
from .transform import _participants, _score


def _aware(iso: str | None):
    dt = parse_datetime((iso or "").replace(" ", "T")) if iso else None
    if dt and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt

_LINEUP_STAT_MAP = {
    "minutes-played": ("minutes_played", int),
    "goals": ("goals", int),
    "assists": ("assists", int),
    "shots-total": ("shots", int),
    "shots-on-target": ("shots_on_target", int),
    "yellowcards": ("yellow_cards", int),
    "rating": ("rating", float),
    "expected-goals": ("xg", float),
    "expected-assists": ("xa", float),
}


def store_fixture_player_stats(fx: dict) -> int:
    """Upsert das linhas jogador×partida a partir do payload de uma fixture. Devolve quantas linhas gravou."""
    lineups = fx.get("lineups") or []
    if not fx or not lineups:
        return 0

    home, away = _participants(fx)
    hid = (home or {}).get("id")
    aid = (away or {}).get("id")
    contexto = {
        "date": _aware(fx.get("starting_at")),
        "competition_name": (fx.get("league") or {}).get("name") or "",
        "home_team_name": (home or {}).get("name") or "",
        "away_team_name": (away or {}).get("name") or "",
        "home_score": _score(fx.get("scores", []), hid) or 0,
        "away_score": _score(fx.get("scores", []), aid) or 0,
    }

    fixture_id = fx.get("id")
    gravadas = 0
    for lu in lineups:
        pid = lu.get("player_id")
        if not pid:
            continue
        det = {(x.get("type") or {}).get("code"): (x.get("data") or {}).get("value")
               for x in lu.get("details", []) or []}
        valores = {"is_home": lu.get("team_id") == hid, **contexto}
        for code, (campo, cast) in _LINEUP_STAT_MAP.items():
            if det.get(code) is not None:
                try:
                    valores[campo] = cast(det[code])
                except (TypeError, ValueError):
                    pass
        PlayerFixtureStat.objects.update_or_create(
            player_id=pid, fixture_id=fixture_id, defaults=valores
        )
        gravadas += 1
    return gravadas
