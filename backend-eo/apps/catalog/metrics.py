"""Keep every published metric; missing observations are never numeric zeros."""
import math
import re

LABELS = {
    "minutesPlayed": "Minutos jogados", "rating": "Nota", "goals": "Gols", "goalAssist": "Assistências",
    "expectedGoals": "Gols esperados (xG)", "expectedAssists": "Assistências esperadas (xA)",
    "totalShots": "Finalizações", "totalShotsOnGoal": "Finalizações", "shotsOnGoal": "Finalizações no alvo",
    "onTargetScoringAttempt": "Finalizações no alvo", "shotOffTarget": "Finalizações para fora", "blockedScoringAttempt": "Finalizações bloqueadas",
    "ballPossession": "Posse de bola", "cornerKicks": "Escanteios", "fouls": "Faltas cometidas", "wasFouled": "Faltas sofridas",
    "yellowCards": "Cartões amarelos", "redCards": "Cartões vermelhos", "totalPass": "Passes", "passes": "Passes",
    "accuratePass": "Passes certos", "accuratePasses": "Passes certos", "passAccuracy": "Precisão dos passes",
    "keyPass": "Passes decisivos", "bigChanceCreated": "Grandes chances criadas", "bigChanceMissed": "Grandes chances perdidas",
    "bigChanceScored": "Grandes chances convertidas", "bigChance": "Grandes chances", "touches": "Toques na bola",
    "touchesInOppBox": "Toques na área adversária", "totalContest": "Dribles tentados", "wonContest": "Dribles certos",
    "duelWon": "Duelos ganhos", "duelLost": "Duelos perdidos", "aerialWon": "Duelos aéreos ganhos", "aerialLost": "Duelos aéreos perdidos",
    "totalTackle": "Desarmes", "wonTackle": "Desarmes ganhos", "interceptionWon": "Interceptações", "totalClearance": "Cortes",
    "outfielderBlock": "Bloqueios", "possessionLostCtrl": "Perdas de posse", "errorLeadToAShot": "Erros que levaram a finalização",
    "errorLeadToAGoal": "Erros que levaram a gol", "offsideGiven": "Impedimentos", "offsides": "Impedimentos",
    "saves": "Defesas", "goalsConceded": "Gols sofridos", "goalsPrevented": "Gols evitados", "punches": "Socos do goleiro",
    "goodHighClaim": "Bolas altas defendidas", "savedShotsFromInsideTheBox": "Defesas em chutes de dentro da área",
    "accurateLongBalls": "Bolas longas certas", "totalLongBalls": "Bolas longas tentadas", "accurateCross": "Cruzamentos certos",
    "totalCross": "Cruzamentos", "totalPassToFinalThird": "Passes ao terço final", "accurateFinalThirdPasses": "Passes certos ao terço final",
    "goals_for": "Gols marcados", "goals_against": "Gols sofridos", "wins": "Vitórias", "draws": "Empates", "losses": "Derrotas",
    "yellow_cards": "Cartões amarelos", "red_cards": "Cartões vermelhos", "fouls_committed": "Faltas cometidas",
    "penalties": "Pênaltis assinalados", "home_wins": "Vitórias dos mandantes", "away_wins": "Vitórias dos visitantes",
    "kilometersCovered": "Distância percorrida (km)", "numberOfSprints": "Arrancadas", "topSpeed": "Velocidade máxima (km/h)",
    "goalkeeperSaves": "Defesas do goleiro", "freeKicks": "Tiros livres", "avgRating": "Nota média", "hitWoodwork": "Bolas na trave",
    "expectedGoalsOnTarget": "Gols esperados no alvo (xGOT)", "shotsOffGoal": "Finalizações para fora",
    "totalShotsInsideBox": "Finalizações de dentro da área", "totalShotsOutsideBox": "Finalizações de fora da área",
    "fouledFinalThird": "Faltas sofridas no terço final", "throwIns": "Laterais", "finalThirdEntries": "Entradas no terço final",
    "finalThirdPhaseStatistic": "Passes no terço final", "duelWonPercent": "Duelos ganhos (%)", "dispossessed": "Desarmado pelo adversário",
    "groundDuelsPercentage": "Duelos no chão ganhos (%)", "aerialDuelsPercentage": "Duelos aéreos ganhos (%)",
    "dribblesPercentage": "Dribles certos (%)", "wonTacklePercent": "Desarmes ganhos (%)", "ballRecovery": "Recuperações de bola",
    "errorsLeadToShot": "Erros que levaram a finalização", "diveSaves": "Grandes defesas", "highClaims": "Saídas em bolas altas", "goalKicks": "Tiros de meta",
    "accurateOwnHalfPasses": "Passes certos no campo de defesa", "totalOwnHalfPasses": "Passes no campo de defesa",
    "accurateOppositionHalfPasses": "Passes certos no campo de ataque", "totalOppositionHalfPasses": "Passes no campo de ataque",
    "challengeLost": "Disputas perdidas", "clearanceOffLine": "Bolas tiradas em cima da linha", "lastManTackle": "Desarmes como último defensor",
    "ownGoals": "Gols contra", "unsuccessfulTouch": "Domínios errados", "penaltyConceded": "Pênaltis cometidos", "penaltyWon": "Pênaltis sofridos",
    "totalOffside": "Impedimentos", "crossNotClaimed": "Cruzamentos não interceptados", "penaltySave": "Pênaltis defendidos", "penaltyFaced": "Pênaltis enfrentados",
    "totalKeeperSweeper": "Saídas do gol", "accurateKeeperSweeper": "Saídas do gol certas", "totalBallCarriesDistance": "Distância com a bola (m)",
    "ballCarriesCount": "Conduções de bola", "totalProgression": "Progressão com a bola (m)", "bestBallCarryProgression": "Maior progressão com a bola (m)",
    "totalProgressiveBallCarriesDistance": "Distância em conduções progressivas (m)", "progressiveBallCarriesCount": "Conduções progressivas",
    "shotValueNormalized": "Índice de finalização", "passValueNormalized": "Índice de passe", "dribbleValueNormalized": "Índice de drible", "defensiveValueNormalized": "Índice defensivo",
    # Rótulos que vinham em inglês do provedor (aprovados em 25/11/2026, H52): só texto.
    "accurateThroughBall": "Passes enfiados certos", "errorsLeadToGoal": "Erros que levaram a gol", "kilometersCoveredOutfieldPlayers": "Distância percorrida (jogadores de linha, km)",
    "penaltySaves": "Pênaltis defendidos", "keeperSaveValue": "Valor das defesas do goleiro", "goalkeeperValueNormalized": "Índice do goleiro",
    "metersCoveredJoggingKm": "Distância em trote (km)", "metersCoveredWalkingKm": "Distância caminhando (km)", "penaltyMiss": "Pênaltis perdidos",
    "penaltyShootoutGoal": "Gols em disputa de pênaltis", "penaltyShootoutMiss": "Pênaltis perdidos em disputa de pênaltis", "penaltyShootoutSave": "Pênaltis defendidos em disputa de pênaltis",
    "metersCoveredRunningKm": "Distância em corrida (km)", "metersCoveredHighSpeedRunningKm": "Distância em alta velocidade (km)", "metersCoveredSprintingKm": "Distância em arrancadas (km)",
}


def label(key):
    return LABELS.get(key, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", key).replace("_", " ").capitalize())


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(str(value).strip().rstrip("%"))
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def metric(key, value):
    return {"key": key, "label": label(key), "value": value,
            "unit": "%" if "percent" in key.lower() or "accuracy" in key.lower() or key == "ballPossession" or isinstance(value, str) and value.endswith("%") else ""}


def player_metrics(row):
    raw = dict(row.extra_stats or {})
    if not raw and not row.source_key:
        # Manual rows explicitly entered in the admin have no source JSON.
        for field in row._meta.fields:
            if field.get_internal_type() in {"PositiveSmallIntegerField", "DecimalField"} and field.name != "jersey_number":
                raw[field.name] = getattr(row, field.name)
    return [metric(key, value) for key, value in raw.items() if number(value) is not None]


def aggregate(observations):
    buckets = {}
    for values in observations:
        for item in values:
            value = number(item["value"])
            if value is not None:
                buckets.setdefault(item["key"], {"item": item, "values": []})["values"].append(value)
    result = []
    for key, bucket in buckets.items():
        values = bucket["values"]
        item = bucket["item"]
        rate = "rating" in key.lower() or item["unit"] == "%" or key == "topSpeed" or key.endswith("Normalized")
        result.append({"key": key, "label": item["label"], "unit": item["unit"], "samples": len(values),
                       "total": None if rate else round(sum(values), 4), "average": round(sum(values) / len(values), 4)})
    return result


def periods(match, stats_cache=None):
    """`stats_cache` (opcional): {sofascore_id: payload de event-stats} já carregado em lote; sem ele, 1 consulta por partida."""
    from apps.sofascore.models import ApiCache
    from .premier_league import RESULTS_URL
    raw = []
    if match.sofascore_id and stats_cache is not None:
        payload = stats_cache.get(match.sofascore_id)
        raw = payload if isinstance(payload, list) else []
    elif match.sofascore_id:
        cache = ApiCache.objects.filter(cache_key=f"event-stats:{match.sofascore_id}").first()
        raw = cache.payload if cache and isinstance(cache.payload, list) else []
    if not raw:
        raw = [value for value in (match.stats_total, match.stats_first_half, match.stats_second_half) if value.get("groups")]
    data = []
    for period in raw:
        groups = []
        for group in period.get("groups", []):
            items = []
            for stat in group.get("statisticsItems", []):
                key = stat.get("key") or stat.get("name")
                if key:
                    items.append({"key": key, "label": LABELS.get(key, stat.get("name") or label(key)),
                                  "home": stat.get("home", stat.get("homeValue")), "away": stat.get("away", stat.get("awayValue")),
                                  "home_value": number(stat.get("homeValue", stat.get("home"))), "away_value": number(stat.get("awayValue", stat.get("away")))})
            if items:
                groups.append({"name": group.get("groupName") or "Estatísticas", "items": items})
        if groups:
            data.append({"period": period.get("period", "ALL"), "groups": groups})
    csv_items = []
    columns = set(match.source_coverage.get("results_csv", {}).get("columns", []))
    existing = {i["key"] for p in data if p["period"] == "ALL" for g in p["groups"] for i in g["items"]}
    for column, field, key in (("S", "shots", "totalShotsOnGoal"), ("ST", "shots_on_target", "shotsOnGoal"), ("xG", "xg", "expectedGoals"),
                               ("C", "corners", "cornerKicks"), ("F", "fouls", "fouls"), ("Y", "yellow_cards", "yellowCards"), ("R", "red_cards", "redCards")):
        if "H" + column in columns and "A" + column in columns and key not in existing:
            home, away = float(getattr(match, "home_" + field)), float(getattr(match, "away_" + field))
            csv_items.append({"key": key, "label": label(key), "home": home, "away": away, "home_value": home, "away_value": away})
    if csv_items:
        total = next((p for p in data if p["period"] == "ALL"), None)
        if not total:
            total = {"period": "ALL", "groups": []}
            data.insert(0, total)
        total["groups"].append({"name": "Estatísticas publicadas", "items": csv_items})
    for code, stats in (("1ST", match.stats_first_half), ("2ND", match.stats_second_half)):
        if "goals_home" in stats and "goals_away" in stats and not any(p["period"] == code for p in data):
            data.append({"period": code, "groups": [{"name": "Placar do período", "items": [{"key": "goals", "label": "Gols", "home": stats["goals_home"], "away": stats["goals_away"], "home_value": stats["goals_home"], "away_value": stats["goals_away"]}]}]})
    return data


def team_metrics(match, side, stats_cache=None):
    other = "away" if side == "home" else "home"
    values = [metric("goals_for", getattr(match, side + "_score")), metric("goals_against", getattr(match, other + "_score"))]
    for period in periods(match, stats_cache):
        if period["period"] == "ALL":
            for group in period["groups"]:
                for item in group["items"]:
                    if item[side + "_value"] is not None and not any(m["key"] == item["key"] for m in values):
                        values.append({**metric(item["key"], item[side + "_value"]), "label": item["label"]})
    return values
