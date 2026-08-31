"""
Comparador de times/técnicos/jogadores — tradução de
`src/services/analyticsComparator.ts` e `src/services/analyticsPlayers.ts`.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.catalog.models import Match, PlayerMatchStat

from .dataset import MetricField
from .stats_engine import DescriptiveStats, compute_descriptive_stats

# ─── Perfil de time/técnico ──────────────────────────────────────────────────


@dataclass
class EntityProfile:
    label: str
    matches_played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    avg_goals_for: float = 0.0
    avg_goals_against: float = 0.0
    avg_possession: float | None = None
    avg_shots: float | None = None
    avg_shots_on_target: float | None = None
    avg_corners: float | None = None
    avg_cards: float | None = None
    avg_xg: float | None = None
    btts_percent: float = 0.0
    clean_sheet_percent: float = 0.0


def _avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _build_profile(label: str, matches: list[Match], side_of) -> EntityProfile:
    relevant = [(m, side_of(m)) for m in matches]
    relevant = [(m, side) for m, side in relevant if side is not None]
    if not relevant:
        return EntityProfile(label=label)

    wins = draws = losses = 0
    goals_for = goals_against = 0
    btts = clean_sheets = 0
    possession, shots, shots_on_target, corners, xg = [], [], [], [], []
    cards = []

    for m, side in relevant:
        gf, ga = (m.home_score, m.away_score) if side == "home" else (m.away_score, m.home_score)
        goals_for += gf
        goals_against += ga
        if gf > ga:
            wins += 1
        elif gf == ga:
            draws += 1
        else:
            losses += 1
        if m.home_score > 0 and m.away_score > 0:
            btts += 1
        if ga == 0:
            clean_sheets += 1

        if side == "home":
            p, s, sot, c, x = m.home_possession, m.home_shots, m.home_shots_on_target, m.home_corners, m.home_xg
            yc, rc = m.home_yellow_cards, m.home_red_cards
        else:
            p, s, sot, c, x = m.away_possession, m.away_shots, m.away_shots_on_target, m.away_corners, m.away_xg
            yc, rc = m.away_yellow_cards, m.away_red_cards

        if p is not None:
            possession.append(float(p))
        if s is not None:
            shots.append(s)
        if sot is not None:
            shots_on_target.append(sot)
        if c is not None:
            corners.append(c)
        if x is not None:
            xg.append(float(x))
        cards.append((yc or 0) + (rc or 0))

    n = len(relevant)
    return EntityProfile(
        label=label,
        matches_played=n,
        wins=wins, draws=draws, losses=losses,
        goals_for=goals_for, goals_against=goals_against,
        avg_goals_for=goals_for / n, avg_goals_against=goals_against / n,
        avg_possession=_avg(possession), avg_shots=_avg(shots), avg_shots_on_target=_avg(shots_on_target),
        avg_corners=_avg(corners), avg_cards=_avg(cards), avg_xg=_avg(xg),
        btts_percent=btts / n * 100, clean_sheet_percent=clean_sheets / n * 100,
    )


def build_team_profile(matches: list[Match], team_name: str) -> EntityProfile:
    def side_of(m: Match) -> str | None:
        if m.home_team_name == team_name:
            return "home"
        if m.away_team_name == team_name:
            return "away"
        return None

    return _build_profile(team_name, matches, side_of)


def build_coach_profile(matches: list[Match], coach_name: str) -> EntityProfile:
    def side_of(m: Match) -> str | None:
        if m.home_coach == coach_name:
            return "home"
        if m.away_coach == coach_name:
            return "away"
        return None

    return _build_profile(coach_name, matches, side_of)


RADAR_CAPS = {"avg_goals_for": 4, "avg_possession": 100, "avg_shots": 25, "avg_shots_on_target": 10, "avg_corners": 12, "avg_xg": 3}
RADAR_LABELS = {"avg_goals_for": "Gols/jogo", "avg_possession": "Posse (%)", "avg_shots": "Finalizações", "avg_shots_on_target": "No alvo", "avg_corners": "Escanteios", "avg_xg": "xG/jogo"}


def _clamp(v: float | None, cap: float) -> float:
    if v is None:
        return 0.0
    return min(100.0, (v / cap) * 100)


def build_comparison_radar(a: EntityProfile, b: EntityProfile) -> list[dict]:
    return [
        {"metric": RADAR_LABELS[key], "a": _clamp(getattr(a, key), cap), "b": _clamp(getattr(b, key), cap)}
        for key, cap in RADAR_CAPS.items()
    ]


# ─── Comparação agregada por dimensão (temporada/competição/árbitro) ────────


def compare_aggregate_entities(rows: list[dict], dimension: str, entity_a: str, entity_b: str, field: MetricField) -> list[dict]:
    key_field = {"season": "season__name", "competition": "competition_name", "referee": "referee_name"}[dimension]

    def stats_for(entity: str) -> DescriptiveStats:
        valores = [v for r in rows if r.get(key_field) == entity and (v := field.get(r)) is not None]
        return compute_descriptive_stats(valores)

    return [{"label": entity_a, "stats": stats_for(entity_a)}, {"label": entity_b, "stats": stats_for(entity_b)}]


# ─── Perfil de jogador ────────────────────────────────────────────────────────


@dataclass
class PlayerProfile:
    label: str
    team_name: str | None = None
    matches_played: int = 0
    goals: int = 0
    assists: int = 0
    avg_rating: float | None = None
    avg_shots: float = 0.0
    avg_shots_on_target: float = 0.0
    avg_xg: float = 0.0
    avg_xa: float = 0.0
    avg_key_passes: float = 0.0
    avg_passes: float = 0.0
    avg_tackles: float = 0.0
    avg_interceptions: float = 0.0
    avg_minutes: float = 0.0


def build_player_profile(player_name: str) -> PlayerProfile:
    rows = list(
        PlayerMatchStat.objects.filter(player_name=player_name, match__status="finished")
        .select_related("match")
        .order_by("match__date")
    )
    if not rows:
        return PlayerProfile(label=player_name)

    n = len(rows)
    ratings = [float(r.rating) for r in rows if r.rating and float(r.rating) > 0]
    return PlayerProfile(
        label=player_name,
        team_name=rows[-1].team_name or None,
        matches_played=n,
        goals=sum(r.goals for r in rows),
        assists=sum(r.assists for r in rows),
        avg_rating=_avg(ratings),
        avg_shots=sum(r.shots for r in rows) / n,
        avg_shots_on_target=sum(r.shots_on_target for r in rows) / n,
        avg_xg=sum(float(r.xg) for r in rows) / n,
        avg_xa=sum(float(r.xa) for r in rows) / n,
        avg_key_passes=sum(r.key_passes for r in rows) / n,
        avg_passes=sum(r.passes for r in rows) / n,
        avg_tackles=sum(r.tackles for r in rows) / n,
        avg_interceptions=sum(r.interceptions for r in rows) / n,
        avg_minutes=sum(r.minutes_played for r in rows) / n,
    )


PLAYER_RADAR_CAPS = {"avg_rating": 10, "avg_shots": 5, "avg_xg": 1, "avg_xa": 0.6, "avg_key_passes": 4, "avg_tackles": 5}
PLAYER_RADAR_LABELS = {"avg_rating": "Nota média", "avg_shots": "Finalizações", "avg_xg": "xG/jogo", "avg_xa": "xA/jogo", "avg_key_passes": "Passes-chave", "avg_tackles": "Desarmes"}


def build_player_comparison_radar(a: PlayerProfile, b: PlayerProfile) -> list[dict]:
    return [
        {"metric": PLAYER_RADAR_LABELS[key], "a": _clamp(getattr(a, key), cap), "b": _clamp(getattr(b, key), cap)}
        for key, cap in PLAYER_RADAR_CAPS.items()
    ]
