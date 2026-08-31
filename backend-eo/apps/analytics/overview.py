"""
KPIs e gráficos da aba "Visão Geral" da Central de Análises — tradução das
funções de dashboard de `src/services/analyticsService.ts` (`computeOverviewKpis`,
`matchesByCompetition`, `matchesBySeason`, `computeAverages`, `bttsPercent`,
`overPercentages`, `cleanSheetsPercent`, `scoreDistribution`,
`goalsByMinuteBucket`).
"""

from __future__ import annotations

from collections import Counter

from apps.catalog.models import MatchEvent, Player, Team

MINUTE_BUCKETS = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"]


def _minute_bucket(minute: int) -> str:
    if minute <= 15:
        return "0-15"
    if minute <= 30:
        return "16-30"
    if minute <= 45:
        return "31-45"
    if minute <= 60:
        return "46-60"
    if minute <= 75:
        return "61-75"
    if minute <= 90:
        return "76-90"
    return "90+"


def _count_by(rows: list[dict], key: str) -> list[dict]:
    contagem = Counter(row.get(key) or "—" for row in rows)
    return [{"label": k, "value": v} for k, v in sorted(contagem.items(), key=lambda kv: kv[1], reverse=True)]


def compute_overview(rows: list[dict]) -> dict:
    n = len(rows)
    total_matches = n

    competitions = len({r["competition_name"] for r in rows if r.get("competition_name")})
    seasons = len({r["season_id"] for r in rows if r.get("season_id")})

    created_ats = sorted(r["created_at"] for r in rows if r.get("created_at"))
    last_sync = created_ats[-1].isoformat() if created_ats else None
    if len(created_ats) >= 2:
        gaps_horas = [
            (created_ats[i] - created_ats[i - 1]).total_seconds() / 3600
            for i in range(1, len(created_ats))
        ]
        avg_sync_gap_hours = sum(gaps_horas) / len(gaps_horas)
    else:
        avg_sync_gap_hours = 0.0

    from apps.catalog.models import PlayerMatchStat

    kpis = {
        "total_matches": total_matches,
        "competitions": competitions,
        "seasons": seasons,
        "teams": Team.objects.count(),
        "players": Player.objects.count(),
        "events": MatchEvent.objects.filter(match__status="finished").count(),
        "player_stats": PlayerMatchStat.objects.filter(match__status="finished").count(),
        "last_sync": last_sync,
        "avg_sync_gap_hours": round(avg_sync_gap_hours, 2),
    }

    matches_by_competition = _count_by(rows, "competition_name")
    matches_by_season = _count_by(rows, "season__name")

    def avg(values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    denom = n or 1
    averages = [
        {"label": "Gols/partida", "value": round(sum((r["home_score"] or 0) + (r["away_score"] or 0) for r in rows) / denom, 2)},
        {"label": "Escanteios/partida", "value": round(sum((r.get("home_corners") or 0) + (r.get("away_corners") or 0) for r in rows) / denom, 2)},
        {"label": "Cartões/partida", "value": round(sum((r.get("home_yellow_cards") or 0) + (r.get("away_yellow_cards") or 0) + (r.get("home_red_cards") or 0) + (r.get("away_red_cards") or 0) for r in rows) / denom, 2)},
        {"label": "Finalizações/partida", "value": round(sum((r.get("home_shots") or 0) + (r.get("away_shots") or 0) for r in rows) / denom, 2)},
        {"label": "xG/partida", "value": round(sum(float(r.get("home_xg") or 0) + float(r.get("away_xg") or 0) for r in rows) / denom, 2)},
        {"label": "Posse média (%)", "value": round(sum(float(r.get("home_possession") or 0) + float(r.get("away_possession") or 0) for r in rows) / (2 * denom), 2)},
    ]

    btts_percent = round(sum(1 for r in rows if (r["home_score"] or 0) > 0 and (r["away_score"] or 0) > 0) / denom * 100, 1)
    clean_sheets_percent = round(sum(1 for r in rows if (r["home_score"] or 0) == 0 or (r["away_score"] or 0) == 0) / denom * 100, 1)

    over_percentages = [
        {"label": f"Over {limiar}", "value": round(sum(1 for r in rows if (r["home_score"] or 0) + (r["away_score"] or 0) > limiar) / denom * 100, 1)}
        for limiar in (0.5, 1.5, 2.5, 3.5)
    ]

    placares = Counter(f"{r['home_score']}-{r['away_score']}" for r in rows)
    score_distribution = [{"label": k, "value": v} for k, v in sorted(placares.items(), key=lambda kv: kv[1], reverse=True)[:12]]

    match_ids = [r["id"] for r in rows]
    id_to_matchday = {r["id"]: r for r in rows}
    goal_events = MatchEvent.objects.filter(match_id__in=match_ids, type__in=["goal", "own_goal"]).values("match_id", "minute", "type")
    buckets = Counter()
    for e in goal_events:
        if e["type"] != "goal" or e["match_id"] not in id_to_matchday:
            continue
        buckets[_minute_bucket(e["minute"])] += 1
    goals_by_minute_bucket = [{"label": b, "value": buckets.get(b, 0)} for b in MINUTE_BUCKETS]

    return {
        "kpis": kpis,
        "matches_by_competition": matches_by_competition,
        "matches_by_season": matches_by_season,
        "averages": averages,
        "btts_percent": btts_percent,
        "clean_sheets_percent": clean_sheets_percent,
        "over_percentages": over_percentages,
        "score_distribution": score_distribution,
        "goals_by_minute_bucket": goals_by_minute_bucket,
    }
