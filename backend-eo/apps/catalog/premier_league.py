"""Premier League 2026/27 only: public official PDFs and static results CSV."""
import csv
import io
import json
import logging
import re
import unicodedata
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from pypdf import PdfReader
from django.db import transaction
from django.utils import timezone

MONTHS = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), 1)}
MONTH_PATTERN = "|".join(MONTHS)
HANDBOOK_URL = "https://resources.premierleague.pulselive.com/premierleague/document/2026/10/22/24902579-d9e8-44b3-a9e4-777c7b3d7134/TM2040_PL-Handbook-and-Collateral-2026-27_Digital_21.10.pdf"
FIXTURES_URL = "https://resources.premierleague.pulselive.com/premierleague/document/2026/06/29/37fdab52-4913-4df1-8e52-b5272f6d9a62/Premier-League-Season-2026-27-By-Date.pdf"
RESULTS_URL = "https://football-data.co.uk/mmz4281/2627/E0.csv"


def compact(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower())


def name_key(value):
    aliases = {"afcbournemouth": "bournemouth", "brightonhovealbion": "brighton", "coventrycity": "coventry", "hullcity": "hull", "ipswichtown": "ipswich", "leedsunited": "leeds", "liverpoolfc": "liverpool", "manchestercity": "mancity", "manchesterunited": "manunited", "newcastleunited": "newcastle", "nottinghamforest": "nottmforest", "tottenhamhotspur": "tottenham"}
    key = compact(value)
    return aliases.get(key, key)


def kickoff(value):
    match = re.search(r"(\d{1,2})(?:[.:](\d{2}))?(am|pm)", re.sub(r"\s+", "", value), re.I)
    if not match:
        return None
    hour = int(match[1]) % 12 + (12 if match[3].lower() == "pm" else 0)
    return time(hour, int(match[2] or 0))


def parse_fixture_pdf(path):
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    games, date = [], None
    for line in text.splitlines():
        line = unicodedata.normalize("NFKC", line).strip()
        heading = re.search(rf"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+({MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?,\s+(202[67])", line)
        if heading:
            date = datetime(int(heading[3]), MONTHS[heading[1]], int(heading[2])).date()
            continue
        if not date or " v " not in line:
            continue
        home, rest = line.split(" v ", 1)
        away = re.split(r"\s+\d{1,2}[.:]\d{2}(?:am|pm)|\s+(?:Sky|TNT|Prime|BBC|Amazon)\b", rest)[0].strip()
        explicit = kickoff(rest)
        default = time(20) if date.weekday() in (1, 2, 3) else time(15)
        if date.isoformat() == "2027-05-30":
            default = time(16)  # Official season announcement: all ten kick off at 16:00 BST.
        games.append({"home": home, "away": away, "date": datetime.combine(date, explicit or default, ZoneInfo("Europe/London")),
                      "kickoff_confirmed": bool(explicit) or date.isoformat() == "2027-05-30",
                      "source": FIXTURES_URL, "amended": False})
    pairs = {(name_key(g["home"]), name_key(g["away"])) for g in games}
    teams = {p for pair in pairs for p in pair}
    if len(games) != 380 or len(pairs) != 380 or len(teams) != 20 or any(sum(team in pair for pair in pairs) != 38 for team in teams):
        raise ValueError(f"Calendário incompleto/inválido: {len(games)} jogos, {len(pairs)} confrontos únicos, {len(teams)} times.")
    for i, game in enumerate(games):
        game["round"] = i // 10 + 1
    return games


def parse_amendments(path, games):
    """Read the new date/time columns, excluding original dates and explanatory notes."""
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    pair_names = {compact(g["home"] + "v" + g["away"]): (name_key(g["home"]), name_key(g["away"])) for g in games}
    for key, value in list(pair_names.items()):
        pair_names[key.replace("crystalpalace", "crytalpalace")] = value  # Typo in circular 7.
    updates, failures = {}, []
    for page in PdfReader(path).pages:
        lines = (page.extract_text(extraction_mode="layout") or "").splitlines()
        header_index = next((i for i, line in enumerate(lines) if "Match" in line and "Kick" in line and "Date" in line), None)
        if header_index is None:
            continue
        header = lines[header_index]
        heading_lines = lines[max(0, header_index - 1):header_index + 2]
        new = sorted(set(m.start() for line in heading_lines for m in re.finditer(r"\bNew\b", line)))
        original = next((line.index("Original") for line in heading_lines if "Original" in line), None)
        if len(new) < 2 or original is None:
            continue
        left = int((header.index("Match") + new[0]) / 2 + 2)
        middle = int((new[0] + new[1]) / 2 + 2)
        right = int((new[1] + original) / 2 + 2)
        buffer = {"match": "", "date": "", "time": ""}
        current = None

        def flush():
            if current is None:
                return
            ds = re.sub(r"[^a-zA-Z0-9]", "", buffer["date"])
            d = re.search(rf"(\d{{1,2}})({MONTH_PATTERN})(202[67])", ds, re.I)
            clock = kickoff(buffer["time"])
            if not d or clock is None:
                failures.append({"match": current, "date": ds, "time": buffer["time"]})
                return
            month = next(v for k, v in MONTHS.items() if k.lower() == d[2].lower())
            updates[current] = datetime(int(d[3]), month, int(d[1]), clock.hour, clock.minute, tzinfo=ZoneInfo("Europe/London"))

        for line in lines[header_index + 2:]:
            label, date_cell, time_cell = line[:left].strip(), line[left:middle].strip(), line[middle:right].strip()
            if "Season 2026/27" in line or "Fixture Amendment" in line:
                continue
            candidate = compact(label)
            if not candidate and not date_cell and not time_cell:
                continue
            if candidate and current is not None:
                # A new row starts when its label isn't empty (the prior row's full pair was recognized).
                flush()
                buffer = {"match": "", "date": "", "time": ""}
                current = None
            buffer["match"] += label
            buffer["date"] += date_cell
            buffer["time"] += time_cell
            current = pair_names.get(compact(buffer["match"]))
        flush()
    if failures:
        raise ValueError(f"Não foi possível ler {Path(path).name}: {failures[:3]}")
    return updates


def load_results(path):
    rows = list(csv.DictReader(Path(path).read_text(encoding="utf-8-sig").splitlines()))
    for row in rows:
        if row.get("Div") != "E0":
            raise ValueError("O CSV contém outra competição.")
        row["played_at"] = datetime.strptime(row["Date"] + " " + row.get("Time", "15:00"), "%d/%m/%Y %H:%M").replace(tzinfo=ZoneInfo("Europe/London"))
        row["home_key"], row["away_key"] = name_key(row["HomeTeam"]), name_key(row["AwayTeam"])
        hg, ag = int(row["FTHG"]), int(row["FTAG"])
        if not (datetime(2026, 8, 1).date() <= row["played_at"].date() <= datetime(2027, 6, 1).date()):
            raise ValueError("Resultado fora da temporada autorizada.")
        if row["FTR"] != ("H" if hg > ag else "A" if ag > hg else "D"):
            raise ValueError("Placar e resultado divergentes no CSV.")
    return rows


def import_season(directory, *, apply=False):
    from . import models as c
    from apps.sofascore.models import ApiCache, TrackedLeague
    root = Path(directory)
    manifest = root / "fixtures.json"
    if manifest.exists():
        games = json.loads(manifest.read_text(encoding="utf-8"))
        for game in games:
            game["date"] = datetime.fromisoformat(game["date"])
    else:
        games = parse_fixture_pdf(root / "Premier-League-Season-2026-27-By-Date.pdf")
    amendments = {}
    for path in sorted(root.glob("Fixture-Amendments*.pdf"), key=lambda p: int(re.search(r"Amendments-(\d+)", p.name)[1])):
        found = parse_amendments(path, games)
        if not found:
            raise ValueError(f"Circular não foi interpretada: {path.name}")
        amendments.update(found)
    for game in games:
        pair = (name_key(game["home"]), name_key(game["away"]))
        if pair in amendments:
            game.update(date=amendments[pair], amended=True, kickoff_confirmed=True)
    results = load_results(root / "E0-2627.csv")
    valid_pairs = {(name_key(g["home"]), name_key(g["away"])) for g in games}
    if len(games) != 380 or len(valid_pairs) != 380 or len({t for pair in valid_pairs for t in pair}) != 20:
        raise ValueError("O calendário deve conter exatamente os 380 confrontos da Premier League.")
    if len({(r["home_key"], r["away_key"]) for r in results}) != len(results):
        raise ValueError("O CSV contém resultados duplicados.")
    if any((row["home_key"], row["away_key"]) not in valid_pairs for row in results):
        raise ValueError("Resultado não corresponde ao calendário oficial autorizado.")
    teams = {name_key(t.name): t for t in c.Team.objects.filter(participacoes__season__sofascore_id=96668).distinct()}
    if not teams:
        from apps.sofascore.scope import team_ids
        teams = {name_key(t.name): t for t in c.Team.objects.filter(sofascore_id__in=team_ids())}
    if len(teams) != 20 or any(team not in teams for pair in valid_pairs for team in pair):
        raise ValueError("Os 20 participantes do banco não correspondem ao calendário oficial.")
    summary = {"fixtures": len(games), "finished": len(results), "scheduled": len(games) - len(results), "amended_pairs": len(amendments), "teams": len(teams)}
    if not apply:
        return summary
    result_map = {(r["home_key"], r["away_key"]): r for r in results}
    with transaction.atomic():
        competition = c.Competition.objects.get(sofascore_id=17)
        season = c.Season.objects.get(sofascore_id=96668, competition=competition)
        config = {
            "policy": "premier_league_2026_27", "points": {"win": 3, "draw": 1, "loss": 0},
            "tiebreak_criteria": ["points", "goal_diff", "goals_for"],
            "final_decisive_tiebreak_criteria": ["h2h_points", "h2h_away_goals", "neutral_playoff"],
            "head_to_head_only_after_completion": True, "equal_rank_when_tied": True,
            "expected_teams": 20, "expected_matches": 380, "matches_per_team": 38,
            "relegation_positions": [18, 19, 20], "champions_league_standard_places": 4,
            "european_performance_extra_place": None, "fa_cup_winner": None, "efl_cup_winner": None,
            "european_places_provisional": True, "sources": {"regulations": HANDBOOK_URL, "fixtures": FIXTURES_URL, "results": RESULTS_URL},
            "regulation_sections": ["C.2", "C.4", "C.5", "C.6", "C.7", "C.14", "C.17.1", "C.17.2", "C.17.3"],
        }
        competition.format = "liga"
        competition.format_config = config
        competition.save(update_fields=["format", "format_config"])
        season.format, season.format_config = "liga", config
        season.start_date, season.end_date = datetime(2026, 8, 21).date(), datetime(2027, 5, 30).date()
        season.status, season.is_current = ("finished" if timezone.localdate() > season.end_date else "active"), True
        season.save()
        c.CompetitionSeason.objects.get_or_create(competition=competition, season=season)
        for start, end, kind, text, color in (
            (1, 4, "classification", "Champions League — vagas padrão; classificação provisória", "#2563eb"),
            (5, 5, "classification", "Europa League — posição-base provisória; depende de EPS e copas", "#f97316"),
            (18, 20, "relegation", "Zona de rebaixamento — três últimos", "#dc2626"),
        ):
            c.CompetitionRule.objects.get_or_create(competition=competition, season=season, position_from=start, position_to=end, rule_type=kind, defaults={"description": text, "color": color})
        for team in teams.values():
            c.TeamSeason.objects.get_or_create(team=team, season=season, competition=competition)
        existing_games = {}
        for match in c.Match.objects.filter(competition=competition, season=season):
            pair = (match.home_team_id, match.away_team_id)
            if pair in existing_games:
                raise ValueError("Há um confronto duplicado no banco; importação cancelada.")
            existing_games[pair] = match
        created_matches, updated_matches = [], []
        for game in games:
            home, away = teams[name_key(game["home"])], teams[name_key(game["away"])]
            match = existing_games.get((home.pk, away.pk)) or c.Match(competition=competition, season=season, home_team=home, away_team=away, status="scheduled", date=game["date"])
            row = result_map.get((name_key(game["home"]), name_key(game["away"])))
            match.home_team_name, match.away_team_name, match.competition_name = home.name, away.name, competition.name
            match.matchday = game["round"]
            coverage = dict(match.source_coverage or {})
            coverage["official_calendar"] = {"source": FIXTURES_URL, "amended": game["amended"], "kickoff_confirmed": game["kickoff_confirmed"]}
            if row:
                match.date, match.status = row["played_at"], "finished"
                match.home_score, match.away_score = int(row["FTHG"]), int(row["FTAG"])
                match.referee_name = row.get("Referee") or match.referee_name
                match.finished_at = match.finished_at or timezone.now()
                for column, field in {"HxG": "home_xg", "AxG": "away_xg", "HS": "home_shots", "AS": "away_shots", "HST": "home_shots_on_target", "AST": "away_shots_on_target", "HF": "home_fouls", "AF": "away_fouls", "HC": "home_corners", "AC": "away_corners", "HY": "home_yellow_cards", "AY": "away_yellow_cards", "HR": "home_red_cards", "AR": "away_red_cards"}.items():
                    if row.get(column) not in (None, ""):
                        setattr(match, field, row[column])
                coverage["results_csv"] = {"source": RESULTS_URL, "date": row["Date"], "columns": [k for k in row if k in {"FTHG", "FTAG", "HTHG", "HTAG", "HS", "AS", "HST", "AST", "HxG", "AxG", "HC", "AC", "HY", "AY", "HR", "AR", "HF", "AF"} and row[k] != ""]}
                coverage["statistics"] = True
                coverage["result_verified"] = True
                if row.get("HTHG") not in (None, "") and row.get("HTAG") not in (None, ""):
                    match.stats_first_half = {**match.stats_first_half, "goals_home": int(row["HTHG"]), "goals_away": int(row["HTAG"]), "source": RESULTS_URL}
                    match.stats_second_half = {**match.stats_second_half, "goals_home": int(row["FTHG"]) - int(row["HTHG"]), "goals_away": int(row["FTAG"]) - int(row["HTAG"]), "source": RESULTS_URL}
            else:
                if match.status != "finished" and (match._state.adding or not match.sofascore_id or game["amended"]):
                    match.date = game["date"]
                if match.status != "finished":
                    match.status = "scheduled"
                coverage.setdefault("result_verified", False)
            match.source_coverage = coverage
            (created_matches if match._state.adding else updated_matches).append(match)
        c.Match.objects.bulk_create(created_matches)
        if updated_matches:
            c.Match.objects.bulk_update(updated_matches, ["date", "status", "matchday", "home_team_name", "away_team_name", "competition_name", "home_score", "away_score", "referee_name", "finished_at", "home_xg", "away_xg", "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target", "home_fouls", "away_fouls", "home_corners", "away_corners", "home_yellow_cards", "away_yellow_cards", "home_red_cards", "away_red_cards", "source_coverage", "stats_first_half", "stats_second_half"], batch_size=100)
        # Attribute a current-season squad only from captured pages of the 20 confirmed participants.
        players = {p.sofascore_id: p for p in c.Player.objects.all()}
        rosters = {}
        for page in ApiCache.objects.filter(kind="page").order_by("fetched_at").iterator():
            p = page.payload.get("props", {})
            team = next((t for t in teams.values() if t.sofascore_id == p.get("teamDetails", {}).get("id")), None)
            if not team:
                continue
            roster = p.get("players") or {}
            for item in roster.get("players", []) if isinstance(roster, dict) else roster:
                player = players.get(item.get("player", {}).get("id"))
                if player:
                    number = item.get("player", {}).get("jerseyNumber")
                    rosters[player.pk] = (player, team, int(number) if str(number).isdigit() else None)
        old_memberships = {m.player_id: m for m in c.PlayerSeason.objects.filter(season=season)}
        new_memberships, changed_memberships = [], []
        for player, team, number in rosters.values():
            membership = old_memberships.get(player.pk)
            if membership:
                membership.team, membership.jersey_number = team, number
                changed_memberships.append(membership)
            else:
                new_memberships.append(c.PlayerSeason(player=player, season=season, team=team, jersey_number=number))
        c.PlayerSeason.objects.bulk_create(new_memberships)
        if changed_memberships:
            c.PlayerSeason.objects.bulk_update(changed_memberships, ["team", "jersey_number"], batch_size=200)
        TrackedLeague.objects.filter(tournament_id=17, season_id=96668).update(is_active=True)
        summary["finished"] = sum(m.status == "finished" for m in created_matches + updated_matches)
        summary["scheduled"] = sum(m.status == "scheduled" for m in created_matches + updated_matches)
        ApiCache.objects.update_or_create(cache_key="premier-official:96668", defaults={"kind": "official", "payload": summary, "fetched_at": timezone.now()})
    return summary


def match_event(match):
    """Presentation adapter: UUIDs remain catalog IDs, never invented Sofascore IDs."""
    return {
        "id": match.sofascore_id or str(match.pk), "catalogId": str(match.pk), "source": "catalog",
        "homeTeam": {"id": match.home_team.sofascore_id, "name": match.home_team_name},
        "awayTeam": {"id": match.away_team.sofascore_id, "name": match.away_team_name},
        "homeScore": {"current": match.home_score}, "awayScore": {"current": match.away_score},
        "startTimestamp": int(match.date.timestamp()), "status": {"type": {"scheduled": "notstarted", "live": "inprogress", "finished": "finished"}[match.status]},
        "roundInfo": {"round": match.matchday}, "season": {"id": match.season.sofascore_id if match.season else None, "year": match.season.name if match.season else ""},
        "tournament": {"name": match.competition_name, "uniqueTournament": {"id": match.competition.sofascore_id if match.competition else None, "name": match.competition_name}},
        "venue": {"name": match.venue_name, "city": {"name": match.venue_city}}, "referee": {"name": match.referee_name},
        "source_coverage": match.source_coverage,
    }


def rank_rows(rows, matches, completed=False, boundaries=(1, 4, 5, 17)):
    """C.2/C.4-C.7; C.17 only after completion and when a decision is required."""
    from itertools import groupby
    output = []
    ordered = sorted(rows, key=lambda s: (-s.points, -s.goal_diff, -s.goals_for, s.team_name))
    for _, group_iter in groupby(ordered, key=lambda s: (s.points, s.goal_diff, s.goals_for)):
        group = list(group_iter)
        start = len(output) + 1
        decisive = completed and len(group) > 1 and any(start <= b < start + len(group) - 1 for b in boundaries)
        scores = {s.team_id: [0, 0] for s in group}
        if decisive:
            for match in matches:
                home, away = str(match.home_team_id), str(match.away_team_id)
                if home in scores and away in scores:
                    h, a = match.home_score, match.away_score
                    scores[home][0] += 3 if h > a else 1 if h == a else 0
                    scores[away][0] += 3 if a > h else 1 if a == h else 0
                    scores[away][1] += a
            group.sort(key=lambda s: (-scores[s.team_id][0], -scores[s.team_id][1], s.team_name))
        previous, rank = None, start
        for i, row in enumerate(group):
            key = tuple(scores[row.team_id]) if decisive else (0, 0)
            if previous is not None and key != previous:
                rank = start + i
            same = sum((tuple(scores[x.team_id]) if decisive else (0, 0)) == key for x in group)
            unresolved_decision = decisive and any(rank <= b < rank + same - 1 for b in boundaries)
            output.append((row, {"position": rank, "tied": same > 1, "playoff_required": bool(unresolved_decision and same == 2), "organizer_decision_required": bool(unresolved_decision and same > 2)}))
            previous = key
    return output


def standings_data(season, provider_ids=False):
    from . import models as c
    from . import standings as engine
    matches = list(c.Match.objects.filter(season=season, status="finished").select_related("home_team", "away_team"))
    adjustments = list(c.StandingsAdjustment.objects.filter(season=season))
    rows = engine.aggregate_standings(matches, adjustments)
    known = {row.team_id for row in rows}
    teams = {str(t.pk): t for t in c.Team.objects.filter(participacoes__season=season).distinct()}
    rows.extend(engine.TeamStanding(team_id=pk, team_name=team.name) for pk, team in teams.items() if pk not in known)
    completed = len(matches) == 380 and all(row.played == 38 for row in rows)
    data = []
    for row, ranking in rank_rows(rows, matches, completed):
        item = engine.standing_to_dict(row)
        item.update(ranking)
        team = teams.get(row.team_id)
        if provider_ids and team:
            item["team_id"] = str(team.sofascore_id)
        from apps.sofascore.client import image_url
        item["team_logo"] = image_url(team.logo) if team else ""
        position = ranking["position"]
        if ranking["tied"] and any(position <= b < position + sum(x.points == row.points and x.goal_diff == row.goal_diff and x.goals_for == row.goals_for for x in rows) - 1 for b in (4, 5, 17)):
            item["zone_color"] = None
            item["zone_description"] = "Posição compartilhada — zona ainda não definida"
        elif position <= 4:
            item["zone_color"], item["zone_description"] = "#2563eb", "Champions League — vagas padrão, provisórias"
        elif position == 5:
            item["zone_color"], item["zone_description"] = "#f97316", "Europa League — posição-base provisória"
        elif position >= 18:
            item["zone_color"], item["zone_description"] = "#dc2626", "Zona de rebaixamento"
        item["rules_notice"] = "3 pontos por vitória e 1 por empate. Desempate: saldo de gols e gols marcados; empate integral compartilha posição. Confrontos diretos e gols fora nos confrontos só decidem vagas ao fim da temporada. Vagas europeias dependem também de EPS, copas e elegibilidade; não há quinta vaga de Champions presumida."
        data.append(item)
    return data


def fixture_bundle(match):
    from apps.sofascore import transform
    from apps.sofascore.models import ApiCache
    header = ApiCache.objects.filter(cache_key=f"event:{match.sofascore_id}").first() if match.sofascore_id else None
    event_header = match_event(match)
    if header:
        event_header = {**header.payload, **event_header, "status": {**header.payload.get("status", {}), **event_header["status"]}}
    columns = set(match.source_coverage.get("results_csv", {}).get("columns", []))
    statistics, available = [], ["goals_for", "goals_against"]
    items = []
    for prefix, field, key in (("S", "shots", "totalShotsOnGoal"), ("ST", "shots_on_target", "shotsOnGoal"),
                               ("xG", "xg", "expectedGoals"), ("F", "fouls", "fouls"), ("C", "corners", "cornerKicks"),
                               ("Y", "yellow_cards", "yellowCards"), ("R", "red_cards", "redCards")):
        if "H" + prefix in columns and "A" + prefix in columns:
            items.append({"key": key, "homeValue": float(getattr(match, "home_" + field)), "awayValue": float(getattr(match, "away_" + field))})
            available.append(field)
    if items:
        statistics = [{"period": "ALL", "groups": [{"statisticsItems": items}]}]
    if match.stats_total.get("period") == "ALL":
        from apps.sofascore.transform import _STAT_KEY_MAP
        original = match.stats_total
        statistics.insert(0, original)
        for group in original.get("groups", []):
            for item in group.get("statisticsItems", []):
                field = _STAT_KEY_MAP.get(item.get("key"))
                if field:
                    available.append(field)
    events = []
    for event in match.eventos.select_related("player").all():
        events.append({"id": str(event.pk), "incidentType": "goal" if event.type in {"goal", "own_goal", "penalty"} else "card" if event.type in {"red_card", "yellow_card"} else "substitution",
                       "incidentClass": "own" if event.type == "own_goal" else "red" if event.type == "red_card" else "yellow" if event.type == "yellow_card" else "regular",
                       "time": event.minute, "isHome": event.team == "home", "player": {"id": event.player.sofascore_id if event.player else None, "name": event.player_name}, "reason": event.description})
    lineups = {}
    for side in ("home", "away"):
        rows = []
        for stat in match.estatisticas_jogadores.filter(team=side).select_related("player"):
            rows.append({"player": {"id": stat.player.sofascore_id if stat.player else None, "name": stat.player_name}, "position": stat.position,
                         "jerseyNumber": stat.jersey_number, "substitute": not stat.is_starter, "captain": stat.is_captain,
                         "statistics": stat.extra_stats})
        if rows:
            lineups[side] = {"players": rows, "formation": getattr(match, f"{side}_formation")}
    bundle = transform.match_bundle(event_header, statistics, lineups, events)
    from .metrics import periods, player_metrics
    bundle["statistics_periods"] = periods(match)
    rows = list(match.estatisticas_jogadores.select_related("player"))
    for presentation, row in zip(bundle["lineups"], [r for side in ("home", "away") for r in rows if r.team == side]):
        presentation["metrics"] = player_metrics(row)
        presentation["extra_stats"] = row.extra_stats
        presentation["photo"] = ""
        presentation["player"] = str(row.player.sofascore_id or row.player.pk) if row.player else None
    if bundle["stats"]:
        bundle["stats"]["available_metrics"] = available
    bundle["match"]["source_coverage"] = match.source_coverage
    bundle["match"]["live_time"] = transform.live_clock(event_header)
    bundle["match"]["kickoff_tbc"] = not match.source_coverage.get("official_calendar", {}).get("kickoff_confirmed", True) and match.status == "scheduled"
    return bundle
