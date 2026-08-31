"""
Descoberta de padrões — tradução de `src/services/analyticsPatterns.ts`.
Cada função recebe `rows` (a mesma lista de dicts já filtrada pelo
Construtor de Consultas, ver `dataset.fetch_rows`) e devolve um
`PatternResult`. Limiares mínimos de amostra são os mesmos hardcoded do
original (ver comentário de cada função).
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.catalog.models import MatchEvent

MIN_GAMES_TEAM = 5
MIN_GAMES_REF = 5
MIN_GAMES_VENUE = 3
MIN_GAMES_COMPETITION = 10
TOP_N = 10


@dataclass
class PatternRow:
    label: str
    value: str
    sub: str | None = None


@dataclass
class PatternResult:
    key: str
    title: str
    description: str
    rows: list[PatternRow]


def _pct(v: float) -> str:
    return f"{v:.1f}%"


def _num(v: float) -> str:
    return f"{v:.2f}"


def late_goal_scorers(rows: list[dict]) -> PatternResult:
    """Times com maior % de gols marcados após o minuto 75 — mínimo 8 gols marcados no período."""
    match_ids = [r["id"] for r in rows]
    teams_by_match = {r["id"]: (r["home_team_name"], r["away_team_name"]) for r in rows}

    total: dict[str, int] = {}
    late: dict[str, int] = {}
    for e in MatchEvent.objects.filter(match_id__in=match_ids, type="goal").values("match_id", "minute", "team"):
        home, away = teams_by_match[e["match_id"]]
        team = home if e["team"] == "home" else away
        total[team] = total.get(team, 0) + 1
        if e["minute"] > 75:
            late[team] = late.get(team, 0) + 1

    linhas = [
        (team, late.get(team, 0) / total[team])
        for team in total if total[team] >= 8
    ]
    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="late_goal_scorers", title="Artilheiros de gol tardio",
        description="Times com maior proporção de gols marcados depois dos 75 minutos.",
        rows=[PatternRow(team, _pct(share * 100), f"{late.get(team, 0)} de {total[team]} gols após os 75'") for team, share in linhas[:TOP_N]],
    )


def high_card_referees(rows: list[dict]) -> PatternResult:
    """Árbitros com mais cartões (amarelo+vermelho, dos dois times) por partida — mínimo 5 partidas apitadas."""
    por_arbitro: dict[str, list[int]] = {}
    for r in rows:
        ref = r.get("referee_name")
        if not ref:
            continue
        cartoes = (r.get("home_yellow_cards") or 0) + (r.get("away_yellow_cards") or 0) + (r.get("home_red_cards") or 0) + (r.get("away_red_cards") or 0)
        por_arbitro.setdefault(ref, []).append(cartoes)

    linhas = [(ref, sum(vs) / len(vs), len(vs)) for ref, vs in por_arbitro.items() if len(vs) >= MIN_GAMES_REF]
    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="high_card_referees", title="Árbitros mais rigorosos",
        description="Árbitros com mais cartões por partida apitada.",
        rows=[PatternRow(ref, f"{_num(avg)} cartões/jogo", f"{count} partidas apitadas") for ref, avg, count in linhas[:TOP_N]],
    )


def high_scoring_venues(rows: list[dict]) -> PatternResult:
    """Estádios com mais gols por jogo — mínimo 3 partidas no local."""
    por_local: dict[str, list[int]] = {}
    for r in rows:
        venue = r.get("venue_name")
        if not venue:
            continue
        por_local.setdefault(venue, []).append((r["home_score"] or 0) + (r["away_score"] or 0))

    linhas = [(v, sum(gs) / len(gs), len(gs)) for v, gs in por_local.items() if len(gs) >= MIN_GAMES_VENUE]
    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="high_scoring_venues", title="Estádios mais goleadores",
        description="Locais com maior média de gols por partida.",
        rows=[PatternRow(v, f"{_num(avg)} gols/jogo", f"{count} partidas") for v, avg, count in linhas[:TOP_N]],
    )


def home_xg_advantage(rows: list[dict]) -> PatternResult:
    """Times com maior vantagem de xG jogando em casa — mínimo 5 jogos como mandante com xG disponível."""
    por_time: dict[str, list[float]] = {}
    for r in rows:
        hx, ax = r.get("home_xg"), r.get("away_xg")
        if hx is None or ax is None:
            continue
        por_time.setdefault(r["home_team_name"], []).append(float(hx) - float(ax))

    linhas = [(t, sum(vs) / len(vs), len(vs)) for t, vs in por_time.items() if len(vs) >= MIN_GAMES_TEAM]
    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="home_xg_advantage", title="Vantagem de xG como mandante",
        description="Times com maior diferença de xG a favor jogando em casa.",
        rows=[PatternRow(t, f"{'+' if avg >= 0 else ''}{_num(avg)} xG", f"como mandante, {count} jogos") for t, avg, count in linhas[:TOP_N]],
    )


def longest_clean_sheet_streaks(rows: list[dict]) -> PatternResult:
    """Maior sequência de jogos consecutivos sem sofrer gol — mínimo 5 jogos totais."""
    por_time: dict[str, list[tuple[str, int]]] = {}
    for r in rows:
        por_time.setdefault(r["home_team_name"], []).append((r["date"], r["away_score"] or 0))
        por_time.setdefault(r["away_team_name"], []).append((r["date"], r["home_score"] or 0))

    linhas = []
    for team, jogos in por_time.items():
        if len(jogos) < MIN_GAMES_TEAM:
            continue
        jogos.sort(key=lambda x: x[0])
        atual = melhor = 0
        for _, sofridos in jogos:
            if sofridos == 0:
                atual += 1
                melhor = max(melhor, atual)
            else:
                atual = 0
        if melhor > 0:
            linhas.append((team, melhor))

    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="longest_clean_sheet_streaks", title="Maiores sequências sem sofrer gol",
        description="Maior sequência de jogos consecutivos sem sofrer gol, no período filtrado.",
        rows=[PatternRow(t, f"{n} jogo{'s' if n != 1 else ''} sem sofrer gol") for t, n in linhas[:TOP_N]],
    )


def biggest_upsets(rows: list[dict]) -> PatternResult:
    """Zebras: o lado com odd maior (menos favorito) venceu — diferença de odds > 0.5, exclui empates."""
    linhas = []
    for r in rows:
        oh, oa = r.get("odds_home"), r.get("odds_away")
        hs, as_ = r["home_score"] or 0, r["away_score"] or 0
        if oh is None or oa is None or hs == as_:
            continue
        oh, oa = float(oh), float(oa)
        home_won = hs > as_
        underdog_was_home = oh > oa
        underdog_won = (home_won and underdog_was_home) or (not home_won and not underdog_was_home)
        odds_gap = (oh - oa) if underdog_was_home else (oa - oh)
        if underdog_won and odds_gap > 0.5:
            linhas.append((r, odds_gap, oh, oa))

    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="biggest_upsets", title="Maiores zebras",
        description="Vitórias do time menos favorito pelas odds, ordenadas pela diferença de odds pré-jogo.",
        rows=[
            PatternRow(
                f"{r['home_team_name']} {r['home_score']}-{r['away_score']} {r['away_team_name']}",
                f"odds {_num(oh)} / {_num(oa)}",
                r["date"].strftime("%d/%m/%Y") if hasattr(r["date"], "strftime") else str(r["date"]),
            )
            for r, _gap, oh, oa in linhas[:TOP_N]
        ],
    )


def btts_heavy_competitions(rows: list[dict]) -> PatternResult:
    """Campeonatos com maior % de partidas com ambos os times marcando — mínimo 10 partidas."""
    por_comp: dict[str, list[bool]] = {}
    for r in rows:
        comp = r.get("competition_name")
        if not comp:
            continue
        por_comp.setdefault(comp, []).append((r["home_score"] or 0) > 0 and (r["away_score"] or 0) > 0)

    linhas = [(c, sum(vs) / len(vs), len(vs)) for c, vs in por_comp.items() if len(vs) >= MIN_GAMES_COMPETITION]
    linhas.sort(key=lambda x: x[1], reverse=True)
    return PatternResult(
        key="btts_heavy_competitions", title="Campeonatos com mais 'Ambos Marcam'",
        description="Competições com maior proporção de partidas em que os dois times balançaram as redes.",
        rows=[PatternRow(c, _pct(share * 100), f"{count} partidas") for c, share, count in linhas[:TOP_N]],
    )


def compute_all_patterns(rows: list[dict]) -> list[PatternResult]:
    return [
        late_goal_scorers(rows),
        high_card_referees(rows),
        high_scoring_venues(rows),
        home_xg_advantage(rows),
        longest_clean_sheet_streaks(rows),
        biggest_upsets(rows),
        btts_heavy_competitions(rows),
    ]
