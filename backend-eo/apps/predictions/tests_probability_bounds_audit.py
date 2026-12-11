"""Exhaustive outcome checks of 0%/100% proofs in small valid leagues."""
from itertools import combinations, product
import random

from django.test import SimpleTestCase
from .season_forecast import mathematical_certainties, refine_with_fixtures


class ProbabilityBoundsAuditTests(SimpleTestCase):
    def test_certainties_hold_for_every_outcome_of_small_leagues(self):
        rng = random.Random(2627)
        pairs = list(combinations(range(4), 2))
        columns = [dict(id='title', positions=[1]), dict(id='top2', positions=[1, 2]), dict(id='drop', positions=[3, 4])]
        for case in range(60):
            remaining = rng.sample(pairs, rng.randrange(7))
            results = [(h, a, rng.randrange(4), rng.randrange(4)) for h, a in pairs if (h, a) not in remaining]
            rows = [dict(points=0, wins=0, played=0, goals_for=0, goals_against=0, goal_diff=0) for _ in range(4)]
            for h, a, hg, ag in results:
                for i, gf, ga in ((h, hg, ag), (a, ag, hg)):
                    rows[i]['points'] += 3 if gf > ga else int(gf == ga)
                    rows[i]['wins'] += int(gf > ga)
                    rows[i]['played'] += 1
            proofs = mathematical_certainties(rows, results, remaining, columns, ['points', 'wins'])
            refine_with_fixtures(rows, remaining, columns, proofs, ['points', 'wins'])
            for outcome in product((0, 1, 2), repeat=len(remaining)):
                points = [r['points'] for r in rows]
                wins = [r['wins'] for r in rows]
                for (h, a), result in zip(remaining, outcome):
                    if result == 0:
                        points[h] += 3
                        wins[h] += 1
                    elif result == 2:
                        points[a] += 3
                        wins[a] += 1
                    else:
                        points[h] += 1
                        points[a] += 1
                for i, team_proofs in enumerate(proofs):
                    greater = sum((points[j], wins[j]) > (points[i], wins[i]) for j in range(4) if j != i)
                    equal = sum((points[j], wins[j]) == (points[i], wins[i]) for j in range(4) if j != i)
                    possible = set(range(greater + 1, greater + equal + 2))
                    for column in columns:
                        proof = team_proofs.get(column['id'])
                        if proof is not None:
                            target = set(column['positions'])
                            self.assertTrue(possible <= target if proof['value'] else possible.isdisjoint(target),
                                            (case, remaining, outcome, i, column['id'], proof, possible))
