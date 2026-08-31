"""
Catálogo de métricas, filtros e agrupamento da Central de Análises —
tradução de `src/services/analyticsService.ts` (seções "Construtor de
Métricas"/"Construtor de Consultas"/"Opções de filtro") do projeto
original.

Diferença deliberada de arquitetura: o original carregava TODAS as partidas
finalizadas em memória no navegador e filtrava/agregava em JavaScript puro
(decisão explícita lá: evitar SQL dinâmico a partir de filtro de usuário).
Aqui, com um backend Django de verdade, o filtro vira uma queryset (mais
rápido, não trafega milhares de partidas pro cliente) — só a extração de
métrica e a agregação estatística continuam em Python, sobre `.values(...)`
já filtrado no banco. O resultado observável (quais partidas entram, quais
médias saem) é o mesmo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from django.db.models import Q, QuerySet

from apps.catalog.models import Match

from .stats_engine import DescriptiveStats, compute_descriptive_stats

# ─── Construtor de Métricas ──────────────────────────────────────────────────


def _col(key: str) -> Callable[[dict], float | None]:
    """Lê uma coluna direta de `Match` — `None` se o valor no banco for `None`."""

    def getter(row: dict) -> float | None:
        v = row.get(key)
        return float(v) if v is not None else None

    return getter


def _col_sum(key_home: str, key_away: str) -> Callable[[dict], float | None]:
    def getter(row: dict) -> float | None:
        h, a = row.get(key_home), row.get(key_away)
        if h is None and a is None:
            return None
        return float(h or 0) + float(a or 0)

    return getter


def _col_diff(key_home: str, key_away: str) -> Callable[[dict], float | None]:
    def getter(row: dict) -> float | None:
        h, a = row.get(key_home), row.get(key_away)
        if h is None or a is None:
            return None
        return float(h) - float(a)

    return getter


def _stat(key: str) -> Callable[[dict], float | None]:
    """Lê um campo do JSONField `stats_total` — `None` se ausente (nunca 0, pra não enviesar médias)."""

    def getter(row: dict) -> float | None:
        blob = row.get("stats_total") or {}
        v = blob.get(key)
        return float(v) if v is not None else None

    return getter


def _stat_sum(key_home: str, key_away: str) -> Callable[[dict], float | None]:
    def getter(row: dict) -> float | None:
        blob = row.get("stats_total") or {}
        h, a = blob.get(key_home), blob.get(key_away)
        if h is None and a is None:
            return None
        return float(h or 0) + float(a or 0)

    return getter


@dataclass
class MetricField:
    key: str
    label: str
    category: str
    get: Callable[[dict], float | None]


METRIC_FIELDS: list[MetricField] = [
    # ── Gols ──
    MetricField("home_score", "Gols (casa)", "Gols", _col("home_score")),
    MetricField("away_score", "Gols (fora)", "Gols", _col("away_score")),
    MetricField("goals_total", "Total de gols", "Gols", _col_sum("home_score", "away_score")),
    MetricField("goals_diff", "Saldo de gols (casa − fora)", "Gols", _col_diff("home_score", "away_score")),
    MetricField("xg_home", "xG (casa)", "Gols", _col("home_xg")),
    MetricField("xg_away", "xG (fora)", "Gols", _col("away_xg")),
    MetricField("xg_total", "xG total", "Gols", _col_sum("home_xg", "away_xg")),
    MetricField("xg_diff", "Diferença de xG", "Gols", _col_diff("home_xg", "away_xg")),
    # ── Finalizações ──
    MetricField("shots_total", "Finalizações totais", "Finalizações", _col_sum("home_shots", "away_shots")),
    MetricField("shots_on_target_total", "Finalizações no alvo (total)", "Finalizações", _col_sum("home_shots_on_target", "away_shots_on_target")),
    MetricField("shots_off_target_total", "Finalizações para fora (total)", "Finalizações", _stat_sum("shots_off_target_home", "shots_off_target_away")),
    MetricField("shots_inside_box_total", "Finalizações na área (total)", "Finalizações", _stat_sum("shots_inside_box_home", "shots_inside_box_away")),
    MetricField("shots_outside_box_total", "Finalizações fora da área (total)", "Finalizações", _stat_sum("shots_outside_box_home", "shots_outside_box_away")),
    MetricField("big_chances_total", "Grandes chances (total)", "Finalizações", _stat_sum("big_chances_home", "big_chances_away")),
    MetricField("big_chances_missed_total", "Grandes chances perdidas (total)", "Finalizações", _stat_sum("big_chances_missed_home", "big_chances_missed_away")),
    # ── Ataque ──
    MetricField("corners_total", "Escanteios (total)", "Ataque", _col_sum("home_corners", "away_corners")),
    MetricField("offsides_total", "Impedimentos (total)", "Ataque", _stat_sum("offsides_home", "offsides_away")),
    MetricField("touches_in_box_total", "Toques na área (total)", "Ataque", _stat_sum("touches_in_box_home", "touches_in_box_away")),
    MetricField("dribbles_total", "Dribles (total)", "Ataque", _stat_sum("dribbles_home", "dribbles_away")),
    # ── Passes ──
    MetricField("passes_total", "Passes (total)", "Passes", _col_sum("home_passes", "away_passes")),
    MetricField("pass_accuracy_home", "Precisão de passe (casa)", "Passes", _col("home_pass_accuracy")),
    MetricField("pass_accuracy_away", "Precisão de passe (fora)", "Passes", _col("away_pass_accuracy")),
    MetricField("long_balls_total", "Bolas longas (total)", "Passes", _stat_sum("long_balls_home", "long_balls_away")),
    MetricField("crosses_total", "Cruzamentos (total)", "Passes", _stat_sum("crosses_home", "crosses_away")),
    # ── Duelos ──
    MetricField("duels_total", "Duelos (total)", "Duelos", _stat_sum("duels_home", "duels_away")),
    MetricField("aerial_duels_total", "Duelos aéreos (total)", "Duelos", _stat_sum("aerial_duels_home", "aerial_duels_away")),
    MetricField("ball_losses_total", "Perdas de bola (total)", "Duelos", _stat_sum("ball_losses_home", "ball_losses_away")),
    # ── Defesa ──
    MetricField("tackles_total", "Desarmes (total)", "Defesa", _stat_sum("tackles_home", "tackles_away")),
    MetricField("interceptions_total", "Interceptações (total)", "Defesa", _stat_sum("interceptions_home", "interceptions_away")),
    MetricField("clearances_total", "Cortes (total)", "Defesa", _stat_sum("clearances_home", "clearances_away")),
    # ── Goleiro ──
    MetricField("gk_saves_total", "Defesas do goleiro (total)", "Goleiro", _stat_sum("gk_saves_home", "gk_saves_away")),
    MetricField("big_saves_total", "Grandes defesas (total)", "Goleiro", _stat_sum("big_saves_home", "big_saves_away")),
    MetricField("goals_prevented_total", "Gols evitados (total)", "Goleiro", _stat_sum("goals_prevented_home", "goals_prevented_away")),
    # ── Disciplina ──
    MetricField("yellow_cards_total", "Cartões amarelos (total)", "Disciplina", _col_sum("home_yellow_cards", "away_yellow_cards")),
    MetricField("red_cards_total", "Cartões vermelhos (total)", "Disciplina", _col_sum("home_red_cards", "away_red_cards")),
    MetricField(
        "cards_total", "Cartões (total, amarelo+vermelho)", "Disciplina",
        lambda row: (row.get("home_yellow_cards") or 0) + (row.get("away_yellow_cards") or 0)
        + (row.get("home_red_cards") or 0) + (row.get("away_red_cards") or 0),
    ),
    MetricField("fouls_total", "Faltas (total)", "Disciplina", _col_sum("home_fouls", "away_fouls")),
    # ── Odds ──
    MetricField("odds_home", "Odd casa", "Odds", _col("odds_home")),
    MetricField("odds_draw", "Odd empate", "Odds", _col("odds_draw")),
    MetricField("odds_away", "Odd fora", "Odds", _col("odds_away")),
    MetricField("possession_home", "Posse de bola (casa)", "Odds", _col("home_possession")),
    MetricField("possession_away", "Posse de bola (fora)", "Odds", _col("away_possession")),
]

METRIC_FIELDS_BY_KEY: dict[str, MetricField] = {f.key: f for f in METRIC_FIELDS}


# ─── Dimensões de agrupamento ────────────────────────────────────────────────

GROUP_DIMENSIONS = ["none", "competition", "season", "referee", "venue", "city", "homeCoach", "awayCoach"]


def group_key_of(dimension: str, row: dict) -> str | None:
    if dimension == "competition":
        return row.get("competition_name") or None
    if dimension == "season":
        return row.get("season__name") or None
    if dimension == "referee":
        return row.get("referee_name") or None
    if dimension == "venue":
        return row.get("venue_name") or None
    if dimension == "city":
        return row.get("venue_city") or None
    if dimension == "homeCoach":
        return row.get("home_coach") or None
    if dimension == "awayCoach":
        return row.get("away_coach") or None
    return None


# ─── Filtros (Construtor de Consultas) ───────────────────────────────────────

#: Campos trazidos do banco por toda consulta — cobre as colunas usadas pelos MetricFields
#: acima, pelos GROUP_DIMENSIONS e pelos padrões/comparador (ver patterns.py/comparator.py).
BASE_VALUES_FIELDS = [
    "id", "competition_name", "season__name", "season_id", "matchday", "group_name",
    "home_team_name", "away_team_name", "home_score", "away_score",
    "date", "referee_name", "venue_name", "venue_city", "home_coach", "away_coach",
    "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target",
    "home_corners", "away_corners", "home_fouls", "away_fouls",
    "home_yellow_cards", "away_yellow_cards", "home_red_cards", "away_red_cards",
    "home_passes", "away_passes", "home_pass_accuracy", "away_pass_accuracy",
    "home_xg", "away_xg", "home_possession", "away_possession",
    "odds_home", "odds_draw", "odds_away", "stats_total", "created_at",
]


def build_filtered_queryset(params: dict) -> QuerySet:
    """
    Monta a queryset de `Match` finalizadas a partir dos mesmos filtros de
    `applyQueryFilters` do original — só que como filtro SQL, não iteração em
    memória. `params` são os query params já normalizados (strings), lidos
    diretamente da request pela view.
    """
    qs = Match.objects.filter(status="finished").select_related("season")

    if v := params.get("competition"):
        qs = qs.filter(competition_name=v)
    if v := params.get("season_name"):
        qs = qs.filter(season__name=v)
    if v := params.get("matchday_min"):
        qs = qs.filter(matchday__gte=int(v))
    if v := params.get("matchday_max"):
        qs = qs.filter(matchday__lte=int(v))
    if v := params.get("group_name"):
        qs = qs.filter(group_name=v)

    team = params.get("team")
    venue_side = params.get("venue_side")  # 'mandante' | 'visitante'
    if team:
        if venue_side == "mandante":
            qs = qs.filter(home_team_name=team)
        elif venue_side == "visitante":
            qs = qs.filter(away_team_name=team)
        else:
            qs = qs.filter(Q(home_team_name=team) | Q(away_team_name=team))

    if v := params.get("opponent"):
        qs = qs.filter(Q(home_team_name=v) | Q(away_team_name=v))

    if v := params.get("date_start"):
        qs = qs.filter(date__gte=v)
    if v := params.get("date_end"):
        qs = qs.filter(date__lte=v)

    if v := params.get("referee_name"):
        qs = qs.filter(referee_name=v)
    if v := params.get("venue_name"):
        qs = qs.filter(venue_name=v)
    if v := params.get("venue_city"):
        qs = qs.filter(venue_city=v)
    if v := params.get("coach"):
        qs = qs.filter(Q(home_coach=v) | Q(away_coach=v))

    if v := params.get("min_odds_home"):
        qs = qs.filter(odds_home__gte=v)
    if v := params.get("max_odds_home"):
        qs = qs.filter(odds_home__lte=v)
    if v := params.get("min_odds_draw"):
        qs = qs.filter(odds_draw__gte=v)
    if v := params.get("max_odds_draw"):
        qs = qs.filter(odds_draw__lte=v)
    if v := params.get("min_odds_away"):
        qs = qs.filter(odds_away__gte=v)
    if v := params.get("max_odds_away"):
        qs = qs.filter(odds_away__lte=v)

    qs = qs.order_by("-date")
    if v := params.get("last_n_games"):
        qs = qs[: int(v)]

    return qs


def fetch_rows(params: dict) -> list[dict]:
    qs = build_filtered_queryset(params)
    return list(qs.values(*BASE_VALUES_FIELDS))


# ─── Agregação agrupada (Construtor de Consultas) ────────────────────────────


@dataclass
class GroupedMetricRow:
    group: str
    stats: DescriptiveStats


def compute_grouped_metric(rows: list[dict], field: MetricField, dimension: str) -> list[GroupedMetricRow]:
    if dimension == "none":
        valores = [v for r in rows if (v := field.get(r)) is not None]
        return [GroupedMetricRow("Todas as partidas filtradas", compute_descriptive_stats(valores))]

    por_grupo: dict[str, list[float]] = {}
    for r in rows:
        chave = group_key_of(dimension, r)
        valor = field.get(r)
        if chave is None or valor is None:
            continue
        por_grupo.setdefault(chave, []).append(valor)

    linhas = [GroupedMetricRow(chave, compute_descriptive_stats(valores)) for chave, valores in por_grupo.items()]
    linhas.sort(key=lambda linha: linha.stats.count, reverse=True)
    return linhas


# ─── Opções de filtro ─────────────────────────────────────────────────────────


def compute_filter_options() -> dict:
    qs = Match.objects.filter(status="finished")
    competitions = sorted(v for v in qs.values_list("competition_name", flat=True).distinct() if v)
    season_names = sorted(v for v in qs.values_list("season__name", flat=True).distinct() if v)
    group_names = sorted(v for v in qs.values_list("group_name", flat=True).distinct() if v)
    referees = sorted(v for v in qs.values_list("referee_name", flat=True).distinct() if v)
    venues = sorted(v for v in qs.values_list("venue_name", flat=True).distinct() if v)
    cities = sorted(v for v in qs.values_list("venue_city", flat=True).distinct() if v)
    home_teams = set(qs.values_list("home_team_name", flat=True))
    away_teams = set(qs.values_list("away_team_name", flat=True))
    teams = sorted((home_teams | away_teams) - {"", None})
    home_coaches = set(qs.values_list("home_coach", flat=True))
    away_coaches = set(qs.values_list("away_coach", flat=True))
    coaches = sorted((home_coaches | away_coaches) - {"", None})
    return {
        "competitions": competitions, "season_names": season_names, "group_names": group_names,
        "teams": teams, "referees": referees, "venues": venues, "cities": cities, "coaches": coaches,
    }
