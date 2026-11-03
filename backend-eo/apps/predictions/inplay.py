"""Conditional full-time forecasts: current score plus remaining Poisson goals."""
from dataclasses import asdict
import math
from django.utils import timezone
from apps.sofascore.transform import live_clock
from . import engine


def remaining_time(event, now=None):
    status = event.get("status") or {}
    if status.get("type") == "finished":
        return {"minute": 90, "remaining": 0, "label": "ENCERRADA"}
    code = status.get("code")
    clock = event.get("time") or {}
    if code == 31:
        return {"minute": 45, "remaining": 45, "label": "INT"}
    if code not in {6, 7}:
        return None  # Do not apply a regular-time model to shootouts/extra time.
    current = now if now is not None else timezone.now().timestamp()
    start = clock.get("currentPeriodStartTimestamp")
    initial = clock.get("initial", 0 if code == 6 else 2700)
    if isinstance(start, (int, float)) and isinstance(initial, (int, float)) and 0 <= current - start < 7200:
        minute = (initial + current - start) / 60
    else:
        minute = event.get("minute", clock.get("played"))
        if not isinstance(minute, (int, float)):
            return None
    if code == 6:
        elapsed = min(45, minute)
        remaining = 45 + max(0, 45 + clock.get("injuryTime1", 0) - minute)
    else:
        elapsed = min(90, minute)
        remaining = max(0, 90 + clock.get("injuryTime2", 0) - minute)
    # The final whistle is unknown while the provider still marks the game live.
    return {"minute": elapsed, "remaining": max(.5, remaining), "label": live_clock(event, now=current)}


def conditional_matrix(home_score, away_score, lambda_home, lambda_away):
    future = engine.build_score_matrix(lambda_home, lambda_away, max_goals=12)
    maximum = max(home_score, away_score) + future.max_goals
    matrix = [[0.0] * (maximum + 1) for _ in range(maximum + 1)]
    mass = sum(sum(row) for row in future.matrix)
    for h, row in enumerate(future.matrix):
        for a, probability in enumerate(row):
            matrix[home_score + h][away_score + a] = probability / mass
    return engine.ScoreMatrix(matrix=matrix, max_goals=maximum, lambda_home=lambda_home, lambda_away=lambda_away)


def full_time_markets(matrix, home_name, away_name):
    # Only markets whose probabilities use the conditioned final-score matrix.
    scores = sorted(((f"{h} x {a}", p) for h, row in enumerate(matrix.matrix)
                     for a, p in enumerate(row) if p > 0), key=lambda item: item[1], reverse=True)
    exact = engine.MarketPrediction("exact-score", "Placar Exato", "gols",
                                   [engine._outcome(label, p) for label, p in scores[:engine.TOP_SCORES_TO_SHOW]])
    return [engine._generate_1x2(matrix, home_name, away_name),
            engine._generate_chance_dupla(matrix, home_name, away_name),
            engine._generate_draw_no_bet(matrix, home_name, away_name),
            engine._generate_over_under_total(matrix), engine._generate_btts(matrix),
            exact, engine._generate_goal_range(matrix),
            engine._generate_home_team_total(matrix, home_name), engine._generate_away_team_total(matrix, away_name),
            engine._generate_clean_sheet(matrix, home_name, away_name),
            engine._generate_team_to_score_2plus(matrix, home_name, away_name),
            engine._generate_team_to_score_3plus(matrix, home_name, away_name),
            engine._generate_asian_handicap(matrix), engine._generate_result_plus_over(matrix, home_name, away_name),
            engine._generate_result_plus_btts(matrix, home_name, away_name)]


def serialize_prediction(prediction):
    return {"home_team": prediction.home_team, "away_team": prediction.away_team,
            "matches_used": prediction.matches_used, "lambda_home": prediction.lambda_home,
            "lambda_away": prediction.lambda_away, "home_strength": asdict(prediction.home_strength),
            "away_strength": asdict(prediction.away_strength), "markets": [asdict(m) for m in prediction.markets]}


def condition_prediction(base, event, *, live_xg=None, now=None, stale=False):
    context = remaining_time(event, now=now)
    if context is None:
        return None
    home_score = int((event.get("homeScore") or {}).get("current") or 0)
    away_score = int((event.get("awayScore") or {}).get("current") or 0)
    if min(home_score, away_score) < 0 or max(home_score, away_score) > 30:
        return None
    rates = [base.lambda_home / 90, base.lambda_away / 90]
    inputs = ["current_score", "remaining_time"]
    used_xg = False
    if live_xg is not None and context["minute"] >= 10:
        for side, value in enumerate(live_xg):
            if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0:
                # Shrink observed xG rate toward 45 minutes of the pregame prior.
                rates[side] = (rates[side] * 45 + value) / (45 + context["minute"])
                used_xg = True
    if used_xg:
        inputs.append("live_xg")
    remaining_lambdas = [rate * context["remaining"] for rate in rates]
    matrix = conditional_matrix(home_score, away_score, *remaining_lambdas)
    result = serialize_prediction(base)
    result.update(mode="finished" if event.get("status", {}).get("type") == "finished" else "live",
                  lambda_home=remaining_lambdas[0], lambda_away=remaining_lambdas[1],
                  markets=[asdict(m) for m in full_time_markets(matrix, base.home_team, base.away_team)],
                  live_context={"clock": context["label"], "elapsed_minutes": round(context["minute"], 2),
                                "remaining_minutes_estimated": round(context["remaining"], 2),
                                "home_score": home_score, "away_score": away_score, "inputs_used": inputs,
                                "stale": stale, "updated_at": timezone.now().isoformat()},
                  model_note="Modelo de Poisson condicionado ao placar atual e ao tempo restante estimado, com xG ao vivo quando disponível. As probabilidades são para o placar final; não são garantia de resultado.")
    return result
