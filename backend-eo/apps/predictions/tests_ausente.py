"""
Regra "v0c-xg" (estatística ausente NÃO vira zero) em `collector.py` + `engine.py`.

1. CHAVE DESLIGADA = comportamento atual, idêntico. Os valores de referência abaixo foram calculados com o `engine.py` do commit ANTERIOR à regra
   (HEAD no momento da implementação) sobre os mesmos jogos, com o preenchimento de zero de sempre.
2. CHAVE LIGADA: ausente fica vazio, a média só usa jogos com o dado, e o peso de um componente sem nenhum dado é redistribuído.

Sem banco: usa objetos simples no lugar de `catalog.Match` e troca as duas leituras de banco do coletor (jogadores e eventos de gol) por vazio.
"""
import os
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from . import collector, engine
from .tests_ausente_fixture import JOGOS


class _QS(list):
    def only(self, *a, **k):
        return self


def _sem_banco():
    return (
        mock.patch.object(collector, "standings_lib", SimpleNamespace(sum_player_stats_by_match_side=lambda ids: {})),
        mock.patch.object(collector, "MatchEvent", SimpleNamespace(objects=SimpleNamespace(filter=lambda **k: _QS()))),
    )


def _do_time(time):
    return [m for m in JOGOS if time in (m.home_team_name, m.away_team_name)]


class _Base(SimpleTestCase):
    def setUp(self):
        for p in _sem_banco():
            p.start()
            self.addCleanup(p.stop)

    def com_regra(self, valor="v0c-xg"):
        p = mock.patch.dict(os.environ, {collector.REGRA_ENV: valor})
        p.start()
        self.addCleanup(p.stop)

    def sem_regra(self):
        p = mock.patch.dict(os.environ)
        p.start()
        os.environ.pop(collector.REGRA_ENV, None)
        self.addCleanup(p.stop)


class ChaveDesligadaTests(_Base):
    """Padrão (sem variável), valor vazio e qualquer valor diferente de `v0c-xg`: o v0 de sempre, com os zeros."""

    GOLDEN_A = dict(matches_played=3, xg_total=1.8, xga_total=0.9, weighted_xg=1.8, weighted_xga=0.9, shots_total=26.0, shots_on_target_total=9.0,
                    corners_for=13.0, corners_against=7.0, fouls_total=20.0, yellow_cards_total=2.0, passes_total=950.0, possession_avg=38.3)
    GOLDEN_B = dict(matches_played=3, xg_total=1.2, xga_total=0.5, weighted_xg=1.08, weighted_xga=0.45, shots_total=21.0, shots_on_target_total=4.0,
                    corners_for=5.0, corners_against=5.0, fouls_total=12.0, yellow_cards_total=1.0, passes_total=400.0, possession_avg=17.3)
    # calculados com o engine.py do commit anterior à regra
    GOLDEN_ENGINE = dict(attack_A=0.9950876229609562, defense_A=1.0190712962962962, attack_B=1.0827317433267467, defense_B=1.075,
                         lambda_home=1.157078631349949, lambda_away=1.0624690806833805)

    def _confere(self):
        sa = collector.collect_team_stats(_do_time("A"), "A")
        sb = collector.collect_team_stats(_do_time("B"), "B")
        for campo, esperado in self.GOLDEN_A.items():
            self.assertEqual(getattr(sa, campo), esperado, f"A.{campo}")
        for campo, esperado in self.GOLDEN_B.items():
            self.assertEqual(getattr(sb, campo), esperado, f"B.{campo}")
        self.assertTrue(sa.xg_available and sa.shots_available and sa.possession_available)
        liga = collector.collect_league_averages(JOGOS)
        self.assertEqual((liga.goals_per_game, liga.xg_per_game, liga.shots_per_game), (2.0, 1.07, 17.0))
        self.assertTrue(liga.xg_available and liga.shots_available)
        cfg = engine.PredictionSettingsData()
        ha = engine.calculate_team_strength(sa, sa, liga, cfg)
        hb = engine.calculate_team_strength(sb, sb, liga, cfg)
        lh, la = engine.calculate_lambdas(ha, hb, liga, cfg.home_advantage_factor)
        g = self.GOLDEN_ENGINE
        self.assertAlmostEqual(ha.attack_strength, g["attack_A"], places=12)
        self.assertAlmostEqual(ha.defense_strength, g["defense_A"], places=12)
        self.assertAlmostEqual(hb.attack_strength, g["attack_B"], places=12)
        self.assertAlmostEqual(hb.defense_strength, g["defense_B"], places=12)
        self.assertAlmostEqual(lh, g["lambda_home"], places=12)
        self.assertAlmostEqual(la, g["lambda_away"], places=12)

    def test_sem_variavel_e_igual_ao_v0(self):
        self.sem_regra()
        self.assertFalse(collector.regra_ausente_ativa())
        self._confere()

    def test_valor_vazio_ou_outro_tambem_desliga(self):
        for valor in ("", "off", "v0", "hibrido", "V0C"):
            with self.subTest(valor=valor):
                self.com_regra(valor)
                self.assertFalse(collector.regra_ausente_ativa())
                self._confere()

    def test_funcoes_publicas_sao_as_originais_quando_desligada(self):
        self.sem_regra()
        a = collector.collect_team_stats(_do_time("A"), "A")
        b = collector._collect_team_stats_v0(_do_time("A"), "A")
        self.assertEqual(a, b)
        self.assertEqual(collector.collect_league_averages(JOGOS), collector._collect_league_averages_v0(JOGOS))


class ChaveLigadaColetorTests(_Base):
    def setUp(self):
        super().setUp()
        self.com_regra()

    def test_time_a_ausente_fica_vazio_e_media_so_dos_jogos_com_dado(self):
        s = collector.collect_team_stats(_do_time("A"), "A")          # g1 (completo, com xG), g2 (completo, sem xG), g3 (sem estatística)
        self.assertEqual(s.matches_played, 3)
        # xG só do g1 (1,8 pró e 0,9 contra) => o motor, dividindo por 3, enxerga 1,8 e 0,9 por jogo (não 0,6 e 0,3 como antes)
        self.assertEqual(s.xg_total, 5.4)
        self.assertEqual(s.xga_total, 2.7)
        self.assertAlmostEqual(s.weighted_xg / (1 + 0.9 + 0.81), 1.8, places=2)   # xG ponderado por jogo: só o peso do jogo com xG conta
        self.assertEqual(s.shots_total, 39.0)                          # (14 + 12) / 2 = 13 por jogo
        self.assertEqual(s.shots_on_target_total, 13.5)
        self.assertEqual(s.corners_for, 19.5)
        self.assertEqual(s.corners_against, 10.5)
        self.assertEqual(s.fouls_total, 30.0)
        self.assertEqual(s.passes_total, 1425.0)
        self.assertEqual(s.possession_avg, 57.5)
        self.assertFalse(s.xg_available)                                # só 1 jogo com xG (< 3): o componente de xG é desligado no motor
        self.assertTrue(s.shots_available and s.possession_available)

    def test_amarelo_zero_em_jogo_completo_e_real_e_em_jogo_sem_dado_e_ausente(self):
        a = collector.collect_team_stats(_do_time("A"), "A")
        # g1 = 2 (completo), g2 = 0 (completo: zero REAL), g3 = sem estatística (fora): média (2 + 0) / 2 = 1 por jogo
        self.assertEqual(a.yellow_cards_total, 3.0)
        b = collector.collect_team_stats(_do_time("B"), "B")
        # g3 sem estatística e g6 PARCIAL (só chutes) não preenchem zero: só o g4 (1 amarelo) conta => 1 por jogo
        self.assertEqual(b.yellow_cards_total, 3.0)

    def test_jogo_parcial_nao_preenche_zero(self):
        b = collector.collect_team_stats(_do_time("B"), "B")         # g3 (sem), g4 (completo c/ xG), g6 (parcial: só chutes)
        self.assertEqual(b.shots_total, 31.5)                          # chutes de g4 (12) e g6 (9): média 10,5
        self.assertEqual(b.possession_avg, 52.0)                      # posse só no g4
        self.assertEqual(b.corners_for, 15.0)                         # escanteios só no g4 (5), 5 por jogo
        self.assertEqual(b.xg_total, 3.6)                              # xG só no g4 (1,2)
        # o g4 é o 2º da lista (i = 1, peso 0,9): xG ponderado por jogo = 1,2 (só o peso do jogo com xG conta)
        self.assertAlmostEqual(b.weighted_xg / (1 + 0.9 + 0.81), 1.2, places=2)

    def test_time_sem_nenhum_jogo_com_xg_marca_indisponivel(self):
        d = collector.collect_team_stats([m for m in JOGOS if m.id in ("g2", "g6")], "D")    # nenhum dos dois tem xG
        self.assertFalse(d.xg_available)
        self.assertEqual(d.xg_total, 0.0)
        self.assertTrue(d.shots_available)
        self.assertTrue(d.possession_available)                       # g2 tem posse

    def test_time_sem_posse_nem_chutes_marca_indisponivel(self):
        so_placar = collector.collect_team_stats([m for m in JOGOS if m.id == "g3"], "A")
        self.assertFalse(so_placar.xg_available)
        self.assertFalse(so_placar.shots_available)
        self.assertFalse(so_placar.possession_available)
        self.assertEqual(so_placar.shots_total, 0.0)

    def test_liga_media_so_dos_jogos_com_dado(self):
        liga = collector.collect_league_averages(JOGOS)
        self.assertEqual(liga.goals_per_game, 2.0)                    # gols continuam de todos os jogos
        self.assertEqual(liga.xg_per_game, 2.13)                      # (2,7 + 1,7 + 2,0) / 3 jogos com xG (antes: 6,4 / 6 = 1,07)
        self.assertEqual(liga.shots_per_game, 20.4)                   # 102 / 5 jogos com chutes (antes: 17,0)
        self.assertTrue(liga.xg_available and liga.shots_available)

    def test_liga_com_menos_de_3_jogos_com_xg_desliga_o_xg(self):
        liga = collector.collect_league_averages([m for m in JOGOS if m.id in ("g1", "g4", "g2")])      # só 2 jogos com xG
        self.assertFalse(liga.xg_available)
        self.assertTrue(liga.shots_available)

    def test_minimo_de_3_jogos_com_xg_no_time(self):
        com3 = [m for m in JOGOS if m.id in ("g1", "g4", "g5")]       # C: g1 (casa de A), g4 (fora de B) e g5 (casa de C) => 3 jogos de C com xG
        self.assertTrue(collector.collect_team_stats(com3, "C").xg_available)
        com2 = [m for m in JOGOS if m.id in ("g1", "g4", "g2")]
        self.assertFalse(collector.collect_team_stats(com2, "C").xg_available)

    def test_liga_sem_xg_nem_chutes(self):
        liga = collector.collect_league_averages([m for m in JOGOS if m.id == "g3"])
        self.assertFalse(liga.xg_available)
        self.assertFalse(liga.shots_available)

    def test_sem_historico_devolve_o_mesmo_de_antes(self):
        s = collector.collect_team_stats([], "A")
        self.assertEqual(s.matches_played, 0)
        self.assertTrue(s.xg_available)


class ChaveLigadaMotorTests(SimpleTestCase):
    """O motor com componente indisponível: peso 0 e redistribuição; com os padrões (tudo disponível) é o v0 de sempre."""

    def _stats(self, **extra):
        base = dict(team_name="T", matches_played=4, goals_scored=6, goals_conceded=4, xg_total=0.0, xga_total=0.0, shots_total=48, possession_avg=52.0,
                    recent_form=["W", "D", "L", "W"], weighted_xg=0.0, weighted_xga=0.0)
        base.update(extra)
        return engine.TeamAggregatedStats(**base)

    def test_sem_xg_o_peso_e_redistribuido_proporcionalmente(self):
        cfg = engine.PredictionSettingsData()
        liga = engine.LeagueAverages(goals_per_game=2.6, xg_per_game=2.7, shots_per_game=24.0)
        s = self._stats(xg_available=False)
        r = engine.calculate_team_strength(s, s, liga, cfg)
        w = engine.normalize_weights(cfg)
        resto = w.goals + w.recent_form + w.home_advantage + w.possession + w.shots          # tudo menos o xG
        gols = (6 / 4) / (2.6 / 2)
        chutes = (48 / 4) / (24.0 / 2)
        forma = engine._compute_form_points(["W", "D", "L", "W"]) / 2.0
        ctx = (6 / 4) / (2.6 / 2)                                                              # contexto sem xG: só gols
        posse = 52.0 / 50
        esperado = (w.goals * gols + w.shots * chutes + w.recent_form * forma + w.home_advantage * ctx + w.possession * posse) / resto
        self.assertAlmostEqual(r.attack_strength, esperado, places=12)
        # defesa sem xG: só o fator de gols sofridos (a liga fica 1,3 por time; time sofre 1,0 por jogo)
        fator = min((2.6 / 2) / max(4 / 4, 0.05), 3.0)
        self.assertAlmostEqual(r.defense_strength, w.defense * fator + (1 - w.defense) * 1.0, places=12)

    def test_sem_chutes_nem_posse_redistribui_entre_os_que_restam(self):
        cfg = engine.PredictionSettingsData()
        liga = engine.LeagueAverages(goals_per_game=2.6, xg_per_game=2.7, shots_per_game=24.0)
        s = self._stats(xg_total=5.0, xga_total=4.0, weighted_xg=5.0 * 0.9, weighted_xga=4.0 * 0.9, shots_available=False, possession_available=False)
        r = engine.calculate_team_strength(s, s, liga, cfg)
        w = engine.normalize_weights(cfg)
        resto = w.xg + w.goals + w.recent_form + w.home_advantage
        pesos_soma = 1 + 0.9 + 0.81 + 0.729
        lg_x = 2.7 / 2
        xg_w = (5.0 * 0.9 / pesos_soma) / lg_x
        gols = (6 / 4) / (2.6 / 2)
        forma = engine._compute_form_points(["W", "D", "L", "W"]) / 2.0
        ctx = (((6 / 4) + (5.0 / 4)) / 2) / (2.6 / 2)
        esperado = (w.xg * xg_w + w.goals * gols + w.recent_form * forma + w.home_advantage * ctx) / resto
        self.assertAlmostEqual(r.attack_strength, esperado, places=12)

    def test_liga_sem_xg_desliga_o_xg_de_todos(self):
        cfg = engine.PredictionSettingsData()
        liga_sem = engine.LeagueAverages(goals_per_game=2.6, xg_per_game=2.7, shots_per_game=24.0, xg_available=False)
        s = self._stats(xg_total=5.0, xga_total=4.0, weighted_xg=4.5, weighted_xga=3.6)
        com_xg_so_no_time = engine.calculate_team_strength(s, s, engine.LeagueAverages(goals_per_game=2.6, xg_per_game=2.7, shots_per_game=24.0), cfg)
        sem_xg_na_liga = engine.calculate_team_strength(s, s, liga_sem, cfg)
        so_gols = engine.calculate_team_strength(self._stats(xg_available=False), self._stats(xg_available=False), liga_sem, cfg)
        self.assertNotAlmostEqual(com_xg_so_no_time.attack_strength, sem_xg_na_liga.attack_strength, places=6)
        self.assertAlmostEqual(sem_xg_na_liga.attack_strength, so_gols.attack_strength, places=12)     # xG do time é ignorado quando a liga não tem
        self.assertAlmostEqual(sem_xg_na_liga.defense_strength, so_gols.defense_strength, places=12)

    def test_padroes_nao_mudam_o_motor(self):
        """Com `xg_available`, `shots_available` e `possession_available` em True (padrão) o resultado é o de antes dos campos existirem."""
        cfg = engine.PredictionSettingsData()
        liga = engine.LeagueAverages(goals_per_game=2.6, xg_per_game=2.7, shots_per_game=24.0)
        s = self._stats(xg_total=5.0, xga_total=4.0, weighted_xg=4.5, weighted_xga=3.6)
        r = engine.calculate_team_strength(s, s, liga, cfg)
        w = engine.normalize_weights(cfg)
        esperado = (w.xg * ((4.5 / 3.439) / 1.35) + w.goals * ((6 / 4) / 1.3) + w.shots * ((48 / 4) / 12.0) + w.recent_form * (engine._compute_form_points(["W", "D", "L", "W"]) / 2.0)
                    + w.home_advantage * ((((6 / 4) + (5.0 / 4)) / 2) / 1.3) + w.possession * (52.0 / 50))
        self.assertAlmostEqual(r.attack_strength, esperado, places=12)


class SofascoreTests(_Base):
    """Mesma chave e mesma regra no caminho do Sofascore (`apps.sofascore.collector`)."""

    GOLDEN_OFF = dict(matches_played=5, goals_scored=5.0, goals_conceded=5.0, xg_total=3.5, xga_total=2.5, shots_total=47.0, shots_on_target_total=17.0, corners_for=23.0,
                      corners_against=0, yellow_cards_total=5.0, possession_avg=44.0, weighted_xg=2.99, weighted_xga=2.04)       # calculados com o coletor do commit anterior

    def _coletar(self, eventos=None):
        from apps.sofascore import collector as sofa
        return sofa.collect_team_stats(eventos or EVENTOS_SOFA, 1, "A", stats_cache=STATS_SOFA)

    def test_desligada_e_igual_ao_commit_anterior(self):
        from .tests_ausente_fixture import EVENTOS_SOFA  # noqa: F401
        self.sem_regra()
        r = self._coletar()
        for campo, esperado in self.GOLDEN_OFF.items():
            self.assertEqual(getattr(r, campo), esperado, campo)
        self.assertEqual(r.recent_form, ["W", "D", "L", "D", "W"])
        self.assertTrue(r.xg_available and r.shots_available and r.possession_available)

    def test_ligada_ausente_nao_vira_zero(self):
        self.com_regra()
        r = self._coletar()                                            # e3 sem estatística; e2 sem xG; xG em 3 jogos (e1, e4, e5) => disponível
        self.assertTrue(r.xg_available)
        self.assertEqual(r.xg_total, 5.83)                             # (1,8 + 1,0 + 0,7) / 3 × 5 jogos
        self.assertEqual(r.xga_total, 4.17)
        self.assertEqual(r.shots_total, 58.75)                         # (14 + 12 + 10 + 11) / 4 × 5
        self.assertEqual(r.shots_on_target_total, 21.25)
        self.assertEqual(r.corners_for, 28.75)
        self.assertEqual(r.possession_avg, 55.0)
        self.assertEqual(r.yellow_cards_total, 6.25)                   # e2 completo sem a chave = 0 real; e3 sem estatística fica fora: (2 + 0 + 1 + 2) / 4 × 5

    def test_ligada_com_menos_de_3_jogos_com_xg_desliga_o_xg(self):
        self.com_regra()
        from apps.sofascore import collector as sofa
        r = sofa.collect_team_stats(EVENTOS_SOFA[:4], 1, "A", stats_cache=STATS_SOFA)      # xG só em e1 e e4
        self.assertFalse(r.xg_available)
        self.assertTrue(r.shots_available)


from .tests_ausente_fixture import EVENTOS_SOFA, STATS_SOFA  # noqa: E402
