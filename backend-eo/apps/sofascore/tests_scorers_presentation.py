from django.test import TestCase

from .transform import top_scorers


class ScorersPresentationTests(TestCase):
    def test_unknown_assists_and_appearances_are_not_invented_zeroes(self):
        result = top_scorers({'goals': [{'player': {'id': 1, 'name': 'Scorer'}, 'team': {'id': 2, 'name': 'Club'}, 'statistics': {'goals': 5}}]})[0]
        self.assertIsNone(result['assists'])
        self.assertIsNone(result['participacoes'])
        self.assertEqual(result['team_id'], 2)

    def test_explicit_zero_is_preserved_and_other_ranking_supplies_missing_assists(self):
        goals = [{'player': {'id': 1, 'name': 'A'}, 'statistics': {'goals': 5, 'assists': 0, 'appearances': 0}},
                 {'player': {'id': 2, 'name': 'B'}, 'statistics': {'goals': 3}}]
        assists = [{'player': {'id': 2}, 'statistics': {'assists': 4}}]
        result = top_scorers({'goals': goals, 'assists': assists})
        self.assertEqual((result[0]['assists'], result[0]['participacoes']), (0, 0))
        self.assertEqual(result[1]['assists'], 4)
