from types import SimpleNamespace
from django.test import SimpleTestCase
from . import engine
from .inplay import conditional_matrix, condition_prediction, remaining_time


def fixture(h=0, a=0, minute=60):
    return {"status": {"type": "inprogress", "code": 7}, "homeScore": {"current": h}, "awayScore": {"current": a},
            "time": {"initial": 2700, "currentPeriodStartTimestamp": 10000 - (minute - 45) * 60}}


def base():
    return SimpleNamespace(home_team="Home", away_team="Away", lambda_home=1.5, lambda_away=1.2, matches_used={"home": 5, "away": 5},
                           home_strength=engine.TeamStrength("Home", 1, 1, 1), away_strength=engine.TeamStrength("Away", 1, 1, 1), markets=[])


class InPlayPredictionTests(SimpleTestCase):
    def test_existing_goals_cannot_be_removed_by_a_forecast(self):
        matrix = conditional_matrix(2, 1, .5, .4)
        self.assertAlmostEqual(sum(sum(row) for row in matrix.matrix), 1)
        self.assertTrue(all(matrix.matrix[h][a] == 0 for h in range(2) for a in range(matrix.max_goals + 1)))
        self.assertTrue(all(matrix.matrix[h][0] == 0 for h in range(matrix.max_goals + 1)))

    def test_leader_win_chance_increases_as_time_runs_out(self):
        early = condition_prediction(base(), fixture(1, 0, 50), now=10000)
        late = condition_prediction(base(), fixture(1, 0, 85), now=10000)
        p1 = next(m for m in early["markets"] if m["id"] == "1x2")["outcomes"][0]["probability"]
        p2 = next(m for m in late["markets"] if m["id"] == "1x2")["outcomes"][0]["probability"]
        self.assertGreater(p2, p1)
        self.assertLess(late["lambda_away"], early["lambda_away"])

    def test_goal_changes_probabilities_immediately_at_the_same_minute(self):
        equal = condition_prediction(base(), fixture(0, 0, 70), now=10000)
        lead = condition_prediction(base(), fixture(1, 0, 70), now=10000)
        get = lambda result: next(m for m in result["markets"] if m["id"] == "1x2")["outcomes"][0]["probability"]
        self.assertGreater(get(lead), get(equal))

    def test_both_teams_to_score_is_already_true_after_both_score(self):
        result = condition_prediction(base(), fixture(1, 1), now=10000)
        market = next(m for m in result["markets"] if m["id"] == "btts")
        self.assertAlmostEqual(market["outcomes"][0]["probability"], 1)
        self.assertAlmostEqual(market["outcomes"][1]["probability"], 0)

    def test_live_xg_changes_remaining_goal_rates(self):
        normal = condition_prediction(base(), fixture(), now=10000)
        pressure = condition_prediction(base(), fixture(), live_xg=(3., .1), now=10000)
        self.assertGreater(pressure["lambda_home"], normal["lambda_home"])
        self.assertIn("live_xg", pressure["live_context"]["inputs_used"])

    def test_interval_does_not_advance_the_clock_and_added_time_is_accounted_for(self):
        game = fixture()
        game["status"]["code"] = 31
        self.assertEqual(remaining_time(game, now=999999)["remaining"], 45)
        game = fixture(minute=92)
        game["time"]["injuryTime2"] = 5
        self.assertEqual(remaining_time(game, now=10000)["remaining"], 3)

    def test_finished_game_is_deterministic_and_unsupported_period_is_not_guessed(self):
        game = fixture(2, 1)
        game["status"]["type"] = "finished"
        result = condition_prediction(base(), game)
        self.assertEqual(result["mode"], "finished")
        self.assertEqual(result["lambda_home"], 0)
        matrix = conditional_matrix(2, 1, 0, 0)
        self.assertEqual(matrix.matrix[2][1], 1)
        game["status"] = {"type": "inprogress", "code": 50}
        self.assertIsNone(condition_prediction(base(), game))
