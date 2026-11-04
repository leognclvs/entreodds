from django.test import SimpleTestCase, TestCase

from . import sync, transform


def event(eid, rnd, name, slug, start, home=1, away=2, tournament="Copa X"):
    return {"id": eid, "startTimestamp": start, "status": {"type": "finished"}, "homeTeam": {"id": home, "name": f"T{home}"},
            "awayTeam": {"id": away, "name": f"T{away}"}, "homeScore": {"current": 1}, "awayScore": {"current": 0},
            "roundInfo": {"round": rnd, "name": name, "slug": slug}, "tournament": {"name": tournament, "uniqueTournament": {"id": 9}},
            "season": {"year": "2026"}}


class StageLabelTests(SimpleTestCase):
    def test_translates_knockout_stage_names(self):
        for source, expected in (("Round of 16", "Oitavas de final"), ("Quarterfinals", "Quartas de final"), ("Semifinal", "Semifinal"),
                                 ("Final", "Final"), ("Round 3", "3ª fase"), ("Qualification round 2", "Qualificação 2"),
                                 ("Knockout round play-offs", "Playoffs"), ("3rd place", "Disputa do 3º lugar"), ("Algo novo", "Algo novo")):
            self.assertEqual(transform.stage_label({"name": source}), expected)
        self.assertIsNone(transform.stage_label({}))


class RoundSpecsTests(SimpleTestCase):
    def test_league_rounds_are_sorted_numbers_and_cup_rounds_keep_slug_and_repeated_numbers(self):
        self.assertEqual(sync.round_specs([{"round": 3}, {"round": 1}, {"round": 3}]), [(1, "", ""), (3, "", "")])
        cup = [{"round": 5, "name": "Round 5", "slug": "round-5"}, {"round": 5, "name": "Round of 16", "slug": "round-of-16"},
               {"round": 27, "slug": "quarterfinals"}, {"round": 5, "slug": "round-5"}, {"round": "x"}]
        self.assertEqual(sync.round_specs(cup), [(5, "round-5", ""), (5, "round-of-16", ""), (27, "quarterfinals", "")])


class CupFixturesTests(TestCase):
    def test_same_round_number_in_two_stages_becomes_two_separate_steps_in_date_order(self):
        payload = [event(1, 5, "Round of 16", "round-of-16", 2000), event(2, 5, "Round 5", "round-5", 1000), event(3, 27, "Quarterfinals", "quarterfinals", 3000)]
        items = {i["id"]: i for i in transform.fixtures(payload)}
        self.assertEqual([items[k]["matchday"] for k in ("2", "1", "3")], [1, 2, 3])
        self.assertEqual(items["1"]["round_label"], "Oitavas de final")
        self.assertEqual(items["2"]["round_label"], "5ª fase")

    def test_group_stage_events_carry_the_group_and_league_events_are_untouched(self):
        grupo = event(1, 1, "Round 1", "round-1", 1000, tournament="UEFA Champions League, Group A")
        self.assertEqual(transform.fixtures([grupo])[0]["group"], "Grupo A")
        liga = {"id": 9, "startTimestamp": 1, "status": {"type": "finished"}, "homeTeam": {"id": 1}, "awayTeam": {"id": 2},
                "roundInfo": {"round": 7}, "tournament": {"name": "Liga"}, "season": {}}
        item = transform.fixtures([liga])[0]
        self.assertEqual((item["matchday"], item["round_label"], "stage" in item), (7, "Rodada 7", False))


class StandingsGroupTests(TestCase):
    def table(self, name, positions):
        return {"name": name, "rows": [{"position": p, "team": {"id": p, "name": f"T{p}"}, "matches": 1, "points": 3} for p in positions]}

    def test_several_tables_become_groups_and_a_single_table_does_not(self):
        rows = transform.standings([self.table("Group B", [1, 2]), self.table("Group A", [1, 2])])
        self.assertEqual([(r["group"], r["position"]) for r in rows], [("Grupo A", 1), ("Grupo A", 2), ("Grupo B", 1), ("Grupo B", 2)])
        self.assertIsNone(transform.standings([self.table("Premier League", [1])])[0]["group"])


class BracketTests(TestCase):
    def test_bracket_exposes_rounds_in_order_with_aggregate_winner_and_events(self):
        team = lambda i, n: {"id": i, "name": n}
        block = {"blockId": 10, "order": 1, "finished": True, "matchesInRound": 2, "homeTeamScore": "3", "awayTeamScore": "0",
                 "participants": [{"team": team(2, "B"), "winner": False, "order": 2, "sourceBlockId": 5},
                                  {"team": team(1, "A"), "winner": True, "order": 1, "sourceBlockId": 4}], "events": [111, 112]}
        tree = [{"name": "Copa", "rounds": [{"id": 2, "order": 2, "type": 1, "description": "Final", "blocks": [block]},
                                           {"id": 1, "order": 1, "type": 2, "description": "Semifinal", "blocks": []}]}]
        result = transform.bracket(tree)
        self.assertEqual([r["name"] for r in result["rounds"]], ["Semifinal", "Final"])
        final = result["rounds"][1]["blocks"][0]
        self.assertEqual(final["aggregate"], {"home": 3, "away": 0, "home_penalties": None, "away_penalties": None})
        self.assertEqual([(p["name"], p["winner"]) for p in final["participants"]], [("A", True), ("B", False)])
        self.assertEqual((final["legs"], final["events"]), (2, ["111", "112"]))
        self.assertIsNone(transform.bracket([]))


class AgregadoComPenaltisTests(SimpleTestCase):
    def test_agregado_em_texto_traz_gols_e_penaltis(self):
        from .transform import _score_with_penalties
        self.assertEqual(_score_with_penalties("2 (3)"), (2, 3))
        self.assertEqual(_score_with_penalties("2 (0)"), (2, 0))
        self.assertEqual(_score_with_penalties("4"), (4, None))
        self.assertEqual(_score_with_penalties(1), (1, None))
        self.assertEqual(_score_with_penalties(None), (None, None))
        self.assertEqual(_score_with_penalties("x"), (None, None))


class FinalDecididaNosPenaltisTests(SimpleTestCase):
    def test_chave_sem_vencedor_ganha_vencedor_e_penaltis_dos_jogos(self):
        def jogo(eid, home, away, hg, ag, pens=None, ts=0):
            hs, as_ = {'current': hg, 'normaltime': hg}, {'current': ag, 'normaltime': ag}
            if pens:
                hs['penalties'], as_['penalties'] = pens
            return {'id': eid, 'homeTeam': {'id': home}, 'awayTeam': {'id': away}, 'homeScore': hs, 'awayScore': as_, 'status': {'type': 'finished'}, 'startTimestamp': ts}
        events = {1: jogo(1, 2, 1, 0, 0, ts=1), 2: jogo(2, 1, 2, 0, 0, pens=(4, 3), ts=2)}
        tree = [{'name': 'Final', 'rounds': [{'order': 1, 'blocks': [{
            'order': 1, 'finished': True, 'matchesInRound': 2, 'events': [1, 2], 'homeTeamScore': '0', 'awayTeamScore': '0',
            'participants': [{'order': 1, 'team': {'id': 1, 'name': 'A'}}, {'order': 2, 'team': {'id': 2, 'name': 'B'}}]}]}]}]
        block = transform.bracket(tree, events)['rounds'][0]['blocks'][0]
        self.assertEqual([p['winner'] for p in block['participants']], [True, False])
        self.assertEqual((block['aggregate']['home_penalties'], block['aggregate']['away_penalties']), (4, 3))
        sem_jogos = transform.bracket(tree)['rounds'][0]['blocks'][0]
        self.assertEqual([p['winner'] for p in sem_jogos['participants']], [False, False])
