"""Monte Carlo for league finishing positions. No HTTP or database access."""
from collections import Counter
import math
import random

MODEL_VERSION = '6-live-conditioned-finished-qualification-ties'
PROOFS_VERSION = '2-consistent-fixture-bounds'
PRIOR_GAMES = 6


def poisson_cdf(rate):
    p = math.exp(-rate)
    values, total = [p], p
    for k in range(1, 25):
        p *= rate / k
        total += p
        values.append(total)
    values[-1] = 1.0
    return values


def fit_strengths(standings, results):
    """Approximate Gamma-Poisson posteriors, adjusted for observed opponents.

    Opponent exposures use regularized iterative means; posterior draws are
    independent approximations, not a calibrated joint posterior. A draw is
    held for a whole simulated season so uncertainty does not average away.
    """
    played = sum(s['played'] for s in standings)
    average = max(.5, sum(s['goals_for'] for s in standings) / played) if played else 1.35
    home_goals = sum(hg for h, a, hg, ag in results)
    away_goals = sum(ag for h, a, hg, ag in results)
    prior_goals = PRIOR_GAMES * average
    home_factor = min(1.4, max(.8, math.sqrt((home_goals + prior_goals * 1.12) / (away_goals + prior_goals / 1.12))))
    attack_shapes = [s['goals_for'] + prior_goals for s in standings]
    defense_shapes = [s['goals_against'] + prior_goals for s in standings]
    rates = [prior_goals + s['played'] * average for s in standings]
    attack = [shape / rate for shape, rate in zip(attack_shapes, rates)]
    defense = [shape / rate for shape, rate in zip(defense_shapes, rates)]
    attack_rates, defense_rates = rates[:], rates[:]
    appearances = Counter(side for h, a, hg, ag in results for side in (h, a))
    for _ in range(16):
        # Unspecified opponents (pure-engine callers) retain league-average exposure.
        attack_rates = [prior_goals + max(0, s['played'] - appearances[i]) * average for i, s in enumerate(standings)]
        defense_rates = attack_rates[:]
        for h, a, hg, ag in results:
            attack_rates[h] += average * home_factor * defense[a]
            attack_rates[a] += average / home_factor * defense[h]
            defense_rates[h] += average / home_factor * attack[a]
            defense_rates[a] += average * home_factor * attack[h]
        attack = [(.5 * old + .5 * shape / rate) for old, shape, rate in zip(attack, attack_shapes, attack_rates)]
        defense = [(.5 * old + .5 * shape / rate) for old, shape, rate in zip(defense, defense_shapes, defense_rates)]
    return dict(average=average, home_factor=home_factor, attack_shapes=attack_shapes,
                defense_shapes=defense_shapes, attack_rates=attack_rates, defense_rates=defense_rates)


def draw_strengths(model, rng):
    return ([rng.gammavariate(shape, 1 / rate) for shape, rate in zip(model['attack_shapes'], model['attack_rates'])],
            [rng.gammavariate(shape, 1 / rate) for shape, rate in zip(model['defense_shapes'], model['defense_rates'])])


def sample_goals(rng, rate):
    # Direct Poisson sampling avoids rebuilding a CDF for every posterior draw.
    if rate <= 0:
        return 0
    limit, product, count = math.exp(min(5, rate) * -1), 1.0, 0
    while product > limit:
        product *= rng.random()
        count += 1
    # Very small positive rates round exp(-rate) to 1: the loop then has no
    # iterations, which still represents zero goals rather than minus one.
    return max(0, count - 1)


def rank_groups(rows, results, criteria, *, h2h_two_only=False, h2h_requires_complete=False,
                h2h_goal_diff_requires_complete=False, away_goals_requires_complete=False):
    """Resolve tied groups recursively, using the mini-table for direct games."""
    groups = [list(range(len(rows)))]
    needs_complete = h2h_requires_complete or h2h_goal_diff_requires_complete or away_goals_requires_complete
    played_pairs = Counter((h, a) for h, a, _, _ in results) if needs_complete else {}
    def complete(group):
        return all(played_pairs.get((h, a), 0) >= 1 for h in group for a in group if h != a)
    head_tables = {}
    previous_was_head = False
    for criterion in criteria:
        if not criterion.startswith('h2h_'):
            head_tables = {}
        elif not previous_was_head:
            # Consecutive head-to-head criteria share the original mini-table,
            # even when an earlier criterion splits a multi-club tie.
            head_tables = {}
            for group in groups:
                head = {i: dict(points=0, goal_diff=0, goals_for=0, away_goals=0) for i in group}
                for h, a, hg, ag in results:
                    if h in head and a in head:
                        head[h]['points'] += 3 if hg > ag else 1 if hg == ag else 0
                        head[a]['points'] += 3 if ag > hg else 1 if hg == ag else 0
                        head[h]['goal_diff'] += hg - ag
                        head[a]['goal_diff'] += ag - hg
                        head[h]['goals_for'] += hg
                        head[a]['goals_for'] += ag
                        head[a]['away_goals'] += ag
                for i in group:
                    head_tables[i] = (head, len(group), complete(group) if needs_complete else True)
        following = []
        for group in groups:
            if len(group) == 1:
                following.append(group)
                continue
            if criterion.startswith('h2h_'):
                head, original_size, completed = head_tables[group[0]]
                if h2h_two_only and original_size != 2:
                    following.append(group)
                    continue
                if not completed and (h2h_requires_complete or (h2h_goal_diff_requires_complete and criterion == 'h2h_goal_diff')):
                    following.append(group)
                    continue
                key = lambda i: head[i][criterion[4:]]
            else:
                if criterion == 'away_goals' and away_goals_requires_complete and not complete(group):
                    following.append(group)
                    continue
                key = lambda i: rows[i][criterion] * (-1 if criterion in ('goals_against',) else 1)
            buckets = {}
            for i in group:
                buckets.setdefault(key(i), []).append(i)
            following.extend(buckets[k] for k in sorted(buckets, reverse=True))
        groups = following
        previous_was_head = criterion.startswith('h2h_')
    return groups


def simulation_count(standings, results, remaining, criteria, *, simulations=3000, h2h_two_only=False, resolver=None):
    """Completed fixtures do not settle unresolved ties in dependent allocations."""
    if remaining:
        return simulations
    if resolver:
        fixed = [dict(s, away_goals=sum(ag for h, a, hg, ag in results if a == i)) for i, s in enumerate(standings)]
        if any(len(group) > 1 for group in rank_groups(fixed, results, criteria, h2h_two_only=h2h_two_only)):
            return simulations
    return 1


def simulate(standings, results, remaining, columns, criteria, *, simulations=3000, seed=0, h2h_two_only=False, live_games=None, resolver=None):
    """`resolver` (opcional): objeto chamável `resolver(order) -> {id_da_coluna: {índices}}` com atributo `ids`; as colunas com esses ids
    não usam faixas fixas de posição, e sim a regra aplicada à tabela final de cada simulação (ex.: vagas que dependem de títulos em outras
    competições). Empates remanescentes, nesse caso, são desfeitos por sorteio (sem sorteio quando não há `resolver`)."""
    rng = random.Random(seed)
    policy_ids = set(getattr(resolver, 'ids', ())) if resolver else set()
    model = fit_strengths(standings, results)
    totals = [Counter() for _ in standings]
    for total in totals:
        for column_id in policy_ids:
            total[column_id] += 0   # todo time tem a chave (0 quando nunca entra): a tela mostra '—' para chave ausente
    unresolved = 0
    count = simulation_count(standings, results, remaining, criteria, simulations=simulations,
                             h2h_two_only=h2h_two_only, resolver=resolver)
    for _ in range(count):
        attack, defense = draw_strengths(model, rng)
        rows = [dict(s, away_goals=sum(ag for h, a, hg, ag in results if a == i)) for i, s in enumerate(standings)]
        games = list(results)
        for h, a in remaining:
            live = (live_games or {}).get((h, a))
            fraction = max(0, min(1.5, live['remaining_minutes'] / 90)) if live else 1
            home_rate = min(5, max(.15, model['average'] * model['home_factor'] * attack[h] * defense[a]))
            away_rate = min(5, max(.15, model['average'] / model['home_factor'] * attack[a] * defense[h]))
            hg = (live['home_score'] if live else 0) + sample_goals(rng, home_rate * fraction)
            ag = (live['away_score'] if live else 0) + sample_goals(rng, away_rate * fraction)
            games.append((h, a, hg, ag))
            for side, gf, ga in ((h, hg, ag), (a, ag, hg)):
                row = rows[side]
                row['points'] += 3 if gf > ga else 1 if gf == ga else 0
                row['wins'] += gf > ga
                row['goals_for'] += gf
                row['goals_against'] += ga
                row['goal_diff'] += gf - ga
            rows[a]['away_goals'] += ag
        groups = rank_groups(rows, games, criteria, h2h_two_only=h2h_two_only)
        position = 1
        for group in groups:
            slots = set(range(position, position + len(group)))
            if len(group) > 1:
                unresolved += 1
            for column in columns:
                if column['id'] in policy_ids:
                    continue
                share = len(slots.intersection(column['positions'])) / len(group)
                for i in group:
                    totals[i][column['id']] += share
            position += len(group)
        if resolver:
            order = []
            for group in groups:
                group = list(group)
                rng.shuffle(group)
                order.extend(group)
            for column_id, members in resolver(order).items():
                for i in members:
                    totals[i][column_id] += 1
    return [{k: v / count for k, v in total.items()} for total in totals], unresolved


def remaining_point_limits(standings, remaining):
    """Individual ceilings; teams cannot all attain these at the same time."""
    games = Counter(side for h, a in remaining for side in (h, a))
    return [dict(games_remaining=games[i], points_current=s['points'],
                 points_remaining=3 * games[i], points_maximum=s['points'] + 3 * games[i])
            for i, s in enumerate(standings)]


def worst_position_by_fixtures(standings, remaining, index, *, use_wins=True, max_coupled=10):
    """Pior posição final possível de `index`, considerando COMBINAÇÕES de resultados entre os jogos restantes (que as cotas de pontos de
    `mathematical_certainties` ignoram). `index` perde tudo; quem o enfrenta vence; empate em pontos (e em vitórias, se `use_wins`) conta contra
    ele (saldo de gols/demais critérios não são previsíveis). Jogos entre dois clubes que ainda podem alcançá-lo são enumerados (3 resultados);
    nos demais, o clube que ainda pode alcançá-lo vence. Devolve None se houver jogos acoplados demais para enumerar."""
    import itertools
    n = len(standings)
    pts = [r['points'] for r in standings]
    wins = [r.get('wins', 0) for r in standings] if use_wins else [0] * n
    sx, wx = pts[index], wins[index]
    p, w = list(pts), list(wins)
    for h, a in remaining:
        if index in (h, a):
            o = a if h == index else h
            p[o] += 3
            w[o] += 1
    def already(i):
        return p[i] > sx or (p[i] == sx and w[i] >= wx)
    def ceiling(i):
        return p[i] + 3 * sum(1 for h, a in remaining if i in (h, a) and index not in (h, a))
    def open_(i):
        return i != index and not already(i) and ceiling(i) >= sx
    coupled = []
    for h, a in remaining:
        if index in (h, a):
            continue
        oh, oa = open_(h), open_(a)
        if oh and oa:
            coupled.append((h, a))
        elif oh:
            p[h] += 3
            w[h] += 1
        elif oa:
            p[a] += 3
            w[a] += 1
    if len(coupled) > max_coupled:
        return None
    worst = 0
    for outcome in itertools.product((0, 1, 2), repeat=len(coupled)):
        pp, ww = list(p), list(w)
        for (h, a), r in zip(coupled, outcome):
            if r == 0:
                pp[h] += 3
                ww[h] += 1
            elif r == 1:
                pp[h] += 1
                pp[a] += 1
            else:
                pp[a] += 3
                ww[a] += 1
        above = sum(1 for i in range(n) if i != index and (pp[i] > sx or (pp[i] == sx and ww[i] >= wx)))
        worst = max(worst, above + 1)
    return worst


def best_position_by_fixtures(standings, remaining, index, *, use_wins=True, max_coupled=10):
    """Melhor posição final possível de `index` considerando combinações de resultados: ele vence tudo, quem o enfrenta perde; empate em pontos
    (e em vitórias) conta a favor dele (otimista); clubes que já estão à frente ficam à frente; entre dois clubes que ainda podem alcançá-lo os
    resultados são enumerados, e nos demais jogos quem ainda pode alcançá-lo perde. Devolve None se houver jogos acoplados demais."""
    import itertools
    n = len(standings)
    pts = [r['points'] for r in standings]
    wins = [r.get('wins', 0) for r in standings] if use_wins else [0] * n
    p, w = list(pts), list(wins)
    for h, a in remaining:
        if index in (h, a):
            if h == index:
                p[h] += 3
                w[h] += 1
            else:
                p[a] += 3
                w[a] += 1
    sx, wx = p[index], w[index]

    def ahead(i, pp, ww):
        return pp[i] > sx or (pp[i] == sx and ww[i] > wx)

    def ceiling(i):
        return p[i] + 3 * sum(1 for h, a in remaining if i in (h, a) and index not in (h, a))

    def open_(i):
        return i != index and not ahead(i, p, w) and ceiling(i) >= sx
    coupled = [(h, a) for h, a in remaining if index not in (h, a) and open_(h) and open_(a)]
    if len(coupled) > max_coupled:
        return None
    best = n
    for outcome in itertools.product((0, 1, 2), repeat=len(coupled)):
        pp, ww = list(p), list(w)
        for (h, a), r in zip(coupled, outcome):
            if r == 0:
                pp[h] += 3
                ww[h] += 1
            elif r == 1:
                pp[h] += 1
                pp[a] += 1
            else:
                pp[a] += 3
                ww[a] += 1
        best = min(best, sum(1 for i in range(n) if i != index and ahead(i, pp, ww)) + 1)
    return best


def refine_with_fixtures(standings, remaining, columns, certainties, criteria):
    """Refina limites das provas existentes e acrescenta provas de 0%/100% por combinação de
    resultados (quem joga contra quem). Só vale com pontos e vitórias como 1º e 2º critérios. `certainties`: lista (um dict por clube)."""
    if list(criteria[:2]) != ['points', 'wins']:
        return certainties
    for i, proofs in enumerate(certainties):
        best = best_position_by_fixtures(standings, remaining, i)
        worst = worst_position_by_fixtures(standings, remaining, i)
        if best is None or worst is None:
            continue
        # As provas individuais continuam válidas, mas seus limites mais largos
        # não podem sobreviver nos tooltips após considerar os confrontos.
        for proof in proofs.values():
            best = max(best, proof['best_position'])
            worst = min(worst, proof['worst_position'])
        for proof in proofs.values():
            proof.update(best_position=best, worst_position=worst,
                         reason=f'Considerando os confrontos restantes e os critérios de desempate, a posição final só pode ficar entre {best}º e {worst}º; esta faixa comprova o resultado desta coluna.')
        span = set(range(best, worst + 1))
        for column in columns:
            if column['id'] in proofs or 'positions' not in column:
                continue
            target = set(column['positions'])
            if not target & span:
                value, why = 0, 'não alcança nenhuma das posições desta coluna'
            elif span <= target:
                value, why = 1, 'termina sempre dentro das posições desta coluna'
            else:
                continue
            proofs[column['id']] = dict(value=value, best_position=best, worst_position=worst,
                                        reason=f'Considerando quem joga contra quem (perder tudo com os adversários favoráveis, ou vencer tudo com os adversários desfavoráveis), a posição final só pode ficar entre {best}º e {worst}º e {why}.')
    return certainties


def mathematical_certainties(standings, results, remaining, columns, criteria, *, h2h_two_only=False):
    """Safe outer bounds, independent of simulations and their score cutoff.

    Treat a tie as potentially going either way unless the next criterion is
    wins and its worst/best bounds decide it. This intentionally leaves some
    provable cases unclassified rather than making a false certainty claim.
    """
    n = len(standings)
    limits = remaining_point_limits(standings, remaining)
    games_left = [item['games_remaining'] for item in limits]
    minimum = [item['points_current'] for item in limits]
    maximum = [item['points_maximum'] for item in limits]
    def definitely_above(i, j):
        if minimum[i] != maximum[j]:
            return minimum[i] > maximum[j]
        return len(criteria) > 1 and criteria[:2] == ['points', 'wins'] and standings[i]['wins'] > standings[j]['wins'] + games_left[j]
    bounds = [(1 + sum(definitely_above(j, i) for j in range(n) if j != i),
               n - sum(definitely_above(i, j) for j in range(n) if j != i)) for i in range(n)]
    if not remaining:
        # Only the verified prefix of tiebreakers may prove a final position.
        fixed = [dict(s, away_goals=sum(ag for h, a, hg, ag in results if a == i)) for i, s in enumerate(standings)]
        position = 1
        for group in rank_groups(fixed, results, criteria, h2h_two_only=h2h_two_only):
            for i in group:
                bounds[i] = (position, position + len(group) - 1)
            position += len(group)
    proofs = []
    for i, (best, worst) in enumerate(bounds):
        possible = set(range(best, worst + 1))
        team_proofs = {}
        for column in columns:
            target = set(column['positions'])
            value = 1 if possible <= target else 0 if possible.isdisjoint(target) else None
            if value is not None:
                team_proofs[column['id']] = dict(value=value, best_position=best, worst_position=worst,
                    reason=f"Com os resultados e ajustes atuais, a posição final só pode ficar entre {best}º e {worst}º; pontos possíveis: {minimum[i]} a {maximum[i]}.")
        proofs.append(team_proofs)
    return proofs
