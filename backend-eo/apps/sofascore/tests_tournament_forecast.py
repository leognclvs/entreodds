from django.test import TestCase
from django.utils import timezone

from .models import ApiCache, TrackedLeague
from .season_forecast import forecast
from .tournament_forecast import _group_of, _known_tie, backtest, rows_from_results


def evento(eid, home, away, hg, ag, status='finished', pens=None, ts=0):
    home_score, away_score = {'current': hg}, {'current': ag}
    if pens:
        home_score['penalties'], away_score['penalties'] = pens
    return {'id': eid, 'homeTeam': {'id': home}, 'awayTeam': {'id': away}, 'homeScore': home_score, 'awayScore': away_score,
            'status': {'type': status}, 'startTimestamp': ts}


class ConfrontoConhecidoTests(TestCase):
    def test_grupo_do_nome_da_tabela(self):
        self.assertEqual(_group_of('Paranaense, 1. Divisao 2026, Group B'), 'B')
        self.assertIsNone(_group_of('Paranaense'))

    def test_vencedor_nos_penaltis_quando_o_chaveamento_nao_marca(self):
        index = {'1': 0, '2': 1}
        events = {10: evento(10, 2, 1, 0, 0, ts=1), 11: evento(11, 1, 2, 0, 0, pens=(3, 4), ts=2)}
        block = {'participants': [{'team': {'id': 1}}, {'team': {'id': 2}}], 'events': [10, 11]}
        tie = _known_tie(block, dict(legs=2), index, events)
        self.assertEqual(tie['pair'], (0, 1))
        self.assertEqual(tie['winner'], 1)  # o visitante da volta (time 2) venceu os pênaltis por 4 x 3
        self.assertEqual(len(tie['legs']), 2)

    def test_confronto_sem_todos_os_jogos_nao_tem_vencedor(self):
        index = {'1': 0, '2': 1}
        block = {'participants': [{'team': {'id': 1}}, {'team': {'id': 2}}], 'events': [10]}
        tie = _known_tie(block, dict(legs=2), index, {10: evento(10, 2, 1, 3, 0)})
        self.assertIsNone(tie['winner'])
        self.assertEqual(tie['legs'], [(1, 0, 3, 0)])

    def test_linhas_recalculadas_so_com_os_resultados_dados(self):
        teams = [dict(team_id='a', group='A', played=9, points=9, wins=3, draws=0, losses=0, goals_for=9, goals_against=0, goal_diff=9),
                 dict(team_id='b', group='B', played=9, points=9, wins=3, draws=0, losses=0, goals_for=9, goals_against=0, goal_diff=9)]
        rows = rows_from_results(teams, [(0, 1, 2, 1)])
        self.assertEqual((rows[0]['played'], rows[0]['points'], rows[0]['goal_diff']), (1, 3, 1))
        self.assertEqual((rows[1]['played'], rows[1]['points'], rows[1]['goal_diff']), (1, 0, -1))


class ProjecaoMistaTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(name='Paranaense', tournament_id=382, season_id=1, slug='paranaense-1')
        names = {g: [(10 * (1 if g == 'A' else 2) + i) for i in range(1, 7)] for g in 'AB'}
        tables = [dict(name=f'Paranaense, Group {g}', rows=[dict(position=i + 1, team={'id': tid, 'name': f'T{tid}'}, matches=6) for i, tid in enumerate(ids)])
                  for g, ids in names.items()]
        ApiCache.objects.create(cache_key='standings:382:1', kind='standings', payload=tables, fetched_at=timezone.now())
        eid, events = 1, []
        for a in names['A']:
            for b in names['B']:
                events.append(evento(eid, a, b, 2 if a < b else 0, 1, ts=eid))
                eid += 1
        ApiCache.objects.create(cache_key='json-round:382:1:1', kind='json-round', payload=events, fetched_at=timezone.now())

    def test_fase_de_grupos_encerrada_projeta_o_mata_mata_inteiro(self):
        out = forecast(self.league)
        self.assertTrue(out['available'])
        self.assertTrue(out['mixed'])
        ids = {c['id'] for c in out['columns']}
        self.assertTrue({'qualify', 'r:QF', 'r:SF', 'r:F', 'champion', 'relegated'} <= ids)
        total = lambda col: sum(t['probabilities'][col] for t in out['teams'])
        self.assertAlmostEqual(total('qualify'), 8, places=6)
        self.assertAlmostEqual(total('champion'), 1, places=6)
        self.assertAlmostEqual(total('relegated'), 2, places=6)
        self.assertEqual([r['id'] for r in out['rounds']], ['RP', 'QF', 'SF', 'F'])

    def test_sem_calendario_ainda_nao_ha_projecao(self):
        ApiCache.objects.filter(cache_key__startswith='json-round').delete()
        out = forecast(self.league)
        self.assertFalse(out['available'])

    def test_backtest_recusa_temporada_nao_encerrada(self):
        self.assertIn('error', backtest(self.league, simulations=50))

    def test_liga_publica_flag_de_projecao_mista(self):
        from .serializers import TrackedLeagueSerializer
        self.assertTrue(TrackedLeagueSerializer(self.league).data['mixed_projection'])


class PaulistaoTests(TestCase):
    def setUp(self):
        self.league = TrackedLeague.objects.create(name='Paulistão', tournament_id=372, season_id=2, slug='paulista-a1-2')
        ids = list(range(101, 117))
        rows = [dict(position=i + 1, team={'id': tid, 'name': f'T{tid}'}, matches=8) for i, tid in enumerate(ids)]
        ApiCache.objects.create(cache_key='standings:372:2', kind='standings', payload=[dict(name='Paulista, Serie A1 2026', rows=rows)], fetched_at=timezone.now())

    def test_tabela_unica_e_jogo_adiado_remarcado_vale_o_disputado(self):
        from .tournament_forecast import load_inputs
        adiado = evento(1, 101, 102, 0, 0, status='postponed', ts=1)
        adiado['homeScore'], adiado['awayScore'] = {}, {}
        remarcado = evento(2, 101, 102, 3, 0, ts=2)
        ApiCache.objects.create(cache_key='json-round:372:2:6', kind='json-round', payload=[adiado, remarcado, evento(3, 103, 104, 1, 1, ts=3)], fetched_at=timezone.now())
        data, reason = load_inputs(self.league)
        self.assertIsNone(reason)
        self.assertEqual(len(data['teams']), 16)
        self.assertEqual(sorted(data['results']), [(0, 1, 3, 0), (2, 3, 1, 1)])
        self.assertEqual(data['remaining'], [])

    def test_projecao_do_paulistao_inclui_rebaixamento(self):
        ApiCache.objects.create(cache_key='json-round:372:2:1', kind='json-round', payload=[evento(1, 101, 102, 1, 0, ts=1), evento(2, 103, 104, 0, 0, status='notstarted', ts=5)], fetched_at=timezone.now())
        out = forecast(self.league)
        self.assertTrue(out['available'])
        total = lambda col: sum(t['probabilities'][col] for t in out['teams'])
        self.assertAlmostEqual(total('qualify'), 8, places=6)
        self.assertAlmostEqual(total('relegated'), 2, places=6)
        self.assertAlmostEqual(total('champion'), 1, places=6)
