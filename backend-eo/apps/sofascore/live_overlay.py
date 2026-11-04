"""Read-only live presentation. Never changes official standings or match history."""
from collections import defaultdict
import re
from types import SimpleNamespace
from .models import ApiCache
from .live import active_events, _confirmed_at


class LiveOverlay:
    def __init__(self, event_ids=(), baseline_at=None, tournament=None, season=None):
        self.updates = {}
        snapshot = ApiCache.objects.filter(cache_key='live').first()
        if snapshot:
            for event in active_events(snapshot.payload):
                tid = event.get('tournament', {}).get('uniqueTournament', {}).get('id')
                sid = event.get('season', {}).get('id')
                if (tournament is None or tid == tournament) and (season is None or sid == season):
                    stamp = _confirmed_at(event, snapshot.fetched_at)
                    self.updates[str(event['id'])] = (event, stamp)
        ids = set(map(str, event_ids)) | set(self.updates)
        headers = ApiCache.objects.filter(cache_key__in=[f'event:{eid}' for eid in ids])
        if baseline_at:
            headers = headers.filter(fetched_at__gte=baseline_at)
        for header in headers:
            eid = header.cache_key.split(':', 1)[1]
            if eid not in self.updates or header.fetched_at > self.updates[eid][1]:
                self.updates[eid] = (header.payload, header.fetched_at)

    def event(self, event):
        update = self.updates.get(str(event.get('id')))
        if not update:
            return event
        value, stamp = update
        # A retained live capsule must not reopen a known final result.
        if event.get('status', {}).get('type') == 'finished' and value.get('status', {}).get('type') != 'finished':
            return event
        result = {**event, **value, '_live_confirmed_at': stamp.isoformat()}
        for field in ('homeTeam', 'awayTeam', 'tournament', 'venue', 'referee'):
            result[field] = {**(event.get(field) or {}), **(value.get(field) or {})}
        return result

    def fixtures(self, events):
        events = list(events)
        found = {str(event.get('id')) for event in events}
        return [self.event(event) for event in events] + [event for eid, (event, _) in self.updates.items() if eid not in found and event.get('status', {}).get('type') == 'inprogress']


def match_header(match):
    from apps.catalog.premier_league import match_event
    event = match_event(match)
    overlay = LiveOverlay([match.sofascore_id] if match.sofascore_id else [])
    return overlay.event(event)


def knockout_event_ids(league):
    """Ids dos jogos de rodadas NOMEADAS (quartas, semifinal, final, playoff…): mata-mata nunca entra na tabela de pontos."""
    prefix = f'json-round:{league.tournament_id}:{league.season_id}:'
    ids = set()
    for row in ApiCache.objects.filter(cache_key__startswith=prefix):
        if ':' in row.cache_key[len(prefix):] and isinstance(row.payload, list):  # "N:slug" = rodada nomeada
            ids.update(int(e['id']) for e in row.payload if isinstance(e, dict) and str(e.get('id', '')).isdigit())
    return ids


def provisional_standings(rows, league):
    from apps.catalog import models as c
    from apps.catalog.standings import TeamStanding, sort_standings
    from .season_forecast import PROFILES
    from .transform import live_clock, regular_goals
    rows = [dict(row) for row in rows]
    has_groups = any(row.get('group') or row.get('phase') for row in rows)
    def group_key(name):
        match = re.search(r'(?:Group|Grupo)\s+([A-Za-z0-9]+)', name or '', re.I)
        return match[1].upper() if has_groups and match else None
    overlay = LiveOverlay(tournament=league.tournament_id, season=league.season_id)
    knockout = knockout_event_ids(league)
    events = [event for event, _ in overlay.updates.values() if event.get('status', {}).get('type') == 'inprogress'
              and event.get('id') not in knockout and not (event.get('roundInfo') or {}).get('slug')]
    if not rows:
        return rows
    from django.db.models import Q
    games = list(c.Match.objects.filter(competition__sofascore_id=league.tournament_id, season__sofascore_id=league.season_id).filter(Q(status='finished') | Q(sofascore_id__in=[event['id'] for event in events])).exclude(sofascore_id__in=knockout).select_related('home_team', 'away_team').only('id', 'sofascore_id', 'status', 'group_name', 'home_team_id', 'away_team_id', 'home_team_name', 'away_team_name', 'home_score', 'away_score', 'home_team__sofascore_id', 'away_team__sofascore_id'))
    finals = {str(game.sofascore_id) for game in games if game.status == 'finished'}
    events = [event for event in events if str(event['id']) not in finals]
    completed = defaultdict(lambda: dict(played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0, points=0))
    by_team = defaultdict(list)
    for game in games:
        if game.status != 'finished' or not game.home_team or not game.away_team:
            continue
        for team, gf, ga in ((game.home_team, game.home_score, game.away_score), (game.away_team, game.away_score, game.home_score)):
            if gf is None or ga is None:
                continue
            summary = completed[(group_key(game.group_name), str(team.sofascore_id))]
            summary['played'] += 1
            summary['wins'] += gf > ga
            summary['draws'] += gf == ga
            summary['losses'] += gf < ga
            summary['goals_for'] += gf
            summary['goals_against'] += ga
            summary['points'] += 3 if gf > ga else 1 if gf == ga else 0
    for event in events:
        group = group_key(f"{event.get('tournament', {}).get('name', '')} {event.get('roundInfo', {}).get('name', '')}")
        for side in ('home', 'away'):
            by_team[(group, str(event.get(f'{side}Team', {}).get('id')))].append((event, side))
    live_results = []
    for event in events:
        live_results.append(SimpleNamespace(group_name=f"{event.get('tournament', {}).get('name', '')} {event.get('roundInfo', {}).get('name', '')}", home_team_name=event.get('homeTeam', {}).get('name', ''), away_team_name=event.get('awayTeam', {}).get('name', ''), home_score=regular_goals(event.get('homeScore')) or 0, away_score=regular_goals(event.get('awayScore')) or 0))
    changed = False
    for row in rows:
        key = (group_key(row.get('group')), str(row['team_id']))
        entries = by_team.get(key, [])
        base = completed[key]
        if base['played'] > row['played']:
            adjustment = row['points'] - 3 * row['wins'] - row['draws']
            row.update(base)
            row['points'] += adjustment
            row['goal_diff'] = row['goals_for'] - row['goals_against']
            changed = True
        if not entries:
            continue
        if row['played'] == base['played']:
            # The provider table still excludes the current match.
            pass
        elif row['played'] == base['played'] + len(entries):
            # Provider already includes live values: start from completed games.
            adjustment = row['points'] - 3 * row['wins'] - row['draws']
            row.update(base)
            row['points'] += adjustment
        else:
            # Incomplete catalog: keep provider totals, never blindly add again.
            base = None
        for event, side in entries:
            own = regular_goals(event.get(f'{side}Score')) or 0
            other = 'away' if side == 'home' else 'home'
            opponent = regular_goals(event.get(f'{other}Score')) or 0
            result = 'win' if own > opponent else 'loss' if own < opponent else 'draw'
            stamp = overlay.updates[str(event['id'])][1]
            row['live'] = dict(match_id=str(event['id']), result=result, home_team_name=event.get('homeTeam', {}).get('name', ''), away_team_name=event.get('awayTeam', {}).get('name', ''), home_score=regular_goals(event.get('homeScore')) or 0, away_score=regular_goals(event.get('awayScore')) or 0, clock=live_clock(event, now=stamp.timestamp()))
            if base is not None:
                row['played'] += 1
                row['wins'] += result == 'win'
                row['draws'] += result == 'draw'
                row['losses'] += result == 'loss'
                row['goals_for'] += own
                row['goals_against'] += opponent
                row['goal_diff'] = row['goals_for'] - row['goals_against']
                row['points'] += 3 if result == 'win' else 1 if result == 'draw' else 0
                changed = True
    if changed:
        competition = c.Competition.objects.filter(sofascore_id=league.tournament_id).first()
        season = c.Season.objects.filter(sofascore_id=league.season_id).first()
        config = {**PROFILES.get((league.tournament_id, league.season_id), {}), **(competition.format_config if competition else {}), **((season.format_config or {}) if season else {})}
        criteria = config.get('tiebreak_criteria') or ['points', 'wins', 'goal_diff', 'goals_for']
        grouped = defaultdict(list)
        for row in rows:
            grouped[(row.get('phase'), row.get('group'))].append(row)
        output = []
        for group in grouped.values():
            zones = {index+1: (row.get('zone_color'), row.get('zone_description')) for index, row in enumerate(group)}
            objects = [TeamStanding(**{field: row[field] for field in ('team_id', 'team_name', 'played', 'wins', 'draws', 'losses', 'goals_for', 'goals_against', 'points')}) for row in group]
            group_matches = [game for game in games if game.status == 'finished' and group_key(game.group_name) == group_key(group[0].get('group'))] + [game for game in live_results if group_key(game.group_name) == group_key(group[0].get('group'))]
            if config.get('policy') == 'premier_league_2026_27':
                from apps.catalog.premier_league import rank_rows
                ranked = rank_rows(objects, group_matches, completed=False)
            else:
                ranked = [(item, {'position': position, 'tied': False, 'playoff_required': False}) for position, item in enumerate(sort_standings(objects, group_matches, criteria), 1)]
            data = {str(row['team_id']): row for row in group}
            for item, ranking in ranked:
                position = ranking['position']
                row = data[str(item.team_id)]
                row.update(ranking)
                row['zone_color'], row['zone_description'] = zones[position]
                output.append(row)
        return output
    return rows
