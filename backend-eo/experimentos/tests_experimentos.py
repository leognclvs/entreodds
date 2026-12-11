"""
Testes automáticos da infraestrutura de backtest (100% offline: sem banco, sem rede).

Cobrem: métricas com valores calculados à mão, soma das probabilidades, ausência de vazamento temporal
(inclusive um teste de "mutação do futuro"), reprodutibilidade com semente fixa, regras de classificação
de dados e a regra de publicação por tamanho de amostra.

Rodar (de `backend-eo/`):   python experimentos\\tests_experimentos.py
"""
from __future__ import annotations

import math
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest_v0 as bt  # noqa: E402
import metricas as M  # noqa: E402
import v0_offline as v0  # noqa: E402
from apps.predictions import engine  # noqa: E402


def partida(i: int, casa: str, fora: str, gc: int, gf: int, dias: int, comp: str = "C1", temp: str = "T1", **kw) -> v0.Partida:
    """Cria uma partida sintética (xG e estatísticas com valores plausíveis, para o motor ter o que somar)."""
    base = dict(id=f"m{i}", competition_id=comp, competition_name=comp, season_id=temp, season_name=temp, format="liga",
                date=datetime(2026, 1, 1, 15, tzinfo=timezone.utc) + timedelta(days=dias), home_name=casa, away_name=fora,
                home_score=gc, away_score=gf, hxg=1.2, axg=1.0, hshots=12, ashots=10, hsot=4, asot=3, hcorners=5, acorners=4,
                hfouls=12, afouls=11, hyellow=2, ayellow=2, hpossession=52, apossession=48, hpasses=400, apasses=380,
                referee="", group_name="", matchday="")
    base.update(kw)
    return v0.Partida(**base)


def torneio_sintetico() -> list[v0.Partida]:
    times = ["A", "B", "C", "D"]
    jogos, i = [], 0
    for rodada in range(6):
        for k in range(2):
            casa, fora = (times[2 * k], times[2 * k + 1]) if rodada % 2 == 0 else (times[2 * k + 1], times[2 * k])
            jogos.append(partida(i, casa, fora, (i * 7) % 4, (i * 5) % 3, rodada * 7 + k))
            i += 1
    return jogos


class TestMetricas(unittest.TestCase):
    def test_brier_1x2_perfeito_e_uniforme(self):
        y = np.array([0, 1, 2])
        perfeito = np.eye(3)
        self.assertTrue(np.allclose(M.brier_1x2(perfeito, y), 0.0))
        uniforme = np.full((3, 3), 1 / 3)
        # (1-1/3)^2 + 2*(1/3)^2 = 4/9 + 2/9 = 2/3 (calculado à mão)
        self.assertTrue(np.allclose(M.brier_1x2(uniforme, y), 2 / 3))

    def test_logloss_uniforme_e_ln3(self):
        self.assertTrue(np.allclose(M.logloss_1x2(np.full((2, 3), 1 / 3), np.array([0, 2])), math.log(3)))

    def test_rps_exemplo_a_mao(self):
        # previsão (0,5; 0,3; 0,2), resultado = fora (índice 2): F1=0,5 F2=0,8; O1=0 O2=0
        # RPS = ((0,5-0)^2 + (0,8-0)^2)/2 = (0,25+0,64)/2 = 0,445
        self.assertAlmostEqual(float(M.rps_1x2(np.array([[0.5, 0.3, 0.2]]), np.array([2]))[0]), 0.445, places=12)
        # resultado = casa: O1=1 O2=1 -> ((0,5-1)^2 + (0,8-1)^2)/2 = (0,25+0,04)/2 = 0,145
        self.assertAlmostEqual(float(M.rps_1x2(np.array([[0.5, 0.3, 0.2]]), np.array([0]))[0]), 0.145, places=12)

    def test_rps_respeita_ordem(self):
        p = np.array([[0.8, 0.1, 0.1]])  # confiante na casa
        self.assertLess(M.rps_1x2(p, np.array([1]))[0], M.rps_1x2(p, np.array([2]))[0])  # errar por empate dói menos que por fora

    def test_binarios(self):
        self.assertAlmostEqual(float(M.brier_bin(np.array([0.7]), np.array([1.0]))[0]), 0.09, places=12)
        self.assertAlmostEqual(float(M.logloss_bin(np.array([0.5]), np.array([1.0]))[0]), math.log(2), places=12)
        self.assertEqual(float(M.acerto_bin(np.array([0.5]), np.array([1.0]))[0]), 0.0)  # p == 0,5 não conta como acerto

    def test_wilson(self):
        lo, hi = M.wilson(50, 100)
        self.assertAlmostEqual(lo, 0.4038, places=3)  # valor de referência conhecido
        self.assertAlmostEqual(hi, 0.5962, places=3)
        self.assertTrue(all(math.isnan(v) for v in M.wilson(0, 0)))
        lo0, hi0 = M.wilson(0, 10)
        self.assertEqual(lo0, 0.0)
        self.assertGreater(hi0, 0.0)

    def test_calibracao_contagens(self):
        p = np.array([0.05, 0.05, 0.95, 1.0, 0.5])
        y = np.array([0.0, 1.0, 1.0, 1.0, 0.0])
        c = M.curva_calibracao(p, y, 10)
        self.assertEqual(sum(f["n"] for f in c), 5)
        self.assertEqual(c[0]["n"], 2)          # faixa 0-10%
        self.assertEqual(c[9]["n"], 2)          # 0,95 e 1,0 caem na última faixa
        self.assertAlmostEqual(c[0]["freq_observada"], 0.5)

    def test_calibracao_perfeita_tem_ece_zero(self):
        p = np.array([0.25] * 4 + [0.75] * 4)
        y = np.array([1, 0, 0, 0, 1, 1, 1, 0], dtype=float)
        self.assertAlmostEqual(M.erro_calibracao_esperado(p, y), 0.0, places=12)

    def test_classe_amostra(self):
        self.assertEqual(M.classe_amostra(299), "indicativo")
        self.assertEqual(M.classe_amostra(300), "publicavel")
        self.assertEqual(M.classe_amostra(100), "indicativo")
        self.assertEqual(M.classe_amostra(99), "amostra_insuficiente")

    def test_reprodutibilidade_bootstrap(self):
        v = np.random.default_rng(1).random(200)
        a = M.resumo_ic(v, M.indices_bootstrap(200, M.rng_do_grupo("liga X")))
        b = M.resumo_ic(v, M.indices_bootstrap(200, M.rng_do_grupo("liga X")))
        c = M.resumo_ic(v, M.indices_bootstrap(200, M.rng_do_grupo("liga Y")))
        self.assertEqual(a, b)                  # mesma semente => resultado idêntico
        self.assertNotEqual(a["ic_baixo"], c["ic_baixo"])  # grupo diferente => sorteio diferente
        self.assertLessEqual(a["ic_baixo"], a["media"])
        self.assertGreaterEqual(a["ic_alto"], a["media"])

    def test_diferenca_pareada_detecta_melhora(self):
        rng = np.random.default_rng(3)
        pior = rng.random(500) + 0.3
        melhor = pior - 0.3 + rng.normal(0, 0.01, 500)
        r = M.resumo_diferenca(melhor, pior, M.indices_bootstrap(500, M.rng_do_grupo("t")))
        self.assertLess(r["ic_alto"], 0.0)


class TestMotorEProbabilidades(unittest.TestCase):
    def test_poisson_a_mao(self):
        self.assertAlmostEqual(engine.poisson_pmf(1.0, 0), math.exp(-1), places=12)
        self.assertAlmostEqual(engine.poisson_pmf(2.0, 2), 2 * math.exp(-2), places=12)  # 2^2 e^-2 / 2! = 2e^-2

    def test_soma_1x2_igual_a_massa_da_matriz(self):
        for lh, la in [(1.4, 1.1), (0.2, 0.2), (3.0, 0.5), (5.0, 5.0)]:
            m = engine.build_score_matrix(lh, la)
            massa = sum(sum(r) for r in m.matrix)
            soma_1x2 = engine._home_win_prob(m) + engine._draw_prob(m) + engine._away_win_prob(m)
            self.assertAlmostEqual(soma_1x2, massa, places=12)
            self.assertLessEqual(massa, 1.0 + 1e-12)

    def test_massa_perdida_na_cauda_caracterizacao(self):
        # Caracteriza o achado B5 da auditoria: o corte em 10 gols perde massa; desprezível em λ típico, não no teto λ=5.
        tipica = 1 - sum(sum(r) for r in engine.build_score_matrix(1.4, 1.1).matrix)
        teto = 1 - sum(sum(r) for r in engine.build_score_matrix(5.0, 5.0).matrix)
        self.assertLess(tipica, 1e-6)
        self.assertGreater(teto, 0.01)

    def test_mercados_coerentes_entre_si(self):
        m = engine.build_score_matrix(1.5, 1.0)
        hs = engine.TeamStrength("A", 1, 1, 1)
        mercados = {x.id: x for x in engine.generate_all_markets(m, hs, hs, "A", "B")}
        casa, empate, fora = (o.probability for o in mercados["1x2"].outcomes)
        dupla = {o.label: o.probability for o in mercados["chance-dupla"].outcomes}
        self.assertAlmostEqual(dupla["A ou Empate (1X)"], casa + empate, places=12)
        over = {o.label: o.probability for o in mercados["over-under-total"].outcomes}
        self.assertAlmostEqual(over["Over 2.5"] + over["Under 2.5"], 1.0, places=12)
        btts = {o.label: o.probability for o in mercados["btts"].outcomes}
        self.assertAlmostEqual(btts["Sim"] + btts["Não"], 1.0, places=12)


class TestSemVazamentoTemporal(unittest.TestCase):
    def setUp(self):
        self.jogos = torneio_sintetico()
        self.motor = v0.MotorV0Offline(sorted(self.jogos, key=lambda p: (p.date, p.id)), {}, {}, engine.PredictionSettingsData())

    def test_anteriores_so_com_data_estritamente_menor(self):
        alvo = self.jogos[8]
        for a in self.motor.anteriores(alvo):
            self.assertLess(a.date, alvo.date)
            self.assertEqual((a.competition_id, a.season_id), (alvo.competition_id, alvo.season_id))

    def test_jogo_do_mesmo_instante_nao_entra(self):
        alvo = self.jogos[2]
        gemeo = partida(99, "A", "C", 5, 0, 7)  # mesmo instante de jogos[2]? força a data igual
        gemeo.date = alvo.date
        motor = v0.MotorV0Offline(sorted(self.jogos + [gemeo], key=lambda p: (p.date, p.id)), {}, {}, engine.PredictionSettingsData())
        self.assertNotIn(gemeo.id, [a.id for a in motor.anteriores(alvo)])

    def test_mutacao_do_futuro_nao_muda_a_previsao(self):
        """Se mudarmos radicalmente os RESULTADOS posteriores ao jogo alvo, a previsão desse jogo não pode mudar."""
        ordenados = sorted(self.jogos, key=lambda p: (p.date, p.id))
        alvo = ordenados[8]
        antes = self.motor.prever(alvo)
        self.assertIsNotNone(antes)
        for futuro in ordenados[9:]:
            futuro.home_score, futuro.away_score, futuro.hxg, futuro.axg = 9, 0, 6.0, 0.0
        depois = v0.MotorV0Offline(ordenados, {}, {}, engine.PredictionSettingsData()).prever(alvo)
        self.assertEqual(antes.lambda_home, depois.lambda_home)
        self.assertEqual(antes.lambda_away, depois.lambda_away)

    def test_minimo_de_partidas(self):
        primeiro = sorted(self.jogos, key=lambda p: (p.date, p.id))[0]
        self.assertIsNone(self.motor.prever(primeiro))  # sem histórico => None, como o serviço real

    def test_baseline_de_frequencia_so_usa_o_passado(self):
        f = bt.FrequenciaLiga()
        self.assertEqual(f.p_1x2("C1"), (1 / 3, 1 / 3, 1 / 3))   # sem passado => igual
        self.assertEqual(f.p_bin("C1", ("total", 2.5)), 0.5)
        f.atualizar("C1", 0, {("total", 2.5): True}, 3, 1)
        self.assertAlmostEqual(f.p_1x2("C1")[0], 2 / 4)           # (1+1)/(1+3)
        self.assertAlmostEqual(f.p_bin("C1", ("total", 2.5)), 2 / 3)
        self.assertEqual(f.p_1x2("OUTRA"), (1 / 3, 1 / 3, 1 / 3))  # competições não se misturam


class TestRegrasDeDados(unittest.TestCase):
    def test_classificacao_xg(self):
        sem_certo = partida(1, "A", "B", 1, 0, 0, hxg=0, axg=0, hshots=0, ashots=0)
        avisar = partida(2, "A", "B", 1, 0, 0, hxg=0, axg=0, hshots=9, ashots=7)
        um_lado = partida(3, "A", "B", 1, 0, 0, hxg=0, axg=0.8)
        com = partida(4, "A", "B", 1, 0, 0)
        self.assertEqual(bt.classificar_xg(sem_certo), "sem_dado_certo")
        self.assertEqual(bt.classificar_xg(avisar), "sem_dado_AVISAR")
        self.assertEqual(bt.classificar_xg(um_lado), "xg_um_lado_zero")
        self.assertEqual(bt.classificar_xg(com), "com_xg")

    def test_resultados_reais(self):
        p = partida(1, "A", "B", 2, 1, 0, hcorners=6, acorners=5, hyellow=2, ayellow=3)
        y, bins = bt.resultados_reais(p, True, True)
        self.assertEqual(y, 0)
        self.assertTrue(bins[("total", 2.5)])        # 3 gols > 2,5
        self.assertFalse(bins[("total", 3.5)])
        self.assertTrue(bins[("btts", 0.0)])
        self.assertTrue(bins[("escanteios", 10.5)])  # 11 > 10,5
        self.assertTrue(bins[("cartoes", 4.5)])      # 5 amarelos > 4,5
        _, sem_portao = bt.resultados_reais(p, False, False)
        self.assertNotIn(("escanteios", 9.5), sem_portao)  # ligas com dados limitados não avaliam escanteios/cartões


if __name__ == "__main__":
    unittest.main(verbosity=2)
