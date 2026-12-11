"""
Testes da etapa (c): Dixon-Coles, recalibração online (sem vazamento), flags, configuração e dias de descanso.
Rodar (de `backend-eo/`):   python experimentos\\tests_c.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recalibracao as rc  # noqa: E402
import v0c  # noqa: E402
import v1_modelo as m1  # noqa: E402
from tests_experimentos import partida  # noqa: E402
from tests_v1 import dados_sinteticos  # noqa: E402


class TestDixonColes(unittest.TestCase):
    def test_rho_zero_e_igual_ao_poisson_e_soma_um(self):
        lh, la = np.array([1.4, 0.6, 2.2]), np.array([1.1, 0.9, 0.5])
        base = m1.distribuicao_placar(lh, la)
        dc0 = m1.distribuicao_placar(lh, la, 0.0)
        self.assertTrue(np.allclose(base, dc0, atol=1e-15))
        dc = m1.distribuicao_placar(lh, la, -0.08)
        self.assertTrue(np.allclose(dc.sum(axis=(1, 2)), 1.0))
        self.assertTrue((dc >= 0).all())

    def test_rho_negativo_aumenta_00_e_11_e_diminui_10_e_01(self):
        lh, la = np.array([1.3]), np.array([1.1])
        b = m1.distribuicao_placar(lh, la)[0]
        d = m1.distribuicao_placar(lh, la, -0.10)[0]
        self.assertGreater(d[0, 0], b[0, 0])
        self.assertGreater(d[1, 1], b[1, 1])
        self.assertLess(d[1, 0], b[1, 0])
        self.assertLess(d[0, 1], b[0, 1])

    def test_tau_a_mao(self):
        # λ_c = λ_f = 1, ρ = −0,1: τ00 = 1 − 1·1·(−0,1) = 1,1 ; τ11 = 1 − (−0,1) = 1,1 ; τ10 = τ01 = 1 + 1·(−0,1) = 0,9
        m_b = v0c.matriz(np.array([1.0]), np.array([1.0]), normalizar=False)[0]
        m_d = m1.distribuicao_placar(np.array([1.0]), np.array([1.0]), -0.1)[0]
        massa = (m_b * np.array([[1.1 if (h, a) in ((0, 0), (1, 1)) else 0.9 if (h, a) in ((1, 0), (0, 1)) else 1.0 for a in range(11)] for h in range(11)])).sum()
        self.assertAlmostEqual(m_d[0, 0], m_b[0, 0] * 1.1 / massa, places=12)
        self.assertAlmostEqual(m_d[1, 0], m_b[1, 0] * 0.9 / massa, places=12)

    def test_rho_estimado_perto_de_zero_em_dados_poisson_independentes(self):
        d = dados_sinteticos(n_jogos=2500, seed=21)
        hp = m1.HP(meia_vida=None, lam_gamma=1.0)
        x = m1.ajustar(d, hp, 2500, 700.0, max_iter=150)
        rho = m1.estimar_rho(d, hp, x, 2500, 700.0)
        self.assertLess(abs(rho), 0.06)            # dados sem dependência: ρ ≈ 0 (dentro do ruído)

    def test_rho_zero_com_poucos_jogos_de_placar_baixo(self):
        d = dados_sinteticos(n_jogos=100, seed=22)
        d.gh[:], d.ga[:] = 5.0, 4.0                # nenhum placar baixo
        x = np.zeros(m1.n_parametros(d, m1.HP()))
        self.assertEqual(m1.estimar_rho(d, m1.HP(), x, 100, 700.0), 0.0)


class TestRecalibracao(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(5)
        self.p = rng.uniform(0.05, 0.95, 4000)
        verdadeiro = rc._sig(1.6 * rc._logit(self.p) - 0.3)      # o modelo é "excessivamente cauteloso" e viesado
        self.y = (rng.uniform(size=4000) < verdadeiro).astype(float)

    @staticmethod
    def _ll(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))

    def test_platt_recupera_parametros_e_melhora_log_loss(self):
        par = rc.ajustar("platt", self.p, self.y)
        self.assertAlmostEqual(par[0], 1.6, delta=0.2)
        self.assertAlmostEqual(par[1], -0.3, delta=0.15)
        self.assertLess(self._ll(rc.aplicar("platt", par, self.p), self.y), self._ll(self.p, self.y))

    def test_beta_melhora_log_loss(self):
        par = rc.ajustar("beta", self.p, self.y)
        self.assertLess(self._ll(rc.aplicar("beta", par, self.p), self.y), self._ll(self.p, self.y))

    def test_isotonica_e_monotona(self):
        xs, ys = rc.ajustar("iso", self.p, self.y)
        self.assertTrue(np.all(np.diff(ys) >= -1e-12))
        sai = rc.aplicar("iso", (xs, ys), np.linspace(0.05, 0.95, 50))
        self.assertTrue(np.all(np.diff(sai) >= -1e-12))

    def test_online_nao_usa_o_futuro_nem_o_atraso(self):
        n = 2000
        datas = np.datetime64("2026-01-01T12:00") + (np.arange(n) // 10).astype("timedelta64[D]")
        p, y = self.p[:n], self.y[:n]
        a, ativo = rc.aplicar_online(datas, p, y, "platt")
        y2 = y.copy()
        y2[1500:] = 1.0 - y2[1500:]                             # muda TODOS os resultados a partir da linha 1500
        b, _ = rc.aplicar_online(datas, p, y2, "platt")
        # tudo cujo treino só enxerga linhas < 1500 (com 1 dia de atraso e refit semanal) permanece idêntico
        limite = np.where(datas >= datas[1500] - np.timedelta64(rc.REFIT_DIAS + 1, "D"))[0][0]
        self.assertTrue(np.array_equal(a[:limite], b[:limite]))

    def test_online_e_identidade_com_pouco_treino_e_isotonica_exige_amostra_grande(self):
        datas = np.datetime64("2026-01-01") + np.arange(200).astype("timedelta64[D]")
        out, ativo = rc.aplicar_online(datas, self.p[:200], self.y[:200], "platt")
        self.assertTrue(np.array_equal(out, self.p[:200]))      # < 300 previsões: identidade
        self.assertFalse(ativo.any())
        datas2 = np.datetime64("2026-01-01") + (np.arange(1400) // 5).astype("timedelta64[D]")
        _, ativo_iso = rc.aplicar_online(datas2, self.p[:1400], self.y[:1400], "iso")
        self.assertFalse(ativo_iso.any())                       # < 1.500 previsões: a isotônica nunca fica ativa

    def test_1x2_soma_um(self):
        rng = np.random.default_rng(6)
        P = rng.dirichlet([3, 2, 2], 900)
        y = rng.integers(0, 3, 900)
        datas = np.datetime64("2026-01-01") + (np.arange(900) // 3).astype("timedelta64[D]")
        Q, _ = rc.recalibrar_1x2_online(datas, P, y, "platt")
        self.assertTrue(np.allclose(Q.sum(axis=1), 1.0))


class TestFlagsConfigEDescanso(unittest.TestCase):
    def test_flags(self):
        f = m1.flags_confianca(np.array([0, 3, 4, 20]), np.array([10, 10, 4, 0]))
        self.assertEqual(list(f["baixa_confianca"]), [True, True, False, True])   # < 4 jogos em algum time
        self.assertEqual(list(f["sem_historico"]), [True, False, False, True])    # 0 jogos em algum time
        self.assertEqual(list(f["n_jogos_casa"]), [0, 3, 4, 20])

    def test_config_padrao_e_a_versao_simples(self):
        c = m1.ConfigV1()
        self.assertEqual((c.mando, c.rating, c.dc, c.recal, c.descanso), ("global", "simples", False, None, False))

    def test_descanso_usa_so_datas_passadas(self):
        a = partida(1, "A", "B", 1, 0, 0)
        b = partida(2, "C", "A", 2, 2, 3)        # A jogou há 3 dias; C é a primeira vez (descanso assumido = 7)
        c = partida(3, "A", "D", 0, 1, 5)        # A jogou há 2 dias; D é a primeira vez (7)
        d1 = m1.construir_dados([a, b, c], {}, {}, {})
        # jogo b: casa C (7 dias) x fora A (3 dias) -> (7 − 3)/7 ; jogo c: casa A (2 dias) x fora D (7) -> (2 − 7)/7
        self.assertAlmostEqual(d1.desc[1], 4 / 7, places=12)
        self.assertAlmostEqual(d1.desc[2], -5 / 7, places=12)
        for p in (a, b, c):                      # mudar RESULTADOS não pode alterar o descanso
            p.home_score, p.away_score = 9, 0
        d2 = m1.construir_dados([a, b, c], {}, {}, {})
        self.assertTrue(np.array_equal(d1.desc, d2.desc))


if __name__ == "__main__":
    unittest.main(verbosity=1)
