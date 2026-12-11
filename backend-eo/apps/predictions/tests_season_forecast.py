from django.test import SimpleTestCase
from .season_forecast import simulate, rank_groups, mathematical_certainties, fit_strengths, draw_strengths, remaining_point_limits


def row(points=0, wins=0, gf=0, ga=0, played=0):
    return dict(points=points, wins=wins, goals_for=gf, goals_against=ga, goal_diff=gf-ga, played=played)


class SeasonSimulationTests(SimpleTestCase):
    def test_finished_unresolved_tie_is_sampled_for_dependent_qualification(self):
        class FirstPlacePolicy:
            ids = ('qualification',)

            def __call__(self, order):
                return {'qualification': {order[0]}}

        probabilities, _ = simulate([row(), row()], [], [],
                                    [{'id': 'qualification', 'positions': [1]}], ['points'],
                                    simulations=3000, resolver=FirstPlacePolicy())
        for team in probabilities:
            self.assertAlmostEqual(team['qualification'], .5, delta=.04)

    def test_near_zero_goal_rate_never_produces_negative_goals(self):
        import random
        from .season_forecast import sample_goals
        rng = random.Random(42)
        for rate in (0, 1e-300, 1e-20, 1e-10):
            self.assertEqual(sample_goals(rng, rate), 0)

    def test_live_score_is_preserved_and_only_remaining_goals_are_simulated(self):
        from unittest.mock import patch
        from . import season_forecast
        live = {(0, 1): dict(home_score=2, away_score=1, remaining_minutes=0)}
        with patch.object(season_forecast, 'rank_groups', wraps=rank_groups) as rank:
            simulate([row(), row()], [], [(0, 1)], [{'id': 'title', 'positions': [1]}], ['points'], simulations=1, live_games=live)
        final, results = rank.call_args.args[:2]
        self.assertEqual(results, [(0, 1, 2, 1)])
        self.assertEqual([(r['points'], r['goals_for'], r['goals_against']) for r in final], [(3, 2, 1), (0, 1, 2)])

    def test_goal_and_less_remaining_time_increase_the_leaders_title_chance(self):
        def chance(home, away, minutes):
            values, _ = simulate([row(), row()], [], [(0, 1)], [{'id': 'title', 'positions': [1]}], ['points', 'goal_diff'], seed=20,
                                 live_games={(0, 1): dict(home_score=home, away_score=away, remaining_minutes=minutes)})
            return values[0]['title']
        self.assertGreater(chance(1, 0, 5), chance(1, 0, 80) + .1)
        self.assertGreater(chance(1, 0, 5), chance(0, 1, 5) + .8)

    def test_remaining_points_use_each_teams_actual_fixture_count(self):
        limits = remaining_point_limits([row(19), row(24), row(10)], [(0, 1), (0, 2), (1, 0)])
        self.assertEqual(limits[0], {'games_remaining': 3, 'points_current': 19, 'points_remaining': 9, 'points_maximum': 28})
        self.assertEqual(limits[1]['points_remaining'], 6)
        self.assertEqual(limits[2]['points_remaining'], 3)

    def test_twenty_nine_remaining_games_mean_eighty_seven_available_points(self):
        rows = [row(19)] + [row() for _ in range(29)]
        limit = remaining_point_limits(rows, [(0, away) for away in range(1, 30)])[0]
        self.assertEqual(limit['points_remaining'], 87)
        self.assertEqual(limit['points_maximum'], 106)

    def test_simulation_preserves_current_points_and_shares_each_fixtures_points(self):
        from unittest.mock import patch
        from . import season_forecast
        with patch.object(season_forecast, 'sample_goals', side_effect=[2, 1, 0, 0]), patch.object(season_forecast, 'rank_groups', wraps=rank_groups) as rank:
            simulate([row(19), row(24)], [], [(0, 1), (1, 0)], [{'id': 'title', 'positions': [1]}], ['points'], simulations=1)
        final = rank.call_args.args[0]
        self.assertEqual([r['points'] for r in final], [23, 25])
        self.assertEqual(sum(r['points'] for r in final) - 43, 5)  # one win + one draw

    def test_strength_uncertainty_decreases_with_more_observations(self):
        import random
        import statistics
        def coefficient_of_variation(played):
            model = fit_strengths([row(gf=played*2, ga=played, played=played)], [])
            rng = random.Random(7)
            draws = [draw_strengths(model, rng)[0][0] for _ in range(3000)]
            return statistics.stdev(draws) / statistics.mean(draws)
        self.assertGreater(coefficient_of_variation(3), coefficient_of_variation(30))

    def test_strengths_are_sampled_once_for_every_simulated_season(self):
        from unittest.mock import patch
        from . import season_forecast
        with patch.object(season_forecast, 'draw_strengths', wraps=draw_strengths) as draw:
            simulate([row(), row()], [], [(0, 1), (1, 0)], [{'id': 'title', 'positions': [1]}], ['points'], simulations=20)
        self.assertEqual(draw.call_count, 20)

    def test_opponent_difficulty_changes_strength_at_the_same_goal_totals(self):
        rows = [row(gf=8, ga=4, played=4), row(gf=8, ga=4, played=4), row(gf=2, ga=12, played=4), row(gf=12, ga=2, played=4)]
        # Teams 0/1 have identical aggregates, but 0 faced a weak defense and
        # 1 faced a strong defense. Those performances must not rate equally.
        model = fit_strengths(rows, [(0, 2, 2, 1), (2, 0, 1, 2), (1, 3, 2, 1), (3, 1, 1, 2)])
        means = [s/r for s, r in zip(model['attack_shapes'], model['attack_rates'])]
        self.assertGreater(means[1], means[0])

    def test_zero_game_prior_is_exchangeable_without_team_reputation(self):
        model = fit_strengths([row(), row()], [])
        self.assertEqual(model['attack_shapes'][0], model['attack_shapes'][1])
        self.assertEqual(model['attack_rates'][0], model['attack_rates'][1])
        self.assertEqual(model['defense_shapes'][0], model['defense_shapes'][1])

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
