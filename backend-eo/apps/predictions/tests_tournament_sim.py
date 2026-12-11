import random
from django.test import SimpleTestCase

from .season_forecast import draw_strengths, fit_strengths
from .tournament_sim import leg_order, play_tie, simulate_tournament


def equipe(group=None, **extra):
    return dict(played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0, goal_diff=0, points=0, group=group, **extra)


class ConfrontoTests(SimpleTestCase):
    def setUp(self):
        self.rng = random.Random(7)
        self.model = fit_strengths([equipe(), equipe()], [])
        self.flat = ([1.0, 1.0], [1.0, 1.0])

    def taxa(self, tie, n=4000, known=(), strengths=None):
        attack, defense = strengths or self.flat
        return sum(play_tie(self.rng, self.model, attack, defense, tie, 0, 1, known) == 0 for _ in range(n)) / n

    def test_times_iguais_em_campo_neutro_ficam_perto_de_50(self):
        self.assertAlmostEqual(self.taxa(dict(legs=1, neutral=True, extra_time=True)), .5, delta=.04)

    def test_time_muito_mais_forte_quase_sempre_avanca(self):
        forte = ([2.5, .4], [.4, 2.5])
        self.assertGreater(self.taxa(dict(legs=2), strengths=forte), .9)

    def test_ida_decisiva_condiciona_a_volta(self):
        # a (0) perdeu a ida em casa do adversário por 0 x 5; a volta é em casa de a
        known = [(1, 0, 5, 0)]
        self.assertLess(self.taxa(dict(legs=2, second_leg_home='first'), known=known), .03)

    def test_ordem_dos_jogos(self):
        self.assertEqual(leg_order(dict(legs=2, second_leg_home='first'), 0, 1), [(1, 0), (0, 1)])
        self.assertEqual(leg_order(dict(legs=2, second_leg_home='second'), 0, 1), [(0, 1), (1, 0)])
        self.assertEqual(leg_order(dict(legs=1), 0, 1), [(0, 1)])

    def test_known_home_orientation_overrides_participant_order(self):
        from unittest.mock import patch
        # Team 0 won 5-0 at home, despite being listed first in a bracket
        # whose default would put team 1 at home in the first leg.
        games = []
        with patch('apps.predictions.tournament_sim.sample_goals', return_value=0):
            winner = play_tie(self.rng, self.model, *self.flat, dict(legs=2), 0, 1, [(0, 1, 5, 0)], games_out=games)
        self.assertEqual(winner, 0)
        self.assertEqual(games, [(0, 1, 5, 0), (1, 0, 0, 0)])

    def test_pontos_saldo_decide_antes_dos_penaltis_e_sem_prorrogacao(self):
        # b vence a ida por 3 x 0, a vence a volta por 1 x 0: 3 pontos para cada; saldo 3 x 1 decide por b
        known = [(1, 0, 3, 0), (0, 1, 1, 0)]
        tie = dict(legs=2, rule='points_gd_pens', extra_time=True, second_leg_home='first')
        self.assertEqual({play_tie(self.rng, self.model, *self.flat, tie, 0, 1, known) for _ in range(50)}, {1})


class TorneioTests(SimpleTestCase):
    def test_return_home_uses_goal_difference_accumulated_in_knockout(self):
        teams = [dict(equipe(), points=10, wins=3, played=4) for _ in range(4)]
        teams[0].update(goals_for=5, goals_against=2, goal_diff=3)
        teams[1].update(goals_for=3, goals_against=2, goal_diff=1)
        spec = dict(table=dict(advance={None: 4}), rounds=[
            dict(id='SF', name='Semifinal', legs=1, pairs=[('S1', 'S4'), ('S2', 'S3')]),
            dict(id='F', name='Final', legs=2, second_leg_home='best_points', pairs=[('W:SF1', 'W:SF2')])])
        known = {'SF1': dict(pair=(0, 3), winner=0, legs=[(0, 3, 1, 0)]),
                 'SF2': dict(pair=(1, 2), winner=1, legs=[(1, 2, 5, 0)])}
        result = simulate_tournament(teams, [], [], spec, known_ties=known, fixed_table={None: [0, 1, 2, 3]}, simulations=1)
        self.assertEqual(result['ties']['F1'][0]['pair'], [1, 0])

    def formato(self):
        teams = [equipe('A') for _ in range(5)] + [equipe('B') for _ in range(5)]
        remaining = [(a, b) for a in range(5) for b in range(5, 10)]
        spec = dict(
            table=dict(advance=dict(A=4, B=4), label='Classificado às quartas'),
            rounds=[
                dict(id='QF', name='Quartas de final', legs=2, rule='aggregate_pens', pairs=[('A1', 'B4'), ('B2', 'A3'), ('A2', 'B3'), ('B1', 'A4')]),
                dict(id='SF', name='Semifinal', legs=2, pairs=[('W:QF1', 'W:QF2'), ('W:QF3', 'W:QF4')]),
                dict(id='F', name='Final', legs=2, pairs=[('W:SF1', 'W:SF2')]),
            ],
        )
        return teams, remaining, spec

    def test_probabilidades_somam_o_numero_de_vagas(self):
        teams, remaining, spec = self.formato()
        out = simulate_tournament(teams, [], remaining, spec, simulations=600, seed=3)
        soma = lambda chave: sum(t.get(chave, 0) for t in out['teams'])
        self.assertAlmostEqual(soma('qualify'), 8, places=6)
        self.assertAlmostEqual(soma('r:QF'), 8, places=6)
        self.assertAlmostEqual(soma('r:SF'), 4, places=6)
        self.assertAlmostEqual(soma('r:F'), 2, places=6)
        self.assertAlmostEqual(soma('champion'), 1, places=6)
        self.assertEqual([c['id'] for c in out['columns']], ['qualify', 'r:QF', 'r:SF', 'r:F', 'champion'])

    def test_time_dominante_tem_mais_chance_de_titulo(self):
        teams, remaining, spec = self.formato()
        teams[0].update(played=4, wins=4, points=12, goals_for=16, goals_against=0, goal_diff=16)
        for i in range(1, 10):
            teams[i].update(played=4, goals_for=4, goals_against=8, goal_diff=-4)
        results = [(0, 5 + k, 4, 0) for k in range(4)]
        remaining = [p for p in remaining if p[0] != 0 or p[1] >= 9]
        out = simulate_tournament(teams, results, remaining, spec, simulations=800, seed=5)
        self.assertGreater(out['teams'][0]['champion'], max(t.get('champion', 0) for t in out['teams'][1:]))

    def test_torneio_encerrado_e_deterministico(self):
        teams, _, spec = self.formato()
        known = {}
        for number, (a, b) in enumerate([(0, 8), (6, 2), (1, 7), (5, 3)], 1):
            known[f'QF{number}'] = dict(pair=(a, b), winner=a)
        known['SF1'] = dict(pair=(0, 6), winner=0)
        known['SF2'] = dict(pair=(1, 5), winner=1)
        known['F1'] = dict(pair=(0, 1), winner=0)
        table_known = [equipe('A') for _ in range(5)] + [equipe('B') for _ in range(5)]
        out = simulate_tournament(table_known, [], [], spec, known_ties=known, simulations=500, seed=1)
        self.assertTrue(out['deterministic'])
        self.assertEqual(out['simulations'], 1)
        self.assertEqual(out['teams'][0]['champion'], 1.0)


class DescensoTests(SimpleTestCase):
    def test_eliminados_sao_ranqueados_e_o_perdedor_cai(self):
        teams = [equipe('A') for _ in range(5)] + [equipe('B') for _ in range(5)]
        remaining = [(a, b) for a in range(5) for b in range(5, 10)]
        spec = dict(
            table=dict(advance=dict(A=3, B=3), bottom=dict(A=[4, 5], B=[4, 5])),
            rounds=[
                dict(id='RP', name='Descenso', legs=2, rule='points_gd_pens', second_leg_home='best_points',
                     pairs=[('R1', 'R4'), ('R2', 'R3')], loser_column='relegated', loser_label='Rebaixado'),
                dict(id='F', name='Final', legs=2, rule='points_gd_pens', second_leg_home='best_points', pairs=[('A1', 'B1')]),
            ],
            champion_round='F',
        )
        out = simulate_tournament(teams, [], remaining, spec, simulations=400, seed=9)
        soma = lambda chave: sum(t.get(chave, 0) for t in out['teams'])
        self.assertAlmostEqual(soma('relegated'), 2, places=6)
        self.assertAlmostEqual(soma('qualify'), 6, places=6)
        self.assertAlmostEqual(soma('champion'), 1, places=6)
        self.assertIn('relegated', [c['id'] for c in out['columns']])
        # quem não está entre os 4 últimos nunca é rebaixado
        for i in range(10):
            self.assertLessEqual(out['teams'][i].get('relegated', 0), 1.0)

    def test_volta_em_casa_do_melhor_ranqueado(self):
        # best_points: com dois times, quem tem mais pontos acumulados vira o 1º citado e recebe a volta
        model = fit_strengths([equipe(), equipe()], [])
        tie = dict(legs=2, second_leg_home='best_points')
        self.assertEqual(leg_order(tie, 0, 1), [(1, 0), (0, 1)])


class TabelaUnicaTests(SimpleTestCase):
    def formato(self, final_rule):
        spec = dict(
            table=dict(advance={None: 8}, relegation=2, relegation_label='Rebaixado'),
            rounds=[
                dict(id='QF', name='Quartas', legs=1, second_leg_home='best_points', pairs=[('S2', 'S7'), ('S3', 'S6'), ('S1', 'S8'), ('S4', 'S5')]),
                dict(id='SF', name='Semifinal', legs=1, second_leg_home='best_points', pairs=[('C2:QF', 'C3:QF'), ('C1:QF', 'C4:QF')]),
                dict(id='F', name='Final', legs=2, rule=final_rule, second_leg_home='best_points', pairs=[('W:SF1', 'W:SF2')]),
            ],
            champion_round='F',
        )
        return spec

    def test_tabela_unica_com_rebaixamento_campanha_e_final(self):
        teams = [equipe(None) for _ in range(16)]
        remaining = [(a, b) for a in range(16) for b in range(a + 1, 16)]
        out = simulate_tournament(teams, [], remaining, self.formato('points_pens'), simulations=300, seed=4)
        soma = lambda chave: sum(t.get(chave, 0) for t in out['teams'])
        self.assertAlmostEqual(soma('qualify'), 8, places=6)
        self.assertAlmostEqual(soma('relegated'), 2, places=6)
        self.assertAlmostEqual(soma('r:SF'), 4, places=6)
        self.assertAlmostEqual(soma('r:F'), 2, places=6)
        self.assertAlmostEqual(soma('champion'), 1, places=6)
        self.assertEqual([c['id'] for c in out['columns']], ['qualify', 'r:QF', 'r:SF', 'r:F', 'champion', 'relegated'])

    def test_final_com_empate_em_pontos_vai_aos_penaltis_sem_olhar_o_saldo(self):
        rng = random.Random(3)
        model = fit_strengths([equipe(), equipe()], [])
        flat = ([1.0, 1.0], [1.0, 1.0])
        # b vence a ida (1 x 0) e a vence a volta em casa por 3 x 0: 3 pontos para cada; saldo favorece a
        legs = [(1, 0, 1, 0), (0, 1, 3, 0)]
        por_saldo = {play_tie(rng, model, *flat, dict(legs=2, rule='points_gd_pens', second_leg_home='best_points'), 0, 1, legs) for _ in range(120)}
        so_pontos = {play_tie(rng, model, *flat, dict(legs=2, rule='points_pens', second_leg_home='best_points'), 0, 1, legs) for _ in range(120)}
        self.assertEqual(por_saldo, {0})
        self.assertEqual(so_pontos, {0, 1})
