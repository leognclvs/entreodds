from django.test import SimpleTestCase
from .season_forecast import simulate, rank_groups, mathematical_certainties


def row(points=0, wins=0, gf=0, ga=0, played=0):
    return dict(points=points, wins=wins, goals_for=gf, goals_against=ga, goal_diff=gf-ga, played=played)


class SeasonSimulationTests(SimpleTestCase):
    def test_relegation_is_proved_before_the_last_games(self):
        rows = [row(p) for p in [60, 55, 50, 45, 20, 10]]
        remaining = [(0, 1), (2, 3), (4, 5)]
        columns = [{'id': 'drop', 'positions': [5, 6]}, {'id': 'title', 'positions': [1]}]
        proofs = mathematical_certainties(rows, [], remaining, columns, ['points', 'wins'])
        self.assertEqual(proofs[4]['drop']['value'], 1)
        self.assertEqual(proofs[5]['drop']['value'], 1)
        self.assertEqual(proofs[5]['title']['value'], 0)
        self.assertEqual(proofs[0]['drop']['value'], 0)
        self.assertEqual(proofs[0]['title']['value'], 1)

    def test_points_tie_with_variable_goal_difference_is_not_certainty(self):
        proofs = mathematical_certainties([row(3), row(0)], [], [(0, 1)], [{'id': 'title', 'positions': [1]}], ['points', 'goal_diff'])
        self.assertNotIn('title', proofs[0])
        self.assertNotIn('title', proofs[1])

    def test_wins_may_prove_tiebreak_only_in_the_configured_priority(self):
        rows = [row(9, 3), row(6, 1)]
        column = [{'id': 'title', 'positions': [1]}]
        self.assertEqual(mathematical_certainties(rows, [], [(0, 1)], column, ['points', 'wins'])[0]['title']['value'], 1)
        self.assertNotIn('title', mathematical_certainties(rows, [], [(0, 1)], column, ['points', 'goal_diff', 'wins'])[0])

    def test_finished_unresolved_title_is_not_certified(self):
        proof = mathematical_certainties([row(3), row(3)], [], [], [{'id': 'title', 'positions': [1]}], ['points'])
        self.assertEqual(proof, [{}, {}])

    def test_non_contiguous_zone_cannot_be_certified_from_its_endpoints(self):
        proof = mathematical_certainties([row(), row(), row()], [], [(0, 1), (1, 2), (2, 0)], [{'id': 'zone', 'positions': [1, 3]}], ['points'])
        self.assertEqual(proof, [{}, {}, {}])

    def test_proofs_are_sound_for_all_win_draw_loss_combinations(self):
        from itertools import product
        rows = [row(p) for p in [14, 7, 3, 0]]
        remaining = [(0, 1), (1, 2), (2, 3)]
        columns = [{'id': 'top', 'positions': [1, 2]}, {'id': 'drop', 'positions': [4]}]
        proofs = mathematical_certainties(rows, [], remaining, columns, ['points'])
        for outcomes in product([(1, 0), (0, 0), (0, 1)], repeat=len(remaining)):
            finished = [dict(s) for s in rows]
            for (h, a), (hg, ag) in zip(remaining, outcomes):
                finished[h]['points'] += 3 if hg > ag else 1 if hg == ag else 0
                finished[a]['points'] += 3 if ag > hg else 1 if hg == ag else 0
            groups = rank_groups(finished, [], ['points'])
            position = 1
            for group in groups:
                slots = set(range(position, position + len(group)))
                for i in group:
                    for column in columns:
                        proof = proofs[i].get(column['id'])
                        if proof:
                            self.assertEqual(len(slots.intersection(column['positions'])) / len(group), proof['value'])
                position += len(group)

    def test_title_cannot_be_lost_when_points_are_unreachable(self):
        values, _ = simulate([row(10), row(0)], [], [(0, 1)], [{'id': 'title', 'positions': [1]}], ['points', 'goal_diff'], simulations=100)
        self.assertEqual(values[0]['title'], 1)
        self.assertEqual(values[1]['title'], 0)

    def test_capacity_and_probability_bounds(self):
        columns = [{'id': 'champion', 'positions': [1]}, {'id': 'access', 'positions': [1, 2]}, {'id': 'drop', 'positions': [4]}]
        rows = [row() for _ in range(4)]
        future = [(h, a) for h in range(4) for a in range(4) if h != a]
        values, _ = simulate(rows, [], future, columns, ['points', 'wins', 'goal_diff'], simulations=200)
        for column in columns:
            self.assertAlmostEqual(sum(v[column['id']] for v in values), len(column['positions']))
        self.assertTrue(all(0 <= p <= 1 for v in values for p in v.values()))
        self.assertEqual(values, simulate(rows, [], future, columns, ['points', 'wins', 'goal_diff'], simulations=200)[0])

    def test_unresolved_tie_is_shared_instead_of_alphabetical_bias(self):
        values, _ = simulate([row(3), row(3)], [], [], [{'id': 'title', 'positions': [1]}], ['points'])
        self.assertEqual([v['title'] for v in values], [.5, .5])

    def test_tiebreak_order_is_configurable(self):
        rows = [row(10, 3, 10, 9), row(10, 2, 20, 10)]
        self.assertEqual(rank_groups(rows, [], ['points', 'wins', 'goal_diff'])[0], [0])
        self.assertEqual(rank_groups(rows, [], ['points', 'goal_diff', 'wins'])[0], [1])

    def test_head_to_head_uses_both_legs_and_skips_three_way_tie_when_required(self):
        rows = [row(3), row(3), row(3)]
        games = [(0, 1, 2, 0), (1, 0, 1, 0)]
        self.assertEqual(rank_groups(rows[:2], games, ['points', 'h2h_goal_diff'], h2h_two_only=True), [[0], [1]])
        self.assertEqual(rank_groups(rows, games, ['points', 'h2h_goal_diff'], h2h_two_only=True), [[0, 1, 2]])

    def test_head_to_head_criteria_share_the_same_original_mini_table(self):
        games = [(0, 1, 0, 0), (0, 2, 10, 0), (1, 2, 1, 0)]
        self.assertEqual(rank_groups([row(9)] * 3, games, ['points', 'h2h_points', 'h2h_goal_diff']), [[0], [1], [2]])
