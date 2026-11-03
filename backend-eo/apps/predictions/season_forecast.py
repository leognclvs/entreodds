"""Monte Carlo for league finishing positions. No HTTP or database access."""
from bisect import bisect_left
from collections import Counter
import math
import random


def poisson_cdf(rate):
    p = math.exp(-rate)
    values, total = [p], p
    for k in range(1, 25):
        p *= rate / k
        total += p
        values.append(total)
    values[-1] = 1.0
    return values


def rank_groups(rows, results, criteria, *, h2h_two_only=False):
    """Resolve tied groups recursively, using the mini-table for direct games."""
    groups = [list(range(len(rows)))]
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
                    head_tables[i] = (head, len(group))
        following = []
        for group in groups:
            if len(group) == 1:
                following.append(group)
                continue
            if criterion.startswith('h2h_'):
                head, original_size = head_tables[group[0]]
                if h2h_two_only and original_size != 2:
                    following.append(group)
                    continue
                key = lambda i: head[i][criterion[4:]]
            else:
                key = lambda i: rows[i][criterion] * (-1 if criterion in ('goals_against',) else 1)
            buckets = {}
            for i in group:
                buckets.setdefault(key(i), []).append(i)
            following.extend(buckets[k] for k in sorted(buckets, reverse=True))
        groups = following
        previous_was_head = criterion.startswith('h2h_')
    return groups


def simulate(standings, results, remaining, columns, criteria, *, simulations=3000, seed=0, h2h_two_only=False):
    rng = random.Random(seed)
    n = len(standings)
    played = sum(s['played'] for s in standings)
    # Six league-average games of shrinkage reduce early-season overconfidence.
    avg = max(.5, sum(s['goals_for'] for s in standings) / max(1, played))
    attack = [(s['goals_for'] + 6 * avg) / (s['played'] + 6) / avg for s in standings]
    defense = [(s['goals_against'] + 6 * avg) / (s['played'] + 6) / avg for s in standings]
    distributions = [(h, a, poisson_cdf(min(5, max(.15, avg * 1.12 * attack[h] * defense[a]))),
                      poisson_cdf(min(5, max(.15, avg / 1.12 * attack[a] * defense[h])))) for h, a in remaining]
    totals = [Counter() for _ in standings]
    unresolved = 0
    count = simulations if remaining else 1
    for _ in range(count):
        rows = [dict(s, away_goals=sum(ag for h, a, hg, ag in results if a == i)) for i, s in enumerate(standings)]
        games = list(results)
        for h, a, hc, ac in distributions:
            hg, ag = bisect_left(hc, rng.random()), bisect_left(ac, rng.random())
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
                share = len(slots.intersection(column['positions'])) / len(group)
                for i in group:
                    totals[i][column['id']] += share
            position += len(group)
    return [{k: v / count for k, v in total.items()} for total in totals], unresolved


def mathematical_certainties(standings, results, remaining, columns, criteria, *, h2h_two_only=False):
    """Safe outer bounds, independent of simulations and their score cutoff.

    Treat a tie as potentially going either way unless the next criterion is
    wins and its worst/best bounds decide it. This intentionally leaves some
    provable cases unclassified rather than making a false certainty claim.
    """
    n = len(standings)
    games_left = Counter(side for h, a in remaining for side in (h, a))
    minimum = [s['points'] for s in standings]
    maximum = [s['points'] + 3 * games_left[i] for i, s in enumerate(standings)]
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
