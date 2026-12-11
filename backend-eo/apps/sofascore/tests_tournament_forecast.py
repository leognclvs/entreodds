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
        self.league = TrackedLeague.objects.create(name='Paranaense', tournament_id=382, season_id=86658, slug='paranaense-1')
        names = {g: [(10 * (1 if g == 'A' else 2) + i) for i in range(1, 7)] for g in 'AB'}
        tables = [dict(name=f'Paranaense, Group {g}', rows=[dict(position=i + 1, team={'id': tid, 'name': f'T{tid}'}, matches=6) for i, tid in enumerate(ids)])
                  for g, ids in names.items()]
        ApiCache.objects.create(cache_key='standings:382:86658', kind='standings', payload=tables, fetched_at=timezone.now())
        eid, events = 1, []
        for a in names['A']:
            for b in names['B']:
                events.append(evento(eid, a, b, 2 if a < b else 0, 1, ts=eid))
                eid += 1
        ApiCache.objects.create(cache_key='json-round:382:86658:1', kind='json-round', payload=events, fetched_at=timezone.now())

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
        self.league = TrackedLeague.objects.create(name='Paulistão', tournament_id=372, season_id=86993, slug='paulista-a1-2')
        ids = list(range(101, 117))
        rows = [dict(position=i + 1, team={'id': tid, 'name': f'T{tid}'}, matches=8) for i, tid in enumerate(ids)]
        ApiCache.objects.create(cache_key='standings:372:86993', kind='standings', payload=[dict(name='Paulista, Serie A1 2026', rows=rows)], fetched_at=timezone.now())
        # A valid 8-game calendar for every team. Partial fixtures must not
        # silently masquerade as a completed first phase.
        calendar = [evento(1000 + i*4 + offset, ids[i], ids[(i+offset) % 16], 0, 0, status='notstarted', ts=1000+i)
                    for i in range(16) for offset in range(1, 5)]
        ApiCache.objects.create(cache_key='json-round:372:86993:0', kind='json-round', payload=calendar, fetched_at=timezone.now())

    def test_tabela_unica_e_jogo_adiado_remarcado_vale_o_disputado(self):
        from .tournament_forecast import load_inputs
        adiado = evento(1, 101, 102, 0, 0, status='postponed', ts=1)
        adiado['homeScore'], adiado['awayScore'] = {}, {}
        remarcado = evento(2, 101, 102, 3, 0, ts=2)
        ApiCache.objects.create(cache_key='json-round:372:86993:6', kind='json-round', payload=[adiado, remarcado, evento(3, 103, 104, 1, 1, ts=3)], fetched_at=timezone.now())
        data, reason = load_inputs(self.league)
        self.assertIsNone(reason)
        self.assertEqual(len(data['teams']), 16)
        self.assertEqual(sorted(data['results']), [(0, 1, 3, 0), (2, 3, 1, 1)])
        self.assertEqual(len(data['remaining']), 62)

    def test_incomplete_calendar_cannot_claim_first_phase_is_finished(self):
        calendar = ApiCache.objects.get(cache_key='json-round:372:86993:0')
        calendar.payload.pop()
        calendar.save()
        out = forecast(self.league)
        self.assertFalse(out['available'])
        self.assertIn('calendário', out['reason'])

    def test_projecao_do_paulistao_inclui_rebaixamento(self):
        ApiCache.objects.create(cache_key='json-round:372:86993:1', kind='json-round', payload=[evento(1, 101, 102, 1, 0, ts=1), evento(2, 103, 104, 0, 0, status='notstarted', ts=5)], fetched_at=timezone.now())
        out = forecast(self.league)
        self.assertTrue(out['available'])
        total = lambda col: sum(t['probabilities'][col] for t in out['teams'])
        self.assertAlmostEqual(total('qualify'), 8, places=6)
        self.assertAlmostEqual(total('relegated'), 2, places=6)
        self.assertAlmostEqual(total('champion'), 1, places=6)


class ProbabilidadeOriginalTests(TestCase):
    """Confronto decidido: a probabilidade original usa só o que se sabia antes do primeiro jogo."""

    def dados(self, depois=()):
        from .tournament_forecast import PROFILES
        spec = PROFILES[382]['spec']
        teams = [dict(team_id=str(i), team_name=f'T{i}', group='A' if i < 6 else 'B', played=0, wins=0, draws=0, losses=0,
                      goals_for=0, goals_against=0, goal_diff=0, points=0) for i in range(12)]
        # time 0 goleia todo mundo antes do confronto; time 1 perde sempre
        results = [(0, b, 4, 0) for b in range(6, 12)] + [(1, b, 0, 3) for b in range(6, 12)]
        times = [100 + k for k in range(len(results))]
        results += list(depois)
        times += [900] * len(depois)
        known = {'QF3': dict(pair=(0, 1), legs=[(1, 0, 0, 1), (0, 1, 2, 0)], leg_times=[500, 600], start=500, winner=0)}
        return dict(spec=spec, teams=teams, results=results, result_times=times, known=known)

    def test_favorito_claro_recebe_probabilidade_alta(self):
        from .tournament_forecast import original_tie_probabilities
        out = original_tie_probabilities(self.dados(), simulations=1500)
        self.assertGreater(out['QF3']['first'], 0.7)
        self.assertAlmostEqual(out['QF3']['first'] + out['QF3']['second'], 1.0, places=9)

    def test_resultados_posteriores_ao_confronto_nao_mudam_a_probabilidade_original(self):
        from .tournament_forecast import original_tie_probabilities
        base = original_tie_probabilities(self.dados(), simulations=800)
        # jogos "do futuro" (ts 900 > início 500) com o time 0 perdendo de todo mundo não podem entrar na previsão original
        futuro = [(0, b, 0, 5) for b in range(6, 12)]
        com_futuro = original_tie_probabilities(self.dados(depois=futuro), simulations=800)
        self.assertEqual(base['QF3'], com_futuro['QF3'])

    def test_confronto_sem_jogos_nao_tem_probabilidade_original(self):
        from .tournament_forecast import original_tie_probabilities
        data = self.dados()
        data['known']['QF1'] = dict(pair=(2, 3), legs=[], leg_times=[], start=0, winner=None)
        self.assertNotIn('QF1', original_tie_probabilities(data, simulations=50))


class CalibracaoTests(TestCase):
    def test_unverified_edition_does_not_inherit_the_2026_regulations(self):
        from .tournament_forecast import profile_for
        from .serializers import TrackedLeagueSerializer
        for tournament in (372, 382):
            league = TrackedLeague(tournament_id=tournament, season_id=777)
            self.assertIsNone(profile_for(league))
            self.assertFalse(TrackedLeagueSerializer().get_mixed_projection(league))
            self.assertFalse(forecast(league)['available'])

    def test_resumo_com_previsao_perfeita_e_com_chute(self):
        from .tournament_forecast import summarize_calibration
        perfeita = summarize_calibration([dict(p_first=0.99, first_won=True), dict(p_first=0.01, first_won=False)])
        chute = summarize_calibration([dict(p_first=0.5, first_won=True), dict(p_first=0.5, first_won=False)])
        self.assertLess(perfeita['brier'], 0.001)
        self.assertAlmostEqual(chute['brier'], 0.25, places=9)
        self.assertAlmostEqual(chute['log_loss'], 0.6931, places=3)
        self.assertEqual(sum(b['n'] for b in chute['bins']), 4)  # cada confronto conta duas vezes

    def test_perfil_por_temporada_sobrepoe_o_regulamento(self):
        from .tournament_forecast import PROFILES, profile_for
        liga = TrackedLeague(tournament_id=382, season_id=777)
        self.assertIsNone(profile_for(liga))
        PROFILES[382]['seasons'] = {777: {'rule_note': 'regra antiga'}}
        try:
            self.assertEqual(profile_for(liga)['rule_note'], 'regra antiga')
            self.assertEqual(profile_for(liga)['spec'], PROFILES[382]['spec'])
        finally:
            del PROFILES[382]['seasons']
