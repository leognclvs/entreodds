"""League forecasts from stored snapshots and the season's configured rules."""
from collections import Counter
import hashlib
import json
import math
from django.core.cache import cache
from django.utils import timezone
from apps.catalog import models as c
from apps.catalog.standings import resolve_season_rules
from apps.predictions.season_forecast import simulate, mathematical_certainties, remaining_point_limits, MODEL_VERSION
from .models import ApiCache
from .transform import standings as present_standings, _zone


def live_forecast_games(league):
    from apps.predictions.inplay import remaining_time
    from .live_overlay import LiveOverlay
    from .transform import regular_goals, live_clock
    overlay = LiveOverlay(tournament=league.tournament_id, season=league.season_id)
    games = []
    for event, stamp in overlay.updates.values():
        if event.get('status', {}).get('type') != 'inprogress':
            continue
        context = remaining_time(event, now=stamp.timestamp())
        home_score, away_score = regular_goals(event.get('homeScore')), regular_goals(event.get('awayScore'))
        if any(not isinstance(score, int) or not 0 <= score <= 30 for score in (home_score, away_score)):
            continue
        games.append(dict(event_id=str(event['id']), home_id=str(event.get('homeTeam', {}).get('id')),
                          away_id=str(event.get('awayTeam', {}).get('id')), home_score=home_score, away_score=away_score,
                          remaining_minutes=math.ceil(context['remaining'] * 4) / 4 if context else 90,
                          clock=live_clock(event, now=stamp.timestamp()), clock_known=context is not None,
                          starts_at=event.get('startTimestamp'), confirmed_at=stamp.isoformat()))
    return sorted(games, key=lambda game: game['event_id'])


def live_forecast_revision(games):
    # Refreshing the same source score must not trigger another 3,000 simulations.
    return [{key: game[key] for key in ('event_id', 'home_id', 'away_id', 'home_score', 'away_score', 'remaining_minutes', 'clock_known')} for game in games]

CBF_A = 'https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_A_2026_c984f8cf05.pdf'
CBF_B = 'https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_B_2026_85d55b9f72.pdf'
# Edition-specific defaults. Admin configuration takes precedence.
PROFILES = {
    (325, 87678): dict(round_robin_legs=2, tiebreak_criteria=['points', 'wins', 'goal_diff', 'goals_for', 'h2h_points', 'h2h_goal_diff'], h2h_two_only=True, regulation_url=CBF_A),
    (390, 89840): dict(round_robin_legs=2, tiebreak_criteria=['points', 'wins', 'goal_diff', 'goals_for', 'h2h_goal_diff'], h2h_two_only=True, regulation_url=CBF_B),
    (17, 96668): dict(round_robin_legs=2, tiebreak_criteria=['points', 'goal_diff', 'goals_for', 'h2h_points', 'h2h_away_goals']),
    (35, 97464): dict(round_robin_legs=2, tiebreak_criteria=['points', 'goal_diff', 'goals_for', 'h2h_goal_diff', 'h2h_away_goals', 'away_goals'], regulation_url='https://media.dfl.de/sites/2/2026/06/Spielordnung-SpOL-2026-06-11-Stand.pdf'),
    (238, 97436): dict(round_robin_legs=2, tiebreak_criteria=['points', 'h2h_points', 'h2h_goal_diff', 'goal_diff', 'wins', 'goals_for'], regulation_url='https://www.ligaportugal.pt/backoffice/assets/20260701_RC_2026_27_f53785bcd4.pdf'),
}
SUPPORTED = {'points', 'wins', 'goal_diff', 'goals_for', 'goals_against', 'away_goals', 'h2h_points', 'h2h_goal_diff', 'h2h_goals_for', 'h2h_away_goals'}
LABELS = {'Promotion': 'Acesso direto', 'Promotion Playoffs': 'Playoffs de acesso', 'Relegation': 'Rebaixamento direto',
          'Relegation Playoffs': 'Playoffs de rebaixamento', 'Copa Sudamericana': 'Sul-Americana',
          'Copa Libertadores Qualification': 'Pré-Libertadores', 'Copa Libertadores': 'Libertadores',
          'Champions League Qualification': 'Pré-Champions', 'Europa League Qualification': 'Pré-Europa League',
          'Conference League Qualification': 'Pré-Conference League'}


def zone_columns(competition, season, payload, n):
    rules = resolve_season_rules(list(competition.regras.select_related('target_competition')), season.pk)
    columns = [dict(id='champion', label='Campeão', positions=[1], color='#b8860b', kind='champion')]
    for rule in rules:
        if rule.rule_type == 'cup_winner':
            continue  # A league simulation cannot predict another cup's winner.
        if not rule.position_from or not rule.position_to or rule.position_to > n:
            continue
        label = rule.description or (rule.target_competition.name if rule.target_competition else rule.get_rule_type_display())
        columns.append(dict(id=str(rule.pk), label=label, positions=list(range(rule.position_from, rule.position_to + 1)), color=rule.color, kind=rule.rule_type))
    if len(columns) == 1:
        zones = {}
        for table in payload or []:
            for row in table.get('rows', []):
                text = (row.get('promotion') or {}).get('text')
                if text and 1 <= row.get('position', 0) <= n:
                    zones.setdefault(text, []).append(row['position'])
        for i, (text, positions) in enumerate(zones.items()):
            color, _ = _zone(text)
            columns.append(dict(id=f'zone-{i}', label=LABELS.get(text, text), positions=sorted(set(positions)), color=color, kind='source_zone'))
    return columns


def forecast(league, *, scenario_scores=None, persist=True):
    from .tournament_forecast import PROFILES as MIXED_PROFILES, forecast_mixed
    if league.tournament_id in MIXED_PROFILES:
        return forecast_mixed(league)
    competition = c.Competition.objects.filter(sofascore_id=league.tournament_id).first()
    season = c.Season.objects.filter(sofascore_id=league.season_id).first()
    if not competition or not season:
        return dict(available=False, reason='A temporada ainda não tem dados suficientes no catálogo.')
    if (season.format or competition.format) != 'liga':
        return dict(available=False, supported=False, reason='Esta projeção é exclusiva de campeonatos de pontos corridos.')
    config = {**PROFILES.get((league.tournament_id, league.season_id), {}), **(competition.format_config or {}), **(season.format_config or {})}
    expected_teams = config.get('expected_teams') or (20 if (league.tournament_id, league.season_id) in {(325, 87678), (390, 89840), (17, 96668)} else 18 if (league.tournament_id, league.season_id) in {(35, 97464), (238, 97436)} else None)
    source = ApiCache.objects.filter(cache_key=f'standings:{league.tournament_id}:{league.season_id}').first()
    source_payload = source.payload if source and isinstance(source.payload, list) else []
    if len(source_payload) > 1:
        return dict(available=False, supported=False, reason='Fases por grupos não usam a projeção de liga única.')
    if config.get('policy') == 'premier_league_2026_27':
        from apps.catalog.premier_league import standings_data
        rows = standings_data(season, provider_ids=True)
        stamp = ApiCache.objects.filter(cache_key='premier-official:96668').first()
        stamp = stamp.fetched_at if stamp else source.fetched_at if source else None
    else:
        rows = present_standings(source_payload)
        stamp = source.fetched_at if source else None
    if len(rows) < 2 or len(rows) > 40 or any(not r['team_id'] for r in rows):
        return dict(available=False, reason='A classificação completa da temporada ainda não foi coletada.')
    if config.get('policy') != 'premier_league_2026_27':
        for adjustment in c.StandingsAdjustment.objects.filter(competition=competition, season=season).select_related('team'):
            for row in rows:
                if str(adjustment.team.sofascore_id) == str(row['team_id']):
                    row['points'] += adjustment.points_delta
    n = len(rows)
    if expected_teams and n != expected_teams:
        return dict(available=False, reason='A classificação ainda não contém todos os participantes configurados.')
    criteria = config.get('tiebreak_criteria') or []
    legs = config.get('round_robin_legs') or (2 if config.get('matches_per_team') == 2 * (n - 1) else None)
    if legs not in (1, 2) or not criteria:
        return dict(available=False, reason='Configure o número de turnos e os critérios de desempate deste campeonato no admin.')
    unsupported = set(criteria) - SUPPORTED - {'draw', 'neutral_playoff', 'fewer_red_cards', 'fewer_yellow_cards'}
    if unsupported:
        return dict(available=False, reason='Há critérios de desempate que ainda não são suportados pelo modelo.')
    proof_criteria = []
    proof_complete = all(criterion in SUPPORTED for criterion in criteria)
    for criterion in criteria:
        if criterion not in SUPPORTED:
            break  # Never skip an unmodelled criterion when claiming certainty.
        proof_criteria.append(criterion)
    if not proof_criteria or proof_criteria[0] != 'points':
        proof_criteria.insert(0, 'points')
    criteria = [k for k in criteria if k in SUPPORTED]
    if not criteria or criteria[0] != 'points':
        criteria.insert(0, 'points')
    # PL's additional criteria apply at season completion (each simulation is final).
    if config.get('policy') == 'premier_league_2026_27':
        criteria += ['h2h_points', 'h2h_away_goals']
        if proof_complete:
            proof_criteria += ['h2h_points', 'h2h_away_goals']
    index = {str(row['team_id']): i for i, row in enumerate(rows)}
    live_snapshot = live_forecast_games(league)
    games = list(c.Match.objects.filter(competition=competition, season=season, status='finished').select_related('home_team', 'away_team').order_by('date'))
    results, seen = [], set()
    for game in games:
        h = index.get(str(game.home_team.sofascore_id)) if game.home_team else None
        a = index.get(str(game.away_team.sofascore_id)) if game.away_team else None
        if h is None or a is None or game.home_score is None or game.away_score is None:
            continue
        pair = (h, a) if legs == 2 else tuple(sorted((h, a)))
        if pair in seen:
            return dict(available=False, reason='Existem partidas encerradas duplicadas ou de outra fase nesta temporada. Revise o catálogo.')
        seen.add(pair)
        results.append((h, a, game.home_score, game.away_score))
    # Never simulate already played games again, or omit missing rounds silently.
    counts = Counter(side for h, a, _, _ in results for side in (h, a))
    goals_for, goals_against, wins, draws = Counter(), Counter(), Counter(), Counter()
    for h, a, hg, ag in results:
        goals_for[h] += hg
        goals_for[a] += ag
        goals_against[h] += ag
        goals_against[a] += hg
        wins[h] += hg > ag
        wins[a] += ag > hg
        draws[h] += hg == ag
        draws[a] += hg == ag
    active_counts = Counter(side for game in live_snapshot
                            if not game['starts_at'] or not source or source.fetched_at.timestamp() >= game['starts_at']
                            for side in (index.get(game['home_id']), index.get(game['away_id'])))
    for i, row in enumerate(rows):
        if counts[i] < row['played'] and counts[i] + active_counts[i] != row['played']:
            return dict(available=False, reason='O histórico de jogos e a classificação ainda não estão sincronizados. Aguarde a coleta das partidas restantes.')
        # The official snapshot may lag a final whistle or already include live
        # points. Train and simulate from completed games, adding each live game once.
        adjustment = row['points'] - 3 * row['wins'] - row['draws']
        row.update(played=counts[i], wins=wins[i], draws=draws[i], losses=counts[i]-wins[i]-draws[i],
                   goals_for=goals_for[i], goals_against=goals_against[i], goal_diff=goals_for[i]-goals_against[i],
                   points=3*wins[i]+draws[i]+adjustment)
    if legs == 2:
        remaining = [(h, a) for h in range(n) for a in range(n) if h != a and (h, a) not in seen]
    else:
        # A single round requires a complete calendar to preserve home advantage.
        future = c.Match.objects.filter(competition=competition, season=season).exclude(status='finished').select_related('home_team', 'away_team')
        remaining = []
        for game in future:
            h = index.get(str(game.home_team.sofascore_id)) if game.home_team else None
            a = index.get(str(game.away_team.sofascore_id)) if game.away_team else None
            if h is not None and a is not None and h != a and tuple(sorted((h, a))) not in seen:
                seen.add(tuple(sorted((h, a))))
                remaining.append((h, a))
        if len(seen) != n * (n - 1) // 2:
            return dict(available=False, reason='O calendário de turno único está incompleto.')
    if any(row['played'] > legs * (n - 1) for row in rows):
        return dict(available=False, reason='O total de jogos não corresponde ao formato configurado.')
    if config.get('points', {'win': 3, 'draw': 1, 'loss': 0}) != {'win': 3, 'draw': 1, 'loss': 0}:
        return dict(available=False, reason='Este sistema de pontuação ainda não é suportado pelo modelo.')
    columns = zone_columns(competition, season, source_payload, n)
    live_games = {}
    for game in live_snapshot:
        pair = (index.get(game['home_id']), index.get(game['away_id']))
        if pair in remaining:
            live_games[pair] = game
    live_snapshot = list(live_games.values())
    scenario_table = None
    if scenario_scores is not None:
        from rest_framework.exceptions import ValidationError
        candidates = c.Match.objects.filter(competition=competition, season=season).select_related('home_team', 'away_team')
        lookup = {str(game.pk): game for game in candidates}
        lookup.update({str(game.sofascore_id): game for game in candidates if game.sofascore_id})
        used = set()
        for identifier, (hg, ag) in sorted(scenario_scores.items()):
            game = lookup.get(identifier)
            pair = ((index.get(str(game.home_team.sofascore_id)), index.get(str(game.away_team.sofascore_id)))
                    if game and game.home_team and game.away_team else None)
            if not game or game.status == 'finished' or pair not in remaining or pair in used:
                raise ValidationError('Escolha apenas jogos restantes deste campeonato, sem duplicatas.')
            current = live_games.get(pair)
            if current and (hg < current['home_score'] or ag < current['away_score']):
                raise ValidationError('O placar final simulado não pode reduzir gols já confirmados.')
            used.add(pair)
            remaining.remove(pair)
            live_games.pop(pair, None)
            h, a = pair
            results.append((h, a, hg, ag))
            for i, gf, ga in ((h, hg, ag), (a, ag, hg)):
                row = rows[i]
                for field, delta in dict(played=1, wins=int(gf > ga), draws=int(gf == ga), losses=int(gf < ga), goals_for=gf,
                                         goals_against=ga, goal_diff=gf-ga, points=3 if gf > ga else int(gf == ga)).items():
                    row[field] += delta
        live_snapshot = list(live_games.values())
        from apps.predictions.season_forecast import rank_groups
        ordered = rank_groups(rows, results, criteria, h2h_two_only=config.get('h2h_two_only', False))
        scenario_table = []
        for group in ordered:
            position = len(scenario_table) + 1
            scenario_table.extend(dict(rows[i], position=position) for i in group)
    baseline_fingerprint = hashlib.sha256(json.dumps([MODEL_VERSION, rows, results, remaining, config, columns, scenario_scores is not None], sort_keys=True, default=str).encode()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps([baseline_fingerprint, live_forecast_revision(live_snapshot)], sort_keys=True).encode()).hexdigest()
    key = f'season-forecast:{MODEL_VERSION}:{fingerprint}'
    live_stamp = max((game['confirmed_at'] for game in live_snapshot), default=None)
    metadata = dict(model_version=MODEL_VERSION, experimental=True, live_matches=len(live_snapshot),
                    live_updated_at=live_stamp,
                    league_points_remaining_min=2 * len(remaining), league_points_remaining_max=3 * len(remaining),
                    sample_games_min=min(row['played'] for row in rows), sample_games_max=max(row['played'] for row in rows), season_games_per_team=legs * (n - 1),
                    fetched_at=stamp.isoformat() if stamp else None,
                    stale=not stamp or (timezone.now() - stamp).total_seconds() > 1800)
    limits = {str(row['team_id']): limit for row, limit in zip(rows, remaining_point_limits(rows, remaining))}
    def decorate(data):
        return {**data, **metadata, 'scenario': scenario_scores is not None, 'table': scenario_table,
                'teams': [{**team, **limits.get(str(team['team_id']), {})} for team in data['teams']]}
    cached = cache.get(key)
    if cached:
        return decorate(cached)
    stored_key = f'season-forecast:v4:{league.tournament_id}:{league.season_id}'
    stored = ApiCache.objects.filter(cache_key=stored_key).first() if persist else None
    if stored and stored.payload.get('fingerprint') == fingerprint:
        cache.set(key, stored.payload['data'], 300)
        return decorate(stored.payload['data'])
    values, unresolved = simulate(rows, results, remaining, columns, criteria, seed=int(baseline_fingerprint[:12], 16), h2h_two_only=config.get('h2h_two_only', False), live_games=live_games)
    certainties = mathematical_certainties(rows, results, remaining, columns, proof_criteria, h2h_two_only=config.get('h2h_two_only', False))
    for probabilities, proofs in zip(values, certainties):
        probabilities.update({key: proof['value'] for key, proof in proofs.items()})
    output = dict(available=True, supported=True, columns=columns, model_version=MODEL_VERSION,
                  teams=[dict(team_id=row['team_id'], probabilities=value, certainties=proof) for row, value, proof in zip(rows, values, certainties)],
                  simulations=3000 if remaining else 1, remaining_matches=len(remaining),
                  sample_games_min=min(row['played'] for row in rows), sample_games_max=max(row['played'] for row in rows), season_games_per_team=legs * (n - 1),
                  fetched_at=stamp.isoformat() if stamp else None, generated_at=timezone.now().isoformat(),
                  stale=not stamp or (timezone.now() - stamp).total_seconds() > 1800,
                  notes=['Estimativas por simulação dos jogos restantes, com gols, desempenho da temporada e mando de campo. Não são garantias.',
                         'A força ofensiva e defensiva é ajustada pelos adversários enfrentados e varia entre as temporadas simuladas, considerando a incerteza da amostra. Não usamos reputação do clube nem resultados de outras temporadas.',
                         'Modelo Gamma-Poisson aproximado, ainda sem validação histórica de calibração. As porcentagens expressam estimativas deste modelo.',
                         '0% e 100% só aparecem quando comprovados por limites matemáticos de pontos, vitórias e posições, considerando os resultados e ajustes atuais. Sem comprovação, extremos da amostra aparecem como <0,1% ou >99,9%. Alterações de regulamento ou novas punições podem modificar essas conclusões.',
                         'No turno e returno, os confrontos restantes são reconstruídos a partir dos participantes e dos jogos encerrados, sem depender de datas já publicadas.',
                         'Vagas em copas representam as faixas atuais da tabela e podem mudar por títulos em outras competições, elegibilidade e regulamento.',
                         'Playoffs indicam a chance de disputar a repescagem; não a chance de vencê-la.',
                         'Desempates por cartões, sorteio ou jogo extra não são previstos: empates remanescentes dividem a probabilidade entre os clubes.',
                         'Nos jogos ao vivo, o placar atual é preservado e só os gols do tempo restante são simulados. O cálculo acompanha gols, correções de placar e a passagem do tempo confirmado pela fonte. Sem relógio disponível, o tempo restante não é reduzido.',
                         'Pontos provisórios não são somados duas vezes. As comprovações de 0% e 100% usam os jogos encerrados; um placar ao vivo não é considerado definitivo.'],
                  regulation_url=config.get('regulation_url'), unresolved_ties=unresolved)
    output = decorate(output)
    cache.set(key, output, 300)
    if persist:
        ApiCache.objects.update_or_create(cache_key=stored_key, defaults={'kind': 'forecast', 'fetched_at': timezone.now(), 'payload': {'fingerprint': fingerprint, 'data': output}})
    return output
