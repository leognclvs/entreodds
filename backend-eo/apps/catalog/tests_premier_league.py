from types import SimpleNamespace
from django.test import SimpleTestCase
from .premier_league import rank_rows
from .standings import TeamStanding
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.test import TestCase, override_settings
from . import models as c
from .premier_league import import_season, name_key, fixture_bundle


@override_settings(CATALOG_ALLOWED_SEASONS=((17, 96668),))
class PremierLeagueImportTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        fixture_file = Path(settings.BASE_DIR) / "data/premier-league/2026-27/fixtures.json"
        shutil.copyfile(fixture_file, self.root / "fixtures.json")
        self.games = json.loads(fixture_file.read_text(encoding="utf-8"))
        self.comp = c.Competition.objects.create(name="Premier League", country="England", sofascore_id=17)
        self.season = c.Season.objects.create(name="26/27", competition=self.comp, sofascore_id=96668, year_start=2026, year_end=2027)
        names = {name_key(g[side]): g[side] for g in self.games for side in ("home", "away")}
        for i, name in enumerate(sorted(names.values())):
            team = c.Team.objects.create(name=name, sofascore_id=i + 1, country="England")
            c.TeamSeason.objects.create(team=team, season=self.season, competition=self.comp)
        self.write_csv()

    def write_csv(self, rows=True):
        first = self.games[0]
        text = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HS,AS,HST,AST\n"
        if rows:
            text += f"E0,21/08/2026,20:00,{first['home']},{first['away']},2,1,H,1,1,12,7,4,2\n"
        (self.root / "E0-2627.csv").write_text(text, encoding="utf-8")

    def test_import_is_complete_idempotent_and_uses_actual_metrics_only(self):
        summary = import_season(self.root, apply=True)
        import_season(self.root, apply=True)
        self.assertEqual(summary["fixtures"], 380)
        self.assertEqual(c.Match.objects.count(), 380)
        self.assertEqual(c.Team.objects.count(), 20)
        self.assertEqual(c.Season.objects.count(), 1)
        self.assertEqual(c.CompetitionRule.objects.count(), 3)
        for team in c.Team.objects.all():
            self.assertEqual(c.Match.objects.filter(home_team=team).count(), 19)
            self.assertEqual(c.Match.objects.filter(away_team=team).count(), 19)
        bundle = fixture_bundle(c.Match.objects.get(status="finished"))
        self.assertEqual(bundle["stats"]["home"]["shots"], 12)
        self.assertNotIn("possession", bundle["stats"]["available_metrics"])

    def test_incomplete_results_refresh_cannot_erase_a_finished_game(self):
        import_season(self.root, apply=True)
        match = c.Match.objects.get(status="finished")
        date = match.date
        self.write_csv(rows=False)
        import_season(self.root, apply=True)
        match.refresh_from_db()
        self.assertEqual(match.status, "finished")
        self.assertEqual(match.date, date)
        self.assertEqual((match.home_score, match.away_score), (2, 1))

    def test_foreign_fixture_cancels_whole_import(self):
        self.games[0]["home"] = "Unauthorized FC"
        (self.root / "fixtures.json").write_text(json.dumps(self.games), encoding="utf-8")
        with self.assertRaises(ValueError):
            import_season(self.root, apply=True)
        self.assertFalse(c.Match.objects.exists())
        self.assertFalse(c.Team.objects.filter(name="Unauthorized FC").exists())


def row(key, points=30, goals=20, conceded=10, wins=10):
    return TeamStanding(team_id=key, team_name=key, points=points, goals_for=goals, goals_against=conceded, wins=wins)


def game(home, away, h, a):
    return SimpleNamespace(home_team_id=home, away_team_id=away, home_score=h, away_score=a)


class PremierLeagueRulesTests(SimpleTestCase):
    def test_goal_difference_precedes_number_of_wins(self):
        ranking = rank_rows([row("A", points=6, goals=5, conceded=3, wins=2), row("B", points=6, goals=10, conceded=5, wins=1)], [])
        self.assertEqual(ranking[0][0].team_id, "B")

    def test_goals_scored_precedes_head_to_head(self):
        ranking = rank_rows([row("A", goals=20, conceded=10), row("B", goals=21, conceded=11)], [game("A", "B", 8, 0)], completed=True)
        self.assertEqual(ranking[0][0].team_id, "B")

    def test_midseason_equal_points_gd_and_goals_share_position(self):
        ranking = rank_rows([row("B"), row("A")], [game("B", "A", 4, 0)], completed=False)
        self.assertEqual([info["position"] for _, info in ranking], [1, 1])
        self.assertTrue(all(info["tied"] for _, info in ranking))
        self.assertFalse(any(info["playoff_required"] for _, info in ranking))

    def test_away_goals_in_head_to_head_resolve_final_decisive_tie(self):
        ranking = rank_rows([row("A"), row("B")], [game("A", "B", 2, 1), game("B", "A", 1, 0)], completed=True)
        self.assertEqual(ranking[0][0].team_id, "B")
        self.assertEqual([info["position"] for _, info in ranking], [1, 2])

    def test_unresolved_final_title_tie_requires_playoff_without_choosing_winner(self):
        ranking = rank_rows([row("A"), row("B")], [game("A", "B", 1, 0), game("B", "A", 1, 0)], completed=True)
        self.assertEqual([info["position"] for _, info in ranking], [1, 1])
        self.assertTrue(all(info["playoff_required"] for _, info in ranking))

    def test_head_to_head_is_not_used_for_a_non_decisive_final_tie(self):
        ranking = rank_rows([row("Leader", points=80), row("A"), row("B")], [game("B", "A", 2, 0)], completed=True)
        self.assertEqual([info["position"] for _, info in ranking], [1, 2, 2])
        self.assertFalse(any(info["playoff_required"] for _, info in ranking))

    def test_three_way_unresolved_tie_does_not_invent_a_two_team_playoff(self):
        ranking = rank_rows([row("A"), row("B"), row("C")], [game("A", "B", 1, 0), game("B", "C", 1, 0), game("C", "A", 1, 0)], completed=True)
        self.assertEqual([info["position"] for _, info in ranking], [1, 1, 1])
        self.assertTrue(all(info["organizer_decision_required"] for _, info in ranking))
        self.assertFalse(any(info["playoff_required"] for _, info in ranking))
