"""Validação do placar na importação (`transform.regular_goals` / `resolve_score`) e gols no caminho de previsão do Sofascore sem a disputa de pênaltis."""
from django.test import SimpleTestCase

from apps.sofascore import collector, transform


def _period(text, home, away):
    return {"incidentType": "period", "text": text, "homeScore": home, "awayScore": away}


def _goal(home, away, is_home=True):
    return {"incidentType": "goal", "isHome": is_home, "homeScore": home, "awayScore": away}


# Bloco de placar REAL e incoerente que a fonte devolveu para Blumenau x São Luiz (Série D, 27/06/2026).
BLUMENAU = {"current": 1, "display": 0, "penalties": 1, "normaltime": 1, "period1": 0, "period2": 1, "extra1": 0, "extra2": 0}
SAO_LUIZ = {"current": 2, "display": -1, "penalties": 3, "normaltime": 1, "period1": 1, "period2": 0, "extra1": 0, "extra2": 0}
INCIDENTES = [_period("PEN", 1, 3), {"incidentType": "penaltyShootout", "homeScore": 1, "awayScore": 3}, _period("FT", 1, 1), _goal(1, 1), _period("HT", 0, 1), _goal(0, 1, False)]


class RegularGoalsTests(SimpleTestCase):
    def test_valor_negativo_ou_menor_que_o_tempo_normal_nunca_e_devolvido(self):
        self.assertEqual(transform.regular_goals(BLUMENAU), 1)       # display 0 < tempo normal 1
        self.assertEqual(transform.regular_goals(SAO_LUIZ), 1)       # display -1

    def test_sem_tempo_normal_um_negativo_vira_sem_placar(self):
        self.assertIsNone(transform.regular_goals({"current": -1}))
        self.assertIsNone(transform.regular_goals({"current": 2, "display": -1, "penalties": 3}))

    def test_blocos_coerentes_continuam_iguais(self):
        self.assertEqual(transform.regular_goals({"current": 2}), 2)
        self.assertEqual(transform.regular_goals({"current": 0, "display": 0, "normaltime": 0}), 0)
        self.assertEqual(transform.regular_goals({"current": 4, "display": 1, "penalties": 3, "normaltime": 0}), 1)     # prorrogação: display acima do tempo normal
        self.assertEqual(transform.regular_goals({"current": 1, "display": 1, "normaltime": 0, "extra2": 1}), 1)
        self.assertIsNone(transform.regular_goals(None))


class GoalsFromIncidentsTests(SimpleTestCase):
    def test_os_dois_sinais_concordam(self):
        self.assertEqual(transform.goals_from_incidents(INCIDENTES), (1, 1))

    def test_disputa_de_penaltis_nao_entra(self):
        self.assertEqual(transform.goals_from_incidents([_period("PEN", 5, 4), _period("FT", 0, 0)]), (0, 0))

    def test_prorrogacao_usa_o_marcador_do_fim_da_prorrogacao(self):
        self.assertEqual(transform.goals_from_incidents([_period("ET", 1, 0), _goal(1, 0), _period("FT", 0, 0)]), (1, 0))

    def test_incidentes_incompletos_ou_contraditorios_nao_servem(self):
        self.assertIsNone(transform.goals_from_incidents([_period("FT", 2, 0), _goal(1, 0)]))                 # falta um gol
        self.assertIsNone(transform.goals_from_incidents([_period("FT", 4, 2), _goal(0, 1), _goal(2, 4)]))    # lados trocados
        self.assertIsNone(transform.goals_from_incidents([_goal(1, 0)]))                                       # sem marcador de fim
        self.assertIsNone(transform.goals_from_incidents([]))
        self.assertIsNone(transform.goals_from_incidents(None))


class ResolveScoreTests(SimpleTestCase):
    def test_jogo_real_usa_os_incidentes_e_registra_a_origem(self):
        self.assertEqual(transform.resolve_score(BLUMENAU, SAO_LUIZ, INCIDENTES), (1, 1, "incidentes_da_fonte"))

    def test_bloco_invalido_sem_incidentes_usa_o_tempo_normal(self):
        self.assertEqual(transform.resolve_score(BLUMENAU, SAO_LUIZ, None), (1, 1, "tempo_normal_do_bloco"))

    def test_bloco_coerente_vale_quando_os_incidentes_estao_incompletos(self):
        casa, fora = {"current": 2, "normaltime": 2}, {"current": 0, "normaltime": 0}
        self.assertEqual(transform.resolve_score(casa, fora, [_period("FT", 2, 0), _goal(1, 0)]), (2, 0, "placar_da_fonte"))
        self.assertEqual(transform.resolve_score(casa, fora, None), (2, 0, "placar_da_fonte"))

    def test_incidentes_que_concordam_entre_si_e_contrariam_o_bloco_prevalecem(self):
        self.assertEqual(transform.resolve_score({"current": 3}, {"current": 0}, [_period("FT", 2, 0), _goal(2, 0)]), (2, 0, "incidentes_da_fonte"))

    def test_sem_nenhuma_fonte_valida_nao_ha_placar(self):
        self.assertEqual(transform.resolve_score({"current": -1}, {"current": 0}, None), (None, None, "sem_placar_valido"))


def _evento(id_, casa, fora, placar_casa, placar_fora):
    return {"id": id_, "homeTeam": {"id": casa}, "awayTeam": {"id": fora}, "homeScore": placar_casa, "awayScore": placar_fora, "status": {"type": "finished"}}


class SofascorePenaltisTests(SimpleTestCase):
    """Jogo decidido nos pênaltis: 1 x 1 no tempo normal e 5 x 4 na disputa. O `current` da fonte diz 6 x 5."""

    JOGO = _evento(1, 10, 20, {"current": 6, "display": 1, "penalties": 5, "normaltime": 1}, {"current": 5, "display": 1, "penalties": 4, "normaltime": 1})

    def test_gols_do_time_nao_somam_a_disputa(self):
        s = collector.collect_team_stats([self.JOGO], 10, "A", stats_cache={"event-stats:1": []})
        self.assertEqual((s.goals_scored, s.goals_conceded), (1, 1))
        self.assertEqual(s.recent_form, ["D"])
        self.assertEqual((s.first_half_goals_scored, s.second_half_goals_scored), (0.5, 0.5))

    def test_visitante_tambem(self):
        s = collector.collect_team_stats([self.JOGO], 20, "B", stats_cache={"event-stats:1": []})
        self.assertEqual((s.goals_scored, s.goals_conceded, s.clean_sheets), (1, 1, 0))

    def test_media_da_liga_nao_soma_a_disputa(self):
        self.assertEqual(collector.collect_league_averages([self.JOGO]).goals_per_game, 2.0)

    def test_bloco_invalido_da_fonte(self):
        jogo = _evento(2, 10, 20, BLUMENAU, SAO_LUIZ)
        s = collector.collect_team_stats([jogo], 20, "B", stats_cache={"event-stats:2": []})
        self.assertEqual((s.goals_scored, s.goals_conceded), (1, 1))
        self.assertEqual(collector.collect_league_averages([jogo]).goals_per_game, 2.0)
