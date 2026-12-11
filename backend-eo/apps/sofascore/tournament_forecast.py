"""Projeção de campeonatos mistos (fase de grupos/pontos + mata-mata) a partir do cache do Sofascore.

Primeiro formato suportado: Campeonato Paranaense 2026, conforme o REC oficial da FPF (arts. 8 a 13), conferido no PDF:
12 clubes em 2 grupos de 6; cada time enfrenta os 6 do outro grupo (turno único); os 4 primeiros de cada grupo vão às
quartas, DENTRO do grupo (1º x 4º e 2º x 3º), assim como a semifinal; a final é entre os campeões dos grupos. Os 4
eliminados (5º e 6º de cada grupo) são ranqueados pelos pontos da 1ª fase e disputam o DESCENSO (1º x 4º e 2º x 3º do
ranking); os 2 perdedores caem. Todos os confrontos são de ida e volta e decididos por PONTOS nos dois jogos, depois SALDO
de gols nos dois jogos, depois PÊNALTIS (sem prorrogação, sem gol fora). A volta é do melhor ranqueado (pontos acumulados).
NÃO confirmado: critérios de desempate da tabela (remetem ao RGCP; usamos pontos, vitórias, saldo, gols pró).
"""
import hashlib
import json
import re
from django.db.models import Q, Max

from django.core.cache import cache

import random

from apps.predictions.season_forecast import draw_strengths, fit_strengths
from apps.predictions.tournament_sim import MODEL_VERSION, leg_order, play_tie, simulate_tournament
from .models import ApiCache
from .transform import regular_goals

PROFILES = {
    372: dict(
        season_id=86993,
        name='Campeonato Paulista Série A1',
        regulation_url='https://futebolpaulista.com.br/Repositorio/Noticia/30548/30548_0.pdf',
        spec=dict(
            table=dict(criteria=['points', 'wins', 'goal_diff', 'goals_for'], expected_teams=16, games_per_team=8, advance={None: 8}, relegation=2,
                       relegation_label='Rebaixado', label='Classificado às quartas'),
            rounds=[
                dict(id='QF', name='Quartas de final', legs=1, second_leg_home='best_points',
                     pairs=[('S2', 'S7'), ('S3', 'S6'), ('S1', 'S8'), ('S4', 'S5')]),  # ordem da chave do Sofascore (posição no chaveamento)
                dict(id='SF', name='Semifinal', legs=1, second_leg_home='best_points',
                     pairs=[('C2:QF', 'C3:QF'), ('C1:QF', 'C4:QF')]),
                dict(id='F', name='Final', legs=2, rule='points_pens', second_leg_home='best_points', pairs=[('W:SF1', 'W:SF2')]),
            ],
            champion_round='F',
        ),
        trees={'main': ['QF', 'SF', 'F']},
        backtest_points=(0, 16, 32, 48, 64, 'QF', 'SF'),
        tiebreak_note='Desempate da primeira fase conforme o regulamento: vitórias, saldo de gols e gols pró; cartões e sorteio não são modelados (empates restantes são sorteados).',
        rule_note=('16 clubes jogam turno único (8 jogos cada); os 8 primeiros vão às quartas e os 2 últimos caem. Quartas (1º x 8º, 2º x 7º, '
                   '3º x 6º, 4º x 5º) e semifinal (melhores campanhas contra as piores) são em jogo único, com mando do melhor colocado; '
                   'empate vai direto aos pênaltis. A final pode ser em jogo único ou ida e volta; em ida e volta vence quem somar mais pontos '
                   'e, empatando, o jogo de volta é decidido nos pênaltis. Fonte: Regulamento Específico do Paulistão A1 2026 da FPF, arts. 9 a 16.'),
    ),
    382: dict(
        season_id=86658,
        name='Campeonato Paranaense',
        regulation_url='https://federacaopr.sfo3.digitaloceanspaces.com/wp-content/uploads/2023/09/19162139/REC-1a-Divisao-2026.pdf',
        spec=dict(
            table=dict(criteria=['points', 'wins', 'goal_diff', 'goals_for', 'h2h_points', 'h2h_goal_diff'], expected_teams=12, games_per_team=6,
                       seed_criteria=['points', 'wins', 'goal_diff', 'goals_for', 'h2h_points', 'h2h_goal_diff'], h2h_two_only=True,
                       advance={'A': 4, 'B': 4}, bottom={'A': [5, 6], 'B': [5, 6]},
                       label='Classificado às quartas'),
            rounds=[
                dict(id='RP', name='Descenso (playoff de rebaixamento)', legs=2, rule='points_gd_pens', second_leg_home='best_points',
                     pairs=[('R1', 'R4'), ('R2', 'R3')], loser_column='relegated', loser_label='Rebaixado'),
                dict(id='QF', name='Quartas de final', legs=2, rule='points_gd_pens', second_leg_home='best_points',
                     pairs=[('B1', 'B4'), ('B2', 'B3'), ('A1', 'A4'), ('A2', 'A3')]),
                dict(id='SF', name='Semifinal', legs=2, rule='points_gd_pens', second_leg_home='best_points',
                     pairs=[('W:QF1', 'W:QF2'), ('W:QF3', 'W:QF4')]),
                dict(id='F', name='Final', legs=2, rule='points_gd_pens', second_leg_home='best_points', pairs=[('W:SF1', 'W:SF2')]),
            ],
            champion_round='F',
        ),
        trees={'relegation': ['RP'], 'main': ['QF', 'SF', 'F']},
        tiebreak_note=('Desempate conforme o RGCP 2026 da FPF, art. 12: vitórias, saldo, gols pró e confronto direto apenas entre dois clubes. '
                       'Cartões e sorteio não são modelados; empates restantes são sorteados nas simulações.'),
        rule_note=('Confrontos de ida e volta (quartas, semifinal, final e descenso): vence quem somar mais pontos nos dois jogos. '
                   'Empatando em pontos, vale o saldo de gols nos dois jogos; persistindo o empate, vão direto aos pênaltis '
                   '(não há prorrogação nem gol fora). A partida de volta é do melhor ranqueado. Fonte: Regulamento Específico da '
                   'Competição 2026 da FPF, arts. 9 a 13.'),
    ),
}


def profile_for(league):
    """Only validated editions; `seasons={id: {...}}` registers explicit overrides."""
    base = PROFILES.get(league.tournament_id)
    if not base:
        return None
    editions = base.get('seasons', {})
    if league.season_id in editions:
        return {**base, **editions[league.season_id], 'season_id': league.season_id}
    return base if league.season_id == base['season_id'] else None


def _events_by_id(tournament_id, season_id):
    """Todos os jogos já guardados do campeonato, indexados por id e separados em fase de pontos x mata-mata."""
    prefix = f'json-round:{tournament_id}:{season_id}:'
    league_phase, by_id = [], {}
    for row in ApiCache.objects.filter(cache_key__startswith=prefix):
        named = ':' in row.cache_key[len(prefix):]
        for event in row.payload if isinstance(row.payload, list) else []:
            if isinstance(event, dict) and 'id' in event:
                by_id[event['id']] = event
                if not named:
                    league_phase.append(event)
    return league_phase, by_id


def _score(event):
    home, away = regular_goals(event.get('homeScore')), regular_goals(event.get('awayScore'))
    return (home, away) if home is not None and away is not None else (None, None)


def _penalties(event):
    return (event.get('homeScore') or {}).get('penalties'), (event.get('awayScore') or {}).get('penalties')


def _group_of(name):
    match = re.search(r'(?:Group|Grupo)\s+([A-Za-z0-9]+)', name or '', re.I)
    return match[1].upper() if match else None


def _known_tie(block, round_spec, index, events):
    """Confronto já formado no chaveamento do Sofascore: par, jogos realizados e vencedor (quando houver)."""
    players = block.get('participants') or []
    if len(players) != 2:
        return None
    ids = [str(p['team']['id']) for p in players]
    if any(i not in index for i in ids):
        return None
    a, b = index[ids[0]], index[ids[1]]
    legs = []
    for event_id in block.get('events') or []:
        event = events.get(event_id)
        if not event or (event.get('status') or {}).get('type') != 'finished':
            continue
        hg, ag = _score(event)
        home, away = (event.get('homeTeam') or {}).get('id'), (event.get('awayTeam') or {}).get('id')
        if hg is None or str(home) not in index or str(away) not in index:
            continue
        legs.append((event.get('startTimestamp') or 0, index[str(home)], index[str(away)], hg, ag, event))
    legs.sort(key=lambda leg: leg[0])
    winner = next((index[str(p['team']['id'])] for p in players if p.get('winner')), None)
    if winner is None and len(legs) == round_spec.get('legs', 1):
        total, points = {a: 0, b: 0}, {a: 0, b: 0}
        for _, h, v, hg, ag, _ in legs:
            total[h] += hg
            total[v] += ag
            points[h] += 3 if hg > ag else 1 if hg == ag else 0
            points[v] += 3 if ag > hg else 1 if hg == ag else 0
        rule = round_spec.get('rule')
        if points[a] != points[b] and rule in ('points_gd_pens', 'points_pens'):
            winner = a if points[a] > points[b] else b
        elif rule != 'points_pens' and total[a] != total[b]:
            winner = a if total[a] > total[b] else b
        else:  # empate pela regra da rodada: pênaltis do último jogo
            hp, ap = _penalties(legs[-1][5])
            if hp is not None and ap is not None and hp != ap:
                winner = legs[-1][1] if hp > ap else legs[-1][2]
    start = legs[0][0] if legs else (block.get('seriesStartDateTimestamp') or 0)
    return dict(pair=(a, b), legs=[(h, v, hg, ag) for _, h, v, hg, ag, _ in legs], leg_times=[leg[0] for leg in legs],
                start=start, winner=winner)


def load_inputs(league):
    """Lê o cache e monta as entradas do simulador. Devolve (inputs, None) ou (None, motivo_da_indisponibilidade)."""
    profile = profile_for(league)
    if not profile:
        return None, 'A projeção deste formato ainda não foi validada para esta temporada.'
    spec = profile['spec']
    standings = ApiCache.objects.filter(cache_key=f'standings:{league.tournament_id}:{league.season_id}').first()
    if not standings or not isinstance(standings.payload, list):
        return None, 'A classificação ainda não foi coletada.'
    teams, index, provider_order = [], {}, {}
    for table in standings.payload:
        group = _group_of(table.get('name'))
        for row in table.get('rows') or []:
            team = row.get('team') or {}
            if team.get('id') is None:
                continue
            index[str(team['id'])] = len(teams)
            provider_order.setdefault(group, []).append((row.get('position') or 99, len(teams)))
            teams.append(dict(team_id=str(team['id']), team_name=team.get('name') or '', group=group, played=0, wins=0, draws=0,
                              losses=0, goals_for=0, goals_against=0, goal_diff=0, points=0))
    if len(teams) < 4 or len(index) != len(teams):
        return None, 'A classificação ainda não tem os grupos do campeonato.'
    if spec['table'].get('expected_teams') and len(teams) != spec['table']['expected_teams']:
        return None, 'A classificação não contém todos os participantes previstos no regulamento.'
    fixed_order = {g: [i for _, i in sorted(pairs)] for g, pairs in provider_order.items()}

    league_events, events = _events_by_id(league.tournament_id, league.season_id)
    results, result_times, remaining = [], [], []
    # Jogo adiado e remarcado aparece duas vezes no Sofascore (o adiado e o disputado): vale o encerrado, senão o mais recente.
    chosen = {}
    for event in sorted(league_events, key=lambda e: e.get('startTimestamp') or 0):
        h, a = index.get(str((event.get('homeTeam') or {}).get('id'))), index.get(str((event.get('awayTeam') or {}).get('id')))
        if h is None or a is None:
            continue
        finished = (event.get('status') or {}).get('type') == 'finished'
        if (h, a) not in chosen or finished or not (chosen[(h, a)].get('status') or {}).get('type') == 'finished':
            chosen[(h, a)] = event
    for (h, a), event in chosen.items():
        hg, ag = _score(event)
        if (event.get('status') or {}).get('type') == 'finished' and hg is not None:
            results.append((h, a, hg, ag))
            result_times.append(event.get('startTimestamp') or 0)
            for side, gf, ga in ((h, hg, ag), (a, ag, hg)):
                row = teams[side]
                row['played'] += 1
                row['wins'] += gf > ga
                row['draws'] += gf == ga
                row['losses'] += gf < ga
                row['goals_for'] += gf
                row['goals_against'] += ga
                row['goal_diff'] += gf - ga
                row['points'] += 3 if gf > ga else 1 if gf == ga else 0
        else:
            remaining.append((h, a))
    if not results and not remaining:
        return None, 'O calendário da fase de grupos ainda não foi coletado.'
    expected_games = spec['table'].get('games_per_team')
    if expected_games:
        from collections import Counter
        scheduled = Counter(side for h, a in [*(result[:2] for result in results), *remaining] for side in (h, a))
        if any(scheduled[i] != expected_games for i in range(len(teams))):
            return None, 'O calendário da primeira fase não está completo conforme o regulamento; a projeção aguarda a coleta das partidas restantes.'

    known = {}
    trees = ApiCache.objects.filter(cache_key=f'cuptrees:{league.tournament_id}:{league.season_id}').first()
    for tree in (trees.payload if trees and isinstance(trees.payload, list) else []):
        kind = 'relegation' if 'relegation' in str(tree.get('name', '')).lower() else 'main'
        for round_info, round_id in zip(sorted(tree.get('rounds') or [], key=lambda r: r.get('order', 0)), profile['trees'].get(kind, [])):
            round_spec = next(r for r in spec['rounds'] if r['id'] == round_id)
            blocks = sorted([b for b in round_info.get('blocks') or [] if b.get('participants')], key=lambda b: b.get('order', 0))
            for number, block in enumerate(blocks, 1):
                tie = _known_tie(block, round_spec, index, events)
                if tie:
                    known[f'{round_id}{number}'] = tie

    stamp = ApiCache.objects.filter(Q(cache_key__in=[f'standings:{league.tournament_id}:{league.season_id}', f'cuptrees:{league.tournament_id}:{league.season_id}'])
                                   | Q(cache_key__startswith=f'json-round:{league.tournament_id}:{league.season_id}:')).aggregate(value=Max('fetched_at'))['value']
    return dict(profile=profile, spec=spec, teams=teams, results=results, result_times=result_times, remaining=remaining, known=known,
                fixed_order=fixed_order, stamp=stamp), None


def rows_from_results(teams, results):
    """Cópia das linhas dos times recalculadas só com `results` (para voltar no tempo no backtest)."""
    rows = [dict(t, played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0, goal_diff=0, points=0) for t in teams]
    for h, a, hg, ag in results:
        for side, gf, ga in ((h, hg, ag), (a, ag, hg)):
            row = rows[side]
            row['played'] += 1
            row['wins'] += gf > ga
            row['draws'] += gf == ga
            row['losses'] += gf < ga
            row['goals_for'] += gf
            row['goals_against'] += ga
            row['goal_diff'] += gf - ga
            row['points'] += 3 if gf > ga else 1 if gf == ga else 0
    return rows


def original_tie_probabilities(data, simulations=2000, seed=21):
    """Probabilidade que o modelo daria ANTES de cada confronto, só com o que se sabia até o primeiro jogo dele: jogos da fase
    de pontos e dos confrontos anteriores com data anterior. Vale para confrontos já iniciados; devolve
    {id: {'first': p do 1º do par avançar, 'second': 1 - p, 'games_before': n}}."""
    spec, teams, known = data['spec'], data['teams'], data['known']
    round_of = {f"{r['id']}{n}": r for r in spec['rounds'] for n in range(1, len(r['pairs']) + 1)}
    knockout = [(ts, h, v, hg, ag, tid) for tid, t in known.items() for (h, v, hg, ag), ts in zip(t['legs'], t.get('leg_times', []))]
    out = {}
    for tid, tie in known.items():
        if not tie['legs'] or tid not in round_of:
            continue
        start = tie.get('start') or 0
        before = [r for r, ts in zip(data['results'], data.get('result_times', [])) if ts < start]
        before += [(h, v, hg, ag) for ts, h, v, hg, ag, other in knockout if ts < start and other != tid]
        rows = rows_from_results(teams, before)
        model = fit_strengths(rows, before)
        round_spec = round_of[tid]
        first_home = tie['legs'][0][0]
        pair = tie['pair']
        other = pair[1] if first_home == pair[0] else pair[0]
        # mando real: em ida e volta quem recebeu a volta é o 1º citado; em jogo único, o mandante do jogo
        a, b = (other, first_home) if round_spec.get('legs', 1) == 2 else (first_home, other)
        spec_real = dict(round_spec, second_leg_home='first')
        rng = random.Random(seed)
        wins = 0
        for _ in range(simulations):
            attack, defense = draw_strengths(model, rng)
            wins += play_tie(rng, model, attack, defense, spec_real, a, b) == pair[0]
        p = wins / simulations
        out[tid] = dict(first=p, second=1 - p, games_before=len(before))
    return out


def forecast_mixed(league):
    data, reason = load_inputs(league)
    if data is None:
        return dict(available=False, reason=reason)
    spec, teams, results, remaining, known = data['spec'], data['teams'], data['results'], data['remaining'], data['known']
    fingerprint = hashlib.sha256(json.dumps([MODEL_VERSION, teams, results, remaining, known, spec], sort_keys=True, default=str).encode()).hexdigest()
    key = f'tournament-forecast:{fingerprint}'
    out = cache.get(key)
    if out is None:
        out = simulate_tournament(teams, results, remaining, spec, known_ties=known, seed=int(fingerprint[:12], 16),
                                  fixed_table=data['fixed_order'] if not remaining else None)
        cache.set(key, out, 300)
    columns = out['columns']
    exact = out['deterministic']
    team_rows = []
    for team, probabilities in zip(teams, out['teams']):
        full = {c['id']: probabilities.get(c['id'], 0.0) for c in columns}
        team_rows.append(dict(team_id=team['team_id'], probabilities=full,
                              certainties={cid: dict(value=value) for cid, value in full.items()} if exact else {}))
    names = {i: t['team_name'] for i, t in enumerate(teams)}
    ties = {tid: [dict(first=names[o['pair'][0]], second=names[o['pair'][1]], probability=o['probability'], advance_first=o['advance_first']) for o in options]
            for tid, options in out['ties'].items()}
    stamp = data['stamp']
    original = cache.get(f'tournament-original:{fingerprint}')
    if original is None:
        original = original_tie_probabilities(data)
        cache.set(f'tournament-original:{fingerprint}', original, 3600)
    tie_results = {tid: dict(original[tid], first=names[data['known'][tid]['pair'][0]], second=names[data['known'][tid]['pair'][1]],
                             winner=names.get(data['known'][tid]['winner']), original_first=original[tid]['first'], original_second=original[tid]['second'])
                   for tid in original}
    return dict(
        available=True, supported=True, mixed=True, columns=columns, teams=team_rows, ties=ties, tie_results=tie_results, model_version=MODEL_VERSION,
        rounds=[dict(id=r['id'], name=r['name'], ties=[f"{r['id']}{n}" for n in range(1, len(r['pairs']) + 1)]) for r in spec['rounds']],
        groups={t['team_id']: t['group'] for t in teams}, team_names={t['team_id']: t['team_name'] for t in teams},
        simulations=out['simulations'], remaining_matches=len(remaining), experimental=True,
        sample_games_min=min(t['played'] for t in teams), sample_games_max=max(t['played'] for t in teams),
        fetched_at=stamp.isoformat() if stamp else None, regulation_url=data['profile'].get('regulation_url'),
        notes=['Estimativas por simulação da fase de grupos e do mata-mata. ' + data['profile']['rule_note'],
               'Nos confrontos já decididos, a probabilidade original é a que o modelo daria antes do primeiro jogo, usando só os resultados anteriores.',
               data['profile'].get('tiebreak_note', 'Os critérios de desempate da tabela dos grupos remetem ao Regulamento Geral (RGCP) e ainda não foram confirmados: usamos pontos, vitórias, saldo e gols pró.'),
               'Modelo experimental, sem validação histórica de calibração. As porcentagens não são garantias.',
               '0% e 100% só aparecem quando o resultado já está definido; caso contrário os extremos aparecem como <0,1% ou >99,9%.'])


def calibration_rows(league, simulations=1500):
    """Pares (probabilidade original do 1º do par avançar, se ele avançou) de cada confronto decidido da temporada."""
    data, _ = load_inputs(league)
    if data is None:
        return []
    original = original_tie_probabilities(data, simulations)
    return [dict(tie=tid, p_first=o['first'], first_won=data['known'][tid]['winner'] == data['known'][tid]['pair'][0])
            for tid, o in original.items() if data['known'][tid]['winner'] is not None]


def backtest(league, *, simulations=1500, checkpoints=(0, 12, 24, 36, 'QF', 'SF')):
    """Volta no tempo numa temporada JÁ ENCERRADA: refaz a projeção com o que se sabia em cada ponto e compara com o que
    aconteceu. `checkpoints`: número de jogos da fase de grupos já disputados, e 'QF'/'SF' = grupos completos e confrontos
    dessas rodadas já decididos. Devolve, por ponto, a probabilidade dada ao desfecho real e o erro de Brier por coluna."""
    data, reason = load_inputs(league)
    if data is None:
        return dict(error=reason)
    spec, teams, results, known = data['spec'], data['teams'], data['results'], data['known']
    checkpoints = data['profile'].get('backtest_points', checkpoints)
    full = simulate_tournament(teams, results, [], spec, known_ties=known, fixed_table=data['fixed_order'], simulations=1)
    if not full['deterministic']:
        return dict(error='A temporada ainda não terminou: não há desfecho real para comparar.')
    actual = full['teams']
    all_games = [(g[0], g[1]) for g in results] + list(data['remaining'])
    rounds = [r['id'] for r in spec['rounds']]
    report = []
    for point in checkpoints:
        if isinstance(point, int):
            seen, pending, usable = results[:point], all_games[point:], {}
        else:
            keep = {'QF': {'RP', 'QF'}, 'SF': {'RP', 'QF', 'SF'}}[point]
            seen, pending = results, [], 
            usable = {tid: v for tid, v in known.items() if tid.rstrip('0123456789') in keep}
        rows = rows_from_results(teams, seen)
        order = data['fixed_order'] if not pending else None
        out = simulate_tournament(rows, seen, pending, spec, known_ties=usable, fixed_table=order, simulations=simulations, seed=11)
        columns = [c['id'] for c in out['columns']]
        brier = {c: sum((out['teams'][i].get(c, 0.0) - actual[i].get(c, 0.0)) ** 2 for i in range(len(teams))) / len(teams) for c in columns}
        champion = next(i for i in range(len(teams)) if actual[i].get('champion') == 1.0)
        report.append(dict(point=point, champion=teams[champion]['team_name'], champion_probability=out['teams'][champion].get('champion', 0.0),
                           brier=brier, brier_mean=sum(brier.values()) / len(brier)))
    return dict(report=report, rounds=rounds)


def summarize_calibration(rows, bins=5):
    """Brier, log-loss e frequência real por faixa de probabilidade. `rows`: [{'p_first', 'first_won'}]. Cada confronto entra
    duas vezes (o 1º e o 2º do par), para as faixas não dependerem de qual time foi citado primeiro."""
    import math
    samples = [(r['p_first'], 1.0 if r['first_won'] else 0.0) for r in rows] + [(1 - r['p_first'], 0.0 if r['first_won'] else 1.0) for r in rows]
    n = len(rows)
    if not n:
        return dict(n=0, brier=0.0, log_loss=0.0, bins=[])
    clip = lambda p: min(max(p, 1e-4), 1 - 1e-4)
    brier = sum((p - y) ** 2 for p, y in samples) / len(samples)
    log_loss = -sum(y * math.log(clip(p)) + (1 - y) * math.log(1 - clip(p)) for p, y in samples) / len(samples)
    buckets = []
    for i in range(bins):
        low, high = i / bins, (i + 1) / bins
        inside = [(p, y) for p, y in samples if low <= p < high or (i == bins - 1 and p == 1.0)]
        buckets.append(dict(low=low, high=high, n=len(inside), mean_p=sum(p for p, _ in inside) / len(inside) if inside else 0.0,
                            rate=sum(y for _, y in inside) / len(inside) if inside else 0.0))
    return dict(n=n, brier=brier, log_loss=log_loss, bins=buckets)
