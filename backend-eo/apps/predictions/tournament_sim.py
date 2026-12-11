"""Monte Carlo de torneios com fase de pontos/grupos seguida de mata-mata. Sem HTTP nem banco.

Reaproveita as forças dos times do motor de ligas (`season_forecast`): ataque/defesa Gamma-Poisson, sorteadas uma vez por
temporada simulada. A especificação do formato (`spec`) descreve a fase de tabela e as rodadas do mata-mata:

    spec = {
        'table': {'criteria': ['points', 'wins', 'goal_diff', 'goals_for'],
                  'advance': {'A': 4, 'B': 4},          # quantos de cada grupo (chave None = tabela única)
                  'seed_criteria': ['points', 'wins', 'goal_diff', 'goals_for'],
                  'label': 'Classificado às quartas'},
        'rounds': [
            {'id': 'QF', 'name': 'Quartas de final', 'legs': 2, 'rule': 'aggregate_pens', 'extra_time': False,
             'second_leg_home': 'first',                  # o 1º citado do par joga a volta em casa
             'pairs': [('A1', 'B4'), ('B2', 'A3'), ...]}, # fichas: 'A1' (posição no grupo), 'S3' (3º melhor
                                                          # classificado geral), 'W:QF1' (vencedor do confronto QF1)
            ...
        ],
    }

Cada confronto recebe o id `<rodada>` + número (QF1, QF2…) na ordem de `pairs`.
"""
import random
from collections import Counter

from .season_forecast import draw_strengths, fit_strengths, rank_groups, sample_goals

MODEL_VERSION = 'tournament-2-known-home-and-campaign'
EXTRA_TIME_SCALE = 0.3  # 30 min = 1/3 do jogo, reduzido ~10% pelo cansaço
PENALTY_TILT_MAX = 0.03  # pênaltis são quase sorteio: a vantagem do mais forte é limitada a 3 pontos percentuais
DEFAULT_CRITERIA = ['points', 'wins', 'goal_diff', 'goals_for']


def _rates(model, attack, defense, home, away, neutral):
    factor = 1.0 if neutral else model['home_factor']
    return (min(5, max(.15, model['average'] * factor * attack[home] * defense[away])),
            min(5, max(.15, model['average'] / factor * attack[away] * defense[home])))


def _penalty_winner(rng, attack, defense, a, b):
    ra, rb = attack[a] / defense[a], attack[b] / defense[b]
    tilt = max(-PENALTY_TILT_MAX, min(PENALTY_TILT_MAX, .5 * (ra - rb) / (ra + rb)))
    return a if rng.random() < .5 + tilt else b


def leg_order(tie, a, b):
    """[(mandante, visitante)] de cada jogo do confronto `a` x `b`."""
    if tie.get('legs', 1) == 1:
        return [(a, b)]
    return [(b, a), (a, b)] if tie.get('second_leg_home', 'first') in ('first', 'best_points') else [(a, b), (b, a)]


def play_tie(rng, model, attack, defense, tie, a, b, known_legs=(), points_out=None, games_out=None):
    """Vencedor (`a` ou `b`) de um confronto. `known_legs` = jogos já realizados [(h, a, hg, ag)], na ordem dos jogos.
    `points_out` (dict opcional) recebe os pontos de cada time nos jogos do confronto (3/1/0), usados para o mando da volta."""
    order = leg_order(tie, a, b)
    if known_legs:
        home, away = known_legs[0][:2]
        order = [(home, away), (away, home)] if len(order) == 2 else [(home, away)]
    neutral = bool(tie.get('neutral'))
    scores = {a: 0, b: 0}
    points = {a: 0, b: 0}
    last_home = last_away = None
    for index, (home, away) in enumerate(order):
        if index < len(known_legs):
            home, away, hg, ag = known_legs[index]
        else:
            home_rate, away_rate = _rates(model, attack, defense, home, away, neutral)
            hg, ag = sample_goals(rng, home_rate), sample_goals(rng, away_rate)
        if games_out is not None:
            games_out.append((home, away, hg, ag))
        scores[home] += hg
        scores[away] += ag
        points[home] += 3 if hg > ag else 1 if hg == ag else 0
        points[away] += 3 if ag > hg else 1 if hg == ag else 0
        last_home, last_away = home, away
    if points_out is not None:
        points_out[a], points_out[b] = points[a], points[b]
    rule = tie.get('rule', 'aggregate_pens')
    if tie.get('legs', 1) == 2 and rule in ('points_gd_pens', 'points_pens'):
        if points[a] != points[b]:
            return a if points[a] > points[b] else b
        if rule == 'points_pens':  # empate em pontos: vai direto aos pênaltis, sem olhar o saldo
            return _penalty_winner(rng, attack, defense, a, b)
    if scores[a] != scores[b]:
        return a if scores[a] > scores[b] else b
    if tie.get('extra_time') and (tie.get('legs', 1) == 1 or rule == 'aggregate_et_pens'):
        home_rate, away_rate = _rates(model, attack, defense, last_home, last_away, neutral)
        scores[last_home] += sample_goals(rng, home_rate * EXTRA_TIME_SCALE)
        scores[last_away] += sample_goals(rng, away_rate * EXTRA_TIME_SCALE)
        if scores[a] != scores[b]:
            return a if scores[a] > scores[b] else b
    return _penalty_winner(rng, attack, defense, a, b)


def _rank_partition(rows, games, members, criteria, rng, *, h2h_two_only=False):
    """Ordena `members` (índices globais) pela tabela; empates não resolvidos são sorteados."""
    local = {g: i for i, g in enumerate(members)}
    sub_rows = [rows[g] for g in members]
    sub_games = [(local[h], local[a], hg, ag) for h, a, hg, ag in games if h in local and a in local]
    ordered = []
    for group in rank_groups(sub_rows, sub_games, criteria, h2h_two_only=h2h_two_only):
        group = list(group)
        rng.shuffle(group)
        ordered.extend(members[i] for i in group)
    return ordered


def _resolve(token, table, seeds, winners, bottom=()):
    if isinstance(token, int):
        return token
    if token.startswith('R'):
        return bottom[int(token[1:]) - 1]
    if token.startswith('W:'):
        return winners[token[2:]]
    if token.startswith('S'):
        return seeds[int(token[1:]) - 1]
    return table[token[0]][int(token[1:]) - 1]


def simulate_tournament(teams, results, remaining, spec, *, known_ties=None, fixed_table=None, simulations=3000, seed=0):
    """`teams`: linhas da classificação (mesma ordem dos índices usados em `results`/`remaining`), cada uma com `group`
    (rótulo do grupo ou None). `results`: jogos encerrados da fase de tabela [(h, a, hg, ag)]. `remaining`: jogos
    restantes [(h, a)]. `known_ties`: {id: {'pair': (a, b), 'legs': [(h, a, hg, ag)...], 'winner': idx|None}}.
    `fixed_table`: {grupo: [índices em ordem]} oficial, usado quando a fase de tabela já acabou (evita divergir do desempate
    oficial). Devolve {'teams': [probabilidades por time], 'columns': [...], 'ties': {...}, 'simulations': n}."""
    rng = random.Random(seed)
    known_ties = known_ties or {}
    table_spec = spec['table']
    criteria = table_spec.get('criteria') or DEFAULT_CRITERIA
    seed_criteria = table_spec.get('seed_criteria') or DEFAULT_CRITERIA
    model = fit_strengths(teams, results)
    members = {}
    for i, team in enumerate(teams):
        members.setdefault(team.get('group'), []).append(i)
    rounds = spec['rounds']
    tie_ids = {r['id']: [f"{r['id']}{n}" for n in range(1, len(r['pairs']) + 1)] for r in rounds}
    relegation = table_spec.get('relegation') or 0
    reach = [Counter() for _ in teams]
    pair_stats = {}
    decided = not remaining and all(t.get('winner') is not None for t in known_ties.values()) and len(known_ties) == sum(len(r['pairs']) for r in rounds)
    count = 1 if decided else simulations

    for _ in range(count):
        attack, defense = draw_strengths(model, rng)
        rows = [dict(t, away_goals=sum(ag for h, a, hg, ag in results if a == i)) for i, t in enumerate(teams)]
        games = list(results)
        for h, a in remaining:
            home_rate, away_rate = _rates(model, attack, defense, h, a, False)
            hg, ag = sample_goals(rng, home_rate), sample_goals(rng, away_rate)
            games.append((h, a, hg, ag))
            for side, gf, ga in ((h, hg, ag), (a, ag, hg)):
                row = rows[side]
                row['points'] += 3 if gf > ga else 1 if gf == ga else 0
                row['wins'] += gf > ga
                row['goals_for'] += gf
                row['goals_against'] += ga
                row['goal_diff'] += gf - ga
            rows[a]['away_goals'] += ag
        table = fixed_table if fixed_table else {group: _rank_partition(rows, games, ids, criteria, rng, h2h_two_only=table_spec.get('h2h_two_only', False)) for group, ids in members.items()}
        qualified = []
        for group, take in (table_spec.get('advance') or {}).items():
            qualified.extend(table[group][:take])
        for i in qualified:
            reach[i]['qualify'] += 1
        seeds = _rank_partition(rows, games, qualified, seed_criteria, rng, h2h_two_only=table_spec.get('h2h_two_only', False))
        pool = [table[g][p - 1] for g, positions in (table_spec.get('bottom') or {}).items() for p in positions]
        bottom = _rank_partition(rows, games, pool, seed_criteria, rng, h2h_two_only=table_spec.get('h2h_two_only', False))
        # Regulations compare the complete campaign, including the knockout
        # games already played, when deciding the next pairing and home leg.
        campaign = [dict(row) for row in rows]
        campaign_games = list(games)
        def campaign_order(ids):
            return _rank_partition(campaign, campaign_games, list(ids), seed_criteria, rng, h2h_two_only=table_spec.get('h2h_two_only', False))
        for ids in table.values():
            for i in ids[len(ids) - relegation:] if relegation else ():
                reach[i]['relegated'] += 1

        round_campaign_orders = {}
        def token(t):
            if isinstance(t, str) and t.startswith('C') and ':' in t:  # 'C2:QF' = 2º de melhor campanha entre os vencedores de QF
                n, round_id = t[1:].split(':')
                if round_id not in round_campaign_orders:
                    round_campaign_orders[round_id] = campaign_order(winners[x] for x in tie_ids[round_id])
                ranked = round_campaign_orders[round_id]
                return ranked[int(n) - 1]
            return _resolve(t, table, seeds, winners, bottom)
        winners = {}
        for round_spec in rounds:
            for number, (left, right) in enumerate(round_spec['pairs'], 1):
                tie_id = f"{round_spec['id']}{number}"
                known = known_ties.get(tie_id)
                a, b = known['pair'] if known else (token(left), token(right))
                if not known and round_spec.get('second_leg_home') == 'best_points':
                    a, b = campaign_order((a, b))
                reach[a][f"r:{round_spec['id']}"] += 1
                reach[b][f"r:{round_spec['id']}"] += 1
                tie_games = []
                if known and known.get('winner') is not None:
                    winner = known['winner']
                    for h, v, hg, ag in known.get('legs', ()):
                        tie_games.append((h, v, hg, ag))
                else:
                    winner = play_tie(rng, model, attack, defense, round_spec, a, b, (known or {}).get('legs', ()), games_out=tie_games)
                campaign_games.extend(tie_games)
                for h, v, hg, ag in tie_games:
                    for team, gf, ga in ((h, hg, ag), (v, ag, hg)):
                        row = campaign[team]
                        row['points'] += 3 if gf > ga else int(gf == ga)
                        row['wins'] += int(gf > ga)
                        row['goals_for'] += gf
                        row['goals_against'] += ga
                        row['goal_diff'] += gf - ga
                    campaign[v]['away_goals'] += ag
                winners[tie_id] = winner
                if round_spec.get('loser_column'):
                    reach[b if winner == a else a][round_spec['loser_column']] += 1
                entry = pair_stats.setdefault(tie_id, {}).setdefault((a, b), [0, 0])
                entry[0] += 1
                entry[1] += winner == a
        reach[winners[f"{spec.get('champion_round', rounds[-1]['id'])}1"]]['champion'] += 1

    columns = [dict(id='qualify', label=table_spec.get('label', 'Classificado ao mata-mata'), kind='qualify')]
    columns += [dict(id=f"r:{r['id']}", label=f"Disputa: {r['name']}", kind='round') for r in rounds if not r.get('loser_column')]
    columns.append(dict(id='champion', label='Campeão', kind='champion'))
    if relegation and not any(r.get('loser_column') == 'relegated' for r in rounds):
        columns.append(dict(id='relegated', label=table_spec.get('relegation_label', 'Rebaixado'), kind='relegated'))
    columns += [dict(id=r['loser_column'], label=r.get('loser_label', 'Eliminado'), kind='relegated') for r in rounds if r.get('loser_column')]
    output_teams = [{key: value / count for key, value in counter.items()} for counter in reach]
    ties = {}
    for tie_id, pairs in pair_stats.items():
        ties[tie_id] = [dict(pair=list(pair), probability=seen / count, advance_first=wins / seen)
                        for pair, (seen, wins) in sorted(pairs.items(), key=lambda kv: -kv[1][0])[:6]]
    return dict(teams=output_teams, columns=columns, ties=ties, simulations=count, model_version=MODEL_VERSION,
                deterministic=decided)
