"""Normaliza os filtros do Construtor de Consultas vindos de query params (GET) ou de um dict de request body (POST) para o formato que `dataset.build_filtered_queryset` espera — mesmas chaves nos dois casos, só a origem dos dados muda."""

from __future__ import annotations

_FILTER_KEYS = [
    "competition", "season_name", "matchday_min", "matchday_max", "group_name",
    "team", "venue_side", "opponent", "date_start", "date_end",
    "referee_name", "venue_name", "venue_city", "coach",
    "min_odds_home", "max_odds_home", "min_odds_draw", "max_odds_draw", "min_odds_away", "max_odds_away",
    "last_n_games",
]


def extract_filters(source) -> dict:
    """`source` é `request.query_params` (GET) ou `request.data` (POST) — ambos suportam `.get(key)`."""
    return {k: v for k in _FILTER_KEYS if (v := source.get(k)) not in (None, "")}
