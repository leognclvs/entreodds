"""Explicit import scope. References in a profile never expand authorization."""
from django.conf import settings
from .models import ApiCache, TrackedLeague


def allowed_pairs():
    value = getattr(settings, "CATALOG_ALLOWED_SEASONS", ((17, 96668),))
    if value is None:
        return None
    # Saving a league in the staff admin is an explicit selection by the owner.
    return {(int(t), int(s)) for t, s in value} | set(TrackedLeague.objects.values_list("tournament_id", "season_id"))


def allows(tournament, season=None):
    pairs = allowed_pairs()
    return pairs is None or any(t == tournament and (season is None or s == season) for t, s in pairs)


def team_ids(tournament=None, season=None):
    pairs = allowed_pairs()
    if pairs is None:
        return None
    ids = set()
    for t, s in pairs:
        if tournament is not None and (t != tournament or season is not None and s != season):
            continue
        participant_ids = set()
        row = ApiCache.objects.filter(cache_key=f"standings:{t}:{s}").first()
        if row:
            participant_ids.update(r["team"]["id"] for table in row.payload for r in table.get("rows", []) if r.get("team", {}).get("id"))
        if participant_ids:
            ids.update(participant_ids)
            continue
        fixtures = ApiCache.objects.filter(cache_key=f"fixtures:{t}:{s}").first()
        for event in fixtures.payload if fixtures else []:
            if event.get("tournament", {}).get("uniqueTournament", {}).get("id") == t and event.get("season", {}).get("id") == s:
                ids.update(event[side]["id"] for side in ("homeTeam", "awayTeam") if event.get(side, {}).get("id"))
    return ids


def event_allowed(event):
    return allows(event.get("tournament", {}).get("uniqueTournament", {}).get("id"), event.get("season", {}).get("id"))


def restrict_page(page):
    """Do not retain unrelated competition histories embedded in allowed profiles."""
    if allowed_pairs() is None:
        return page
    excluded = {"transfers", "teamTransfers", "teamAchievements", "lastYearSummary", "seoContent",
                "uniqueTournamentsMap", "teamUniqueTournaments", "uniqueTournamentWinners", "teamRankings",
                "popularEvents", "nationalTeam", "previousTeams", "trophies", "achievements"}

    def clean(value):
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if key in excluded:
                    continue
                if key == "seasons" and isinstance(item, list):
                    result[key] = [s for s in item if isinstance(s, dict) and any(s.get("id") == pair[1] for pair in allowed_pairs())]
                elif key == "events" and isinstance(item, list):
                    result[key] = [clean(e) for e in item if event_allowed(e)]
                else:
                    result[key] = clean(item)
            return result
        if isinstance(value, list):
            return [clean(item) for item in value]
        return value

    # Links/JSON-LD include global recommendations and historical navigation.
    return {"url": page.get("url", ""), "props": clean(page.get("props", {})), "links": [], "structured": []}
