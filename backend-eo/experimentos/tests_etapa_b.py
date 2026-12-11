"""
Testes da etapa (b): v0-corrigida (B1..B5), escala, baselines, seleção online e AUSÊNCIA DE VAZAMENTO.
100% offline. Rodar (de `backend-eo/`):   python experimentos\\tests_etapa_b.py
"""
from __future__ import annotations

import sys
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest_b as bb_run  # noqa: E402
import baselines_b as base  # noqa: E402
import v0_offline as v0  # noqa: E402
import v0c  # noqa: E402
from apps.predictions import engine  # noqa: E402
from tests_experimentos import partida, torneio_sintetico  # noqa: E402

CFG = engine.PredictionSettingsData()


def motor(jogos):
    return v0.MotorV0Offline(sorted(jogos, key=lambda p: (p.date, p.id)), {}, {}, CFG)


class TestFidelidadeAoV0(unittest.TestCase):
    def test_sem_correcoes_reproduz_o_motor_v0(self):
        jogos = torneio_sintetico()
        for j in jogos[:6]:           # varia xG para exercitar as contas
            j.hxg, j.axg = 0.3 + 0.2 * len(j.id), 1.5
        m = motor(jogos)
        comparados = 0
        for p in m.partidas:
            real = m.prever(p)
            pr = v0c.preparar(m, p, {})
            self.assertEqual(real is None, pr is None)
            if real is None:
                continue
            lh, la = v0c.lambdas_da_variante(pr, v0c.Opcoes(), CFG)
            self.assertAlmostEqual(lh, real.lambda_home, places=12)
            self.assertAlmostEqual(la, real.lambda_away, places=12)
            comparados += 1
        self.assertGreater(comparados, 3)

    def test_matriz_vetorizada_igual_a_do_motor(self):
        m = v0c.matriz(np.array([1.3]), np.array([0.9]))[0]
        ref = engine.build_score_matrix(1.3, 0.9).matrix
        self.assertTrue(np.allclose(m, np.array(ref), atol=1e-15))


class TestCorrecoes(unittest.TestCase):
    def setUp(self):
        self.jogos = torneio_sintetico()
        self.m = motor(self.jogos)
        self.alvo = sorted(self.jogos, key=lambda p: (p.date, p.id))[10]
        self.pr_xg = lambda ok: v0c.preparar(self.m, self.alvo, {j.id: ok for j in self.jogos})

    def test_b1_xg_ausente_nao_influencia_e_v0_sim(self):
        sem_xg = {j.id: False for j in self.jogos}
        pr1 = v0c.preparar(self.m, self.alvo, sem_xg)
        l1 = v0c.lambdas_da_variante(pr1, v0c.Opcoes(b1=True), CFG)
        for j in self.jogos:                      # muda radicalmente o xG (que é "ausente"): B1 não pode mudar
            j.hxg, j.axg = 9.0, 9.0
        pr2 = v0c.preparar(self.m, self.alvo, sem_xg)
        l2 = v0c.lambdas_da_variante(pr2, v0c.Opcoes(b1=True), CFG)
        self.assertEqual(l1, l2)
        self.assertNotEqual(v0c.lambdas_da_variante(pr1, v0c.Opcoes(), CFG), v0c.lambdas_da_variante(pr2, v0c.Opcoes(), CFG))

    def test_b1_cai_para_gols_quando_nao_ha_xg(self):
        """Sem nenhum jogo com xG, o termo de xG some e os demais pesos somam 1 (renormalizados)."""
        pr = v0c.preparar(self.m, self.alvo, {j.id: False for j in self.jogos})
        a1, _ = v0c.forca(pr.ag_c, pr.ctx_c, pr.geral_c, "casa", pr.liga, v0c.Opcoes(b1=True), CFG)
        self.assertTrue(np.isfinite(a1) and a1 > 0)
        self.assertIsNone(pr.liga.xg_ok)

    def test_b2a_eficiencia_neutra_quando_nao_ha_big_chances_scored(self):
        ag = v0c.Agg(n=5, gf=7, ga=6, xg_raw=6.0, wxg_raw=3.0, wsum_all=4.0, shots=60, poss=50.0, bc=10, bcs=0, forma=["W", "D", "L", "W", "D"])
        liga = v0c.Liga(gols=2.8, xg_v0=2.8, xg_ok=2.8, chutes=24, mu_casa=1.5, mu_fora=1.3, xgmu_casa=1.5, xgmu_fora=1.3, ppg=1.4)
        a0, _ = v0c.forca(ag, ag, True, "casa", liga, v0c.Opcoes(), CFG)
        a1, _ = v0c.forca(ag, ag, True, "casa", liga, v0c.Opcoes(b2a=True), CFG)
        self.assertAlmostEqual(a1 / a0, 1 / 0.8, places=12)   # tira o ×0,8 (conversão 0)

    def test_b2b_time_de_forma_media_vale_um(self):
        ag = v0c.Agg(n=5, gf=7, ga=6, xg_raw=6.0, wxg_raw=3.0, wsum_all=4.0, shots=60, poss=50.0, forma=["W", "D", "D", "L", "L"])  # 1,0 ponto/jogo? (3+1+1)/5 = 1,0
        liga = v0c.Liga(gols=2.8, xg_v0=2.8, xg_ok=2.8, chutes=24, mu_casa=1.5, mu_fora=1.3, xgmu_casa=1.5, xgmu_fora=1.3, ppg=1.0)
        # com ppg da liga = 1,0 e o time fazendo 1,0, o fator da forma é 1,0 (no v0 seria 1,0/2 = 0,5)
        ag.forma = ["W", "D", "D", "L", "L"]
        self.assertAlmostEqual(v0c._pontos_forma(ag.forma) / liga.ppg, 1.0)

    def test_b3_defesa_com_peso_total_usa_so_os_fatores(self):
        ag = v0c.Agg(n=5, gf=7, ga=5, xg_raw=6.0, xga_raw=5.0, wxg_raw=3.0, wxga_raw=2.5, wsum_all=4.0, shots=60, poss=50.0, forma=["W"] * 5)
        liga = v0c.Liga(gols=2.8, xg_v0=2.8, xg_ok=2.8, chutes=24, mu_casa=1.5, mu_fora=1.3, xgmu_casa=1.5, xgmu_fora=1.3, ppg=1.4)
        _, d_v0 = v0c.forca(ag, ag, True, "casa", liga, v0c.Opcoes(), CFG)
        _, d_total = v0c.forca(ag, ag, True, "casa", liga, v0c.Opcoes(peso_defesa=1.0), CFG)
        self.assertLess(abs(d_v0 - 1.0), abs(d_total - 1.0))   # com 5% fica quase 1,0; com 100% se afasta de 1,0

    def test_b4_lambda_total_coerente_com_a_liga(self):
        liga = v0c.Liga(gols=2.9, xg_v0=2.9, xg_ok=2.9, chutes=24, mu_casa=1.6, mu_fora=1.3, xgmu_casa=1.6, xgmu_fora=1.3, ppg=1.4)
        lh, la = v0c.lambdas(1.0, 1.0, 1.0, 1.0, liga, v0c.Opcoes(b4=True), CFG)
        self.assertAlmostEqual(lh + la, 2.9, places=12)           # times médios => total = média da liga
        lh0, la0 = v0c.lambdas(1.0, 1.0, 1.0, 1.0, liga, v0c.Opcoes(), CFG)
        self.assertGreater(lh0 + la0, 2.9)                        # v0: 1,45×1,25 + 1,45 = 3,26 (infla ~12%)

    def test_b5_normaliza_a_matriz(self):
        bruta = v0c.matriz(np.array([5.0]), np.array([5.0]), False)[0].sum()
        norm = v0c.matriz(np.array([5.0]), np.array([5.0]), True)[0].sum()
        self.assertLess(bruta, 0.999)
        self.assertAlmostEqual(norm, 1.0, places=12)
        mk = v0c.mercados(v0c.matriz(np.array([5.0]), np.array([5.0]), True))
        self.assertAlmostEqual(float(mk["1x2"].sum()), 1.0, places=12)


class TestSemVazamento(unittest.TestCase):
    def test_escolha_online_nao_usa_o_futuro_nem_o_proprio_jogo(self):
        n = 40
        datas = np.array([np.datetime64("2026-01-01T15:00") + np.timedelta64(2 * i, "D") for i in range(n)])
        rng = np.random.default_rng(0)
        perdas = rng.random((3, n))
        esc = base.escolher_online(perdas, datas)
        mut = perdas.copy()
        mut[:, 20:] = np.array([[0.0], [9.0], [9.0]])      # muda o jogo 20 e TODO o futuro
        esc2 = base.escolher_online(mut, datas)
        self.assertTrue(np.array_equal(esc[:20], esc2[:20]))   # nada antes do jogo 20 pode mudar
        self.assertEqual(esc[0], 0)                            # sem passado => padrão

    def test_escolha_online_respeita_o_atraso_de_um_dia(self):
        datas = np.array([np.datetime64("2026-01-01T15:00"), np.datetime64("2026-01-01T20:00"), np.datetime64("2026-01-03T15:00")])
        perdas = np.array([[5.0, 0.0, 0.0], [0.0, 0.0, 0.0]])  # jogo 0: config 0 péssima; config 1 ótima
        esc = base.escolher_online(perdas, datas, padrao=0)
        self.assertEqual(esc[1], 0)    # 5 h depois: o resultado do jogo 0 ainda não conta (atraso de 1 dia) => padrão
        self.assertEqual(esc[2], 1)    # 2 dias depois: já conta => escolhe a config 1

    def test_escala_nao_usa_o_futuro(self):
        n = 30
        datas = np.array([np.datetime64("2026-01-01T15:00") + np.timedelta64(3 * i, "D") for i in range(n)])
        lh, la = np.full(n, 1.0), np.full(n, 0.8)
        comps = np.array(["C"] * n)
        hs, as_ = np.full(n, 2), np.full(n, 1)
        a = bb_run.escala(lh, la, datas, comps, hs, as_, "comp")
        hs2 = hs.copy()
        hs2[15:] = 9                                      # muda os resultados a partir do jogo 15
        b = bb_run.escala(lh, la, datas, comps, hs2, as_, "comp")
        self.assertTrue(np.allclose(a[0][:16], b[0][:16]))   # até o jogo 15 (ele mesmo não conta) nada muda
        self.assertFalse(np.allclose(a[0][20:], b[0][20:]))

    def test_poisson_liga_so_passado_e_mesmo_instante_nao_entra(self):
        jogos = sorted(torneio_sintetico(), key=lambda p: (p.date, p.id))
        alvo = jogos[8]
        base_l = base.poisson_liga(jogos, {alvo.id})[alvo.id]
        alvo.home_score, alvo.away_score = 9, 9           # o resultado do PRÓPRIO jogo não pode influenciar
        self.assertEqual(base.poisson_liga(jogos, {alvo.id})[alvo.id], base_l)
        gemeo = partida(98, "A", "C", 7, 7, 0)
        gemeo.date = alvo.date                            # outro jogo no MESMO instante também não entra
        com_gemeo = sorted(jogos + [gemeo], key=lambda p: (p.date, p.id))
        self.assertEqual(base.poisson_liga(com_gemeo, {alvo.id})[alvo.id], base_l)

    def test_elo_usa_o_rating_antes_do_proprio_jogo(self):
        jogos = sorted(torneio_sintetico(), key=lambda p: (p.date, p.id))
        ids = {j.id: ("", "") for j in jogos}
        p1, _ = base.elo_probabilidades(jogos, ids)
        i = 8
        jogos[i].home_score, jogos[i].away_score = 9, 0   # muda só o resultado do jogo i
        p2, _ = base.elo_probabilidades(jogos, ids)
        self.assertTrue(np.allclose(p1[:, :i + 1], p2[:, :i + 1], equal_nan=True))   # até o jogo i inclusive: igual
        self.assertFalse(np.allclose(p1[:, i + 1:], p2[:, i + 1:], equal_nan=True))  # depois: muda

    def test_probabilidades_do_elo_somam_um(self):
        jogos = sorted(torneio_sintetico(), key=lambda p: (p.date, p.id))
        p, _ = base.elo_probabilidades(jogos, {j.id: ("", "") for j in jogos})
        v = p[~np.isnan(p[:, :, 0])]
        self.assertTrue(np.allclose(v.sum(axis=1), 1.0))
        self.assertTrue((v >= 0).all())


if __name__ == "__main__":
    unittest.main(verbosity=1)
