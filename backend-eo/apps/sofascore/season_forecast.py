"""League forecasts from stored snapshots and the season's configured rules."""
from collections import Counter
import hashlib
import json
import math
from datetime import datetime
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone
from apps.catalog import models as c
from apps.catalog.standings import resolve_season_rules
from apps.predictions.season_forecast import simulate, simulation_count, mathematical_certainties, remaining_point_limits, refine_with_fixtures, MODEL_VERSION, PROOFS_VERSION
from .models import ApiCache
from .transform import standings as present_standings, _zone
from . import qualification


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

FAST_CACHE_SECONDS = 300
# Simulações: 3.000 na projeção pública e no worker; 10.000 nos cenários do Studio (decisão H52: erro de Monte Carlo de ±1,0 p.p. perto de 50%, em vez de ±1,8).
DEFAULT_SIMULATIONS = 3000
SCENARIO_SIMULATIONS = 10000
RULES_REVISION_KEY = 'season-forecast-rules-revision'
PRESENTATION_VERSION = '5-null-round-review'


def league_matches(league):
    """Regular season only: knockout/playoff results must not enter the table."""
    from apps.catalog.visibility import hide_superseded
    from .live_overlay import knockout_event_ids
    games = c.Match.objects.filter(competition__sofascore_id=league.tournament_id, season__sofascore_id=league.season_id)
    games = games.exclude(sofascore_id__in=knockout_event_ids(league))
    # IN drops Python None; JSON null needs its own explicit comparison.
    named_slug = (Q(source_coverage__round_info__slug__isnull=False)
                  & ~Q(source_coverage__round_info__slug='')
                  & ~Q(source_coverage__round_info__slug=None))
    playoff_name = Q(source_coverage__round_info__name__isnull=False) & Q(source_coverage__round_info__name__iregex=r'play[ -]?off')
    games = games.exclude(named_slug | playoff_name)
    return hide_superseded(games)


def bump_rules_revision(**_kwargs):
    """Sinal de salvar/excluir regras, formato e ajustes: muda a revisão que entra na chave rápida. O cache é por processo: em outro processo
    a edição só vale quando o resultado guardado vence (no máximo 300 s)."""
    cache.set(RULES_REVISION_KEY, timezone.now().timestamp(), None)


def fast_cache_key(league, scenario_scores, simulations=None):
    """Chave BARATA do resultado completo, consultada antes das consultas pesadas (≈ 4 consultas simples em vez de ≈ 8 e da tabela inteira).
    Muda quando: sai um resultado novo ou um placar é corrigido (identidade dos jogos, participantes e placares), a classificação da fonte
    é atualizada (hora da coleta), muda o jogo ao vivo (placar, tempo restante, jogos) ou mudam os placares hipotéticos do cenário.
    Devolve (chave, jogos ao vivo lidos), para o chamador não repetir a leitura."""
    live = live_forecast_games(league)
    # Aggregate goal sums can collide when two corrected results offset each
    # other. Include each result and its participants in a stable signature.
    finished = list(league_matches(league).filter(status='finished').order_by('pk').values_list('pk', 'home_team_id', 'away_team_id', 'home_score', 'away_score'))
    sources = dict(ApiCache.objects.filter(cache_key__in=[f'standings:{league.tournament_id}:{league.season_id}', f'fixtures:{league.tournament_id}:{league.season_id}', 'premier-official:96668']).values_list('cache_key', 'fetched_at'))
    if (league.tournament_id, league.season_id) == (17, 96668):
        from .freshness import catalog_results_timestamp
        sources['catalog_results'] = catalog_results_timestamp(league)
    scenario = None if scenario_scores is None else sorted((str(k), list(v)) for k, v in scenario_scores.items())
    simulations = simulations or (SCENARIO_SIMULATIONS if scenario_scores is not None else DEFAULT_SIMULATIONS)
    raw = json.dumps([MODEL_VERSION, PROOFS_VERSION, qualification.RULES_VERSION, PRESENTATION_VERSION, simulations, league.tournament_id, league.season_id, finished, sources, live_forecast_revision(live), scenario, cache.get(RULES_REVISION_KEY)], sort_keys=True, default=str)
    return f'season-forecast-fast:{MODEL_VERSION}:{hashlib.sha256(raw.encode()).hexdigest()}', live


def from_fast_cache(hit, live):
    """Resultado guardado, com os campos que dependem do relógio refeitos (carimbo ao vivo confirmado e `stale`)."""
    out = dict(hit['output'])
    ids = set(hit['live_ids'])
    out['live_updated_at'] = max((game['confirmed_at'] for game in live if game['event_id'] in ids), default=None)
    fetched = out.get('fetched_at')
    out['stale'] = not fetched or (timezone.now() - datetime.fromisoformat(fetched)).total_seconds() > 1800
    return out


CBF_A = 'https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_A_2026_c984f8cf05.pdf'
CBF_B = 'https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_B_2026_85d55b9f72.pdf'
# Edition-specific defaults. Admin configuration takes precedence.
PROFILES = {
    # Vagas à Libertadores/Sul-Americana 2027 pela regra do REC (Art. 6º a 8º), aplicada a cada tabela simulada (ver `qualification.py`).
    # `copa_finalists`: ids Sofascore dos finalistas da Copa do Brasil 2026 (Grêmio e Palmeiras). `libertadores_winner` e `sudamericana_winner`
    # (id do time brasileiro campeão, ou None = cenário-base sem título continental brasileiro) podem ser sobrescritos em `Season.format_config`.
    (325, 87678): dict(round_robin_legs=2, tiebreak_criteria=['points', 'wins', 'goal_diff', 'goals_for', 'h2h_points', 'h2h_goal_diff'], h2h_two_only=True, regulation_url=CBF_A,
                       qualification=dict(policy=qualification.POLICY_NAME, copa_finalists=['5926', '1963'], libertadores_winner=None, sudamericana_winner=None, relegated=4, devolve_rebaixado=False, finalista_desloca_sula=False)),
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


def qualification_columns(n):
    """Colunas da Série A com vagas pela regra do regulamento. `positions` é só informativo (faixas-base da liga): o cálculo usa a regra por simulação."""
    colors = {text: _zone(text)[0] for text in ('Copa Libertadores', 'Copa Libertadores Qualification', 'Copa Sudamericana', 'Relegation')}
    return [dict(id='champion', label='Campeão', positions=[1], color='#b8860b', kind='champion'),
            dict(id=qualification.GROUPS, label='Libertadores', positions=[1, 2, 3, 4], color=colors['Copa Libertadores'], kind='qualification'),
            dict(id=qualification.PRE, label='Pré-Libertadores', positions=[5, 6], color=colors['Copa Libertadores Qualification'], kind='qualification'),
            dict(id=qualification.SULA, label='Sul-Americana', positions=list(range(7, 13)), color=colors['Copa Sudamericana'], kind='qualification'),
            dict(id='zone-3', label='Rebaixamento direto', positions=list(range(max(1, n - 3), n + 1)), color=colors['Relegation'], kind='source_zone')]


#: Faixas da Série A sem campeão continental brasileiro (as mesmas que a fonte pinta).
AREA_TEXTS = {qualification.GROUPS: 'Copa Libertadores', qualification.PRE: 'Copa Libertadores Qualification',
              qualification.SULA: 'Copa Sudamericana', qualification.REB: 'Relegation'}


def regulation_zones(rows, league):
    """Pinta a classificação pela regra do regulamento quando há campeão continental BRASILEIRO configurado: as faixas se deslocam e a
    fonte pode demorar a refletir. Sem título brasileiro (ou em outra liga), devolve as linhas como a fonte mandou."""
    competition = c.Competition.objects.filter(sofascore_id=league.tournament_id).first()
    season = c.Season.objects.filter(sofascore_id=league.season_id).first()
    config = {**PROFILES.get((league.tournament_id, league.season_id), {}), **((competition.format_config or {}) if competition else {}),
              **((season.format_config or {}) if season else {})}
    q = config.get('qualification') or {}
    if q.get('policy') != qualification.POLICY_NAME or not (q.get('libertadores_winner') or q.get('sudamericana_winner')):
        return rows
    ordered = sorted(rows, key=lambda row: row.get('position') or 999)
    try:
        encerrada = all((row.get('played') or 0) >= 2 * (len(ordered) - 1) for row in ordered)
        policy = qualification.from_config([row['team_id'] for row in ordered], q)
        areas = qualification.area_positions(policy, encerrada)
    except ValueError:
        return rows
    zones = {}
    for column, positions in areas.items():
        color, text = _zone(AREA_TEXTS[column])
        zones.update({position: (color, 'Rebaixamento' if column == qualification.REB else text) for position in positions})
    # O campeão continental brasileiro também é finalista da Copa: a vaga de grupos da Copa passa ao OUTRO finalista, em qualquer posição
    # da tabela (decisão do usuário, 10/12/2026), desde que ele não esteja no rebaixamento. A posição de um time na lista = índice + 1.
    # Mesma cor e mesmo texto da faixa de grupos; a origem da vaga vai em `zone_footnote` (o front marca "*" e explica abaixo da tabela).
    notes = {}
    by_position = {position: row for position, row in enumerate(ordered, 1)}
    if len(policy.continental) == 1 and policy.continental <= set(policy.finalists):
        champion = next(iter(policy.continental)) + 1
        champion_id = str(by_position[champion]['team_id'])
        continental_name = 'Libertadores' if str(q.get('libertadores_winner')) == champion_id else 'Sul-Americana'
        cup_title = ' (também campeão da Copa do Brasil)' if str(q.get('copa_winner')) == champion_id else ''
        notes[champion] = f'* Vaga pelo título da {continental_name} 2026{cup_title}: o título continental ocupa a vaga e libera a vaga nacional.'
        position = next(f for f in policy.finalists if f not in policy.continental) + 1
        if position not in areas[qualification.GROUPS] and position not in areas[qualification.REB]:
            zones[position] = _zone(AREA_TEXTS[qualification.GROUPS])
            beneficiary = 'vice' if q.get('copa_winner') else 'outro finalista'
            notes[position] = f"* Vaga direta da Copa do Brasil repassada ao {beneficiary}: {by_position[champion].get('team_name')} já tem vaga pelo título continental (Art. 6º, §5º)."
        elif position in areas[qualification.GROUPS]:
            notes[position] = None
    out = []
    for position, row in enumerate(ordered, 1):
        color, text = zones.get(position, (None, None))
        out.append({**row, 'zone_color': color, 'zone_description': text, 'zone_footnote': notes.get(position)})
    return out


def faixa(positions):
    """[1, 2, 3, 4] -> 'do 1º ao 4º'."""
    if not positions:
        return 'nenhuma posição'
    if len(positions) == 1:
        return f'o {positions[0]}º'
    if positions == list(range(positions[0], positions[-1] + 1)):
        return f'do {positions[0]}º ao {positions[-1]}º'
    return ', '.join(f'{p}º' for p in positions)


def qualification_notes(q, rows, columns):
    """Textos das vagas conforme o cenário configurado: antes das finais continentais, depois delas sem campeão brasileiro, ou com campeão."""
    by_id = {str(row['team_id']): row.get('team_name') or str(row['team_id']) for row in rows}
    titles = [f'{by_id[str(q[key])]} campeão da {name} 2026' for key, name in
              (('libertadores_winner', 'Libertadores'), ('sudamericana_winner', 'Sul-Americana')) if q.get(key) and str(q[key]) in by_id]
    base = ('Vagas à Libertadores 2027 pelo regulamento da CBF (Art. 6º a 8º): os 4 primeiros vão à fase de grupos; o 5º e o 6º, à preliminar (a Copa do Brasil dá a vaga de grupos a um finalista e a preliminar do outro volta à tabela, porque o Palmeiras já está entre os 4 primeiros). A vaga do Grêmio, finalista da Copa, não depende da posição na tabela: a chance dele de Libertadores é 1 menos a de rebaixamento e ele não disputa a Sul-Americana. Por enquanto o rebaixamento do Grêmio NÃO redistribui a vaga para outros clubes (o cenário ainda não existe); se ele cair de fato, a regra passa a devolver a vaga à tabela. A Sul-Americana é do 7º ao 12º colocado e o Grêmio está fora dessa conta: só entra nela (deslocando a faixa até o 13º) se, no fim do campeonato, ele não cair e terminar dentro da faixa.')
    if titles:
        positions = {column['id']: column['positions'] for column in columns}
        copa_winner = str(q.get('copa_winner') or '')
        finalists = [str(f) for f in q.get('copa_finalists') or []]
        if copa_winner and copa_winner in by_id and len(finalists) == 2 and copa_winner in finalists:
            vice = next(f for f in finalists if f != copa_winner)
            vice_nome = by_id.get(vice, 'o vice')
            # Final da Copa já decidida: nenhuma vaga depende mais de "finalista". O campeão da Copa que também é campeão continental
            # fica com a vaga continental; a vaga direta da Copa passa ao vice (Art. 6º, §5º) e a preliminar do vice volta à tabela.
            if copa_winner in {str(q.get(k)) for k in ('libertadores_winner', 'sudamericana_winner') if q.get(k)}:
                copa = (f'Copa do Brasil 2026 decidida: {by_id[copa_winner]} é campeão da Copa e também campeão continental, então já tem vaga pelo título continental. '
                        f'A vaga direta da Copa passa ao vice, {vice_nome} (Art. 6º, §5º), com direito à fase de grupos da Libertadores 2027, condicionado à elegibilidade e à permanência na Série A; a vaga preliminar do vice volta à tabela, e essa vaga já está nas faixas acima. '
                        f'{vice_nome} não disputa a Sul-Americana.')
            else:
                copa = f'Copa do Brasil 2026 decidida: {by_id[copa_winner]} campeão e {vice_nome} vice, conforme as vagas descritas acima.'
            return [f'Vagas à Libertadores 2027 pelo regulamento da CBF (Art. 6º a 8º), com {" e ".join(titles)}: o título continental ocupa uma vaga e libera a vaga nacional, que volta à tabela. Hoje, pela tabela: fase de grupos {faixa(positions[qualification.GROUPS])} (incluindo o campeão continental); preliminar {faixa(positions[qualification.PRE])}; Sul-Americana {faixa(positions[qualification.SULA])}.', copa]
        return [f'Vagas à Libertadores 2027 pelo regulamento da CBF (Art. 6º a 8º), com {" e ".join(titles)}: o título continental ocupa uma vaga e libera a vaga nacional, que volta à tabela. Hoje, pela tabela: fase de grupos {faixa(positions[qualification.GROUPS])} (incluindo o campeão continental); preliminar {faixa(positions[qualification.PRE])}; Sul-Americana {faixa(positions[qualification.SULA])}.',
                'A vaga do Grêmio, finalista da Copa do Brasil, não depende da posição na tabela: a chance dele de Libertadores é 1 menos a de rebaixamento e ele não disputa a Sul-Americana. ' + (
                    'Se ele cair, perde a vaga e ela volta à tabela: isso já está nas simulações (nelas as faixas descem uma posição). As cores e posições mostradas supõem o Grêmio na Série A até a queda se confirmar.'
                    if q.get('devolve_rebaixado') else
                    'Por enquanto o rebaixamento do Grêmio NÃO redistribui a vaga para outros clubes; se ele cair de fato, a regra passa a devolver a vaga à tabela.'),
                'Se o Grêmio terminar dentro da faixa da Sul-Americana sem cair, ela desce mais uma posição. Esse deslocamento só será aplicado quando se confirmar; até lá, as chances de Sul-Americana dos clubes logo abaixo da faixa estão um pouco subestimadas.']
    if q.get('continental_definido'):
        return [base, 'Libertadores e Sul-Americana de 2026 já decididas, sem campeão brasileiro: as vagas pela tabela são as descritas acima.']
    return [base, 'As colunas de Libertadores, Pré e Sul-Americana supõem o cenário-base: nenhum time brasileiro campeão continental (Libertadores e Sul-Americana de 2026). Um título continental brasileiro libera vagas na tabela e muda esses percentuais.']


def forecast(league, *, scenario_scores=None, persist=True, refresh=False):
    from .tournament_forecast import PROFILES as MIXED_PROFILES, forecast_mixed
    if league.tournament_id in MIXED_PROFILES:
        return forecast_mixed(league)
    simulations = SCENARIO_SIMULATIONS if scenario_scores is not None else DEFAULT_SIMULATIONS
    fast_key, live_now = fast_cache_key(league, scenario_scores, simulations)
    fast_hit = cache.get(fast_key)
    if fast_hit and not refresh:
        return from_fast_cache(fast_hit, live_now)
    competition = c.Competition.objects.filter(sofascore_id=league.tournament_id).first()
    season = c.Season.objects.filter(sofascore_id=league.season_id).first()
    if not competition or not season:
        return dict(available=False, reason='A temporada ainda não tem dados suficientes no catálogo.')
    if (season.format or competition.format) != 'liga':
        return dict(available=False, supported=False, reason='Projeção indisponível para o formato desta temporada.')
    config = {**PROFILES.get((league.tournament_id, league.season_id), {}), **(competition.format_config or {}), **(season.format_config or {})}
    expected_teams = config.get('expected_teams') or (20 if (league.tournament_id, league.season_id) in {(325, 87678), (390, 89840), (17, 96668)} else 18 if (league.tournament_id, league.season_id) in {(35, 97464), (238, 97436)} else None)
    source = ApiCache.objects.filter(cache_key=f'standings:{league.tournament_id}:{league.season_id}').first()
    source_payload = source.payload if source and isinstance(source.payload, list) else []
    if len(source_payload) > 1:
        return dict(available=False, supported=False, reason='Fases por grupos não usam a projeção de liga única.')
    if config.get('policy') == 'premier_league_2026_27':
        from apps.catalog.premier_league import standings_data
        rows = standings_data(season, provider_ids=True)
        from .freshness import catalog_results_timestamp
        stamp = catalog_results_timestamp(league)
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
    if len({str(row['team_id']) for row in rows}) != n:
        return dict(available=False, reason='A classificação contém participantes duplicados; a projeção aguarda a correção dos dados.')
    if expected_teams and n != expected_teams:
        return dict(available=False, reason='A classificação ainda não contém todos os participantes configurados.')
    criteria = config.get('tiebreak_criteria') or []
    legs = config.get('round_robin_legs') or (2 if config.get('matches_per_team') == 2 * (n - 1) else None)
    if legs not in (1, 2) or not criteria:
        return dict(available=False, supported=False, reason='As regras desta temporada ainda não foram validadas para a projeção.')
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
    games = list(league_matches(league).filter(status='finished').select_related('home_team', 'away_team').order_by('date'))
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
        future = league_matches(league).exclude(status='finished').select_related('home_team', 'away_team')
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
    policy = None
    if (config.get('qualification') or {}).get('policy') == qualification.POLICY_NAME:
        q = config['qualification']
        try:
            policy = qualification.QualificationPolicy([row['team_id'] for row in rows], q.get('copa_finalists') or [], relegated=q.get('relegated', 4),
                                                       libertadores_winner=q.get('libertadores_winner'), sudamericana_winner=q.get('sudamericana_winner'), devolve_rebaixado=q.get('devolve_rebaixado', False), finalista_desloca_sula=q.get('finalista_desloca_sula', False))
        except ValueError:
            return dict(available=False, reason='A configuração das vagas à Libertadores não confere com os times da tabela. Revise o cadastro da temporada.')
        columns = qualification_columns(n)
        if policy.continental:
            # Com campeão continental brasileiro as faixas mudam; `rows` segue a ordem da classificação da fonte.
            areas = qualification.area_positions(policy, not remaining)
            columns = [{**column, 'positions': areas[column['id']]} if column['id'] in (qualification.GROUPS, qualification.PRE, qualification.SULA) else column
                       for column in columns]
    else:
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
    # Points already include the source deduction. Its explanatory metadata
    # must not change the simulation seed when the numerical inputs are equal.
    calculation_rows = [{key: value for key, value in row.items() if key not in ('points_note', 'points_adjustment')} for row in rows]
    baseline_fingerprint = hashlib.sha256(json.dumps([MODEL_VERSION, calculation_rows, results, remaining, config, columns, scenario_scores is not None] + ([simulations] if simulations != DEFAULT_SIMULATIONS else []) + ([qualification.RULES_VERSION] if policy else []), sort_keys=True, default=str).encode()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps([baseline_fingerprint, live_forecast_revision(live_snapshot), PROOFS_VERSION], sort_keys=True).encode()).hexdigest()
    key = f'season-forecast:{MODEL_VERSION}:{PRESENTATION_VERSION}:{fingerprint}'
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
    if stored and stored.payload.get('fingerprint') == fingerprint and stored.payload.get('presentation_version') == PRESENTATION_VERSION:
        cache.set(key, stored.payload['data'], 300)
        return decorate(stored.payload['data'])
    values, unresolved = simulate(rows, results, remaining, columns, criteria, seed=int(baseline_fingerprint[:12], 16), simulations=simulations, h2h_two_only=config.get('h2h_two_only', False), live_games=live_games, resolver=policy)
    if policy:
        reb = next(c for c in columns if c['id'] == 'zone-3')
        aux = [dict(id='aux-top4', positions=[1, 2, 3, 4]), dict(id='aux-gar', positions=list(range(1, policy.guaranteed_depth + 1))), dict(id='aux-s12', positions=list(range(1, policy.depth_sula_atual + 1))), dict(id='aux-grp', positions=list(range(1, policy.depth_grupos + 1))), dict(id='aux-lib', positions=list(range(1, policy.depth_libertadores + 1))),
               dict(id='aux-sula', positions=list(range(1, policy.depth_sula + 1))), dict(id='aux-reb', positions=reb['positions'])]
        aux += qualification.champion_proof_columns(policy)
        proofs_all = mathematical_certainties(rows, results, remaining, columns + aux, proof_criteria, h2h_two_only=config.get('h2h_two_only', False))
        refine_with_fixtures(rows, remaining, columns + aux, proofs_all, proof_criteria)      # quem joga contra quem (posições exatas)
        derived = qualification.policy_certainties(rows, proofs_all, policy)
        certainties = [{**{k: v for k, v in proofs.items() if not k.startswith('aux-') and k not in (qualification.GROUPS, qualification.PRE, qualification.SULA)}, **extra}
                       for proofs, extra in zip(proofs_all, derived)]
    else:
        certainties = mathematical_certainties(rows, results, remaining, columns, proof_criteria, h2h_two_only=config.get('h2h_two_only', False))
        refine_with_fixtures(rows, remaining, columns, certainties, proof_criteria)
    for probabilities, proofs in zip(values, certainties):
        probabilities.update({key: proof['value'] for key, proof in proofs.items()})
    output = dict(available=True, supported=True, columns=columns, model_version=MODEL_VERSION,
                  teams=[dict(team_id=row['team_id'], probabilities=value, certainties=proof) for row, value, proof in zip(rows, values, certainties)],
                  simulations=simulation_count(rows, results, remaining, criteria, simulations=simulations,
                                               h2h_two_only=config.get('h2h_two_only', False), resolver=policy), remaining_matches=len(remaining),
                  sample_games_min=min(row['played'] for row in rows), sample_games_max=max(row['played'] for row in rows), season_games_per_team=legs * (n - 1),
                  fetched_at=stamp.isoformat() if stamp else None, generated_at=timezone.now().isoformat(),
                  stale=not stamp or (timezone.now() - stamp).total_seconds() > 1800,
                  notes=['Estimativas por simulação dos jogos restantes, com gols, desempenho da temporada e mando de campo. Não são garantias.',
                         'A força ofensiva e defensiva é ajustada pelos adversários enfrentados e varia entre as temporadas simuladas, considerando a incerteza da amostra. Não usamos reputação do clube nem resultados de outras temporadas.',
                         'Modelo Gamma-Poisson aproximado, ainda sem validação histórica de calibração. As porcentagens expressam estimativas deste modelo.',
                         '0% e 100% só aparecem quando comprovados por limites matemáticos de pontos, vitórias e posições, inclusive pela combinação de resultados entre os jogos que faltam (quem joga contra quem), considerando os resultados e ajustes atuais. Sem comprovação, extremos da amostra aparecem como <0,1% ou >99,9%. Alterações de regulamento ou novas punições podem modificar essas conclusões.',
                         'No turno e returno, os confrontos restantes são reconstruídos a partir dos participantes e dos jogos encerrados, sem depender de datas já publicadas.',
                         *(qualification_notes(config['qualification'], rows, columns) if policy else
                           ['Vagas em copas representam as faixas atuais da tabela e podem mudar por títulos em outras competições, elegibilidade e regulamento.']),
                         'Playoffs indicam a chance de disputar a repescagem; não a chance de vencê-la.',
                         'Desempates por cartões, sorteio ou jogo extra não são previstos: empates remanescentes dividem a probabilidade entre os clubes.',
                         'Nos jogos ao vivo, o placar atual é preservado e só os gols do tempo restante são simulados. O cálculo acompanha gols, correções de placar e a passagem do tempo confirmado pela fonte. Sem relógio disponível, o tempo restante não é reduzido.',
                         'Pontos provisórios não são somados duas vezes. As comprovações de 0% e 100% usam os jogos encerrados; um placar ao vivo não é considerado definitivo.'],
                  regulation_url=config.get('regulation_url') or (config.get('sources') or {}).get('regulations'), unresolved_ties=unresolved)
    output = decorate(output)
    cache.set(key, output, 300)
    cache.set(fast_key, {'output': output, 'live_ids': [game['event_id'] for game in live_snapshot]}, FAST_CACHE_SECONDS)
    if persist:
        ApiCache.objects.update_or_create(cache_key=stored_key, defaults={'kind': 'forecast', 'fetched_at': timezone.now(), 'payload': {'fingerprint': fingerprint, 'presentation_version': PRESENTATION_VERSION, 'data': output}})
    return output
