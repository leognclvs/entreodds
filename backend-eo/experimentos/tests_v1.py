"""
Testes da v1: gradiente, recuperação de parâmetros, shrinkage, ancoragem, xG ausente, pesos, AUSÊNCIA DE VAZAMENTO
e proteção do conjunto lacrado. Rodar (de `backend-eo/`):   python experimentos\\tests_v1.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lacrado  # noqa: E402
import v0_offline as v0  # noqa: E402
import v1_modelo as m1  # noqa: E402


def dados_sinteticos(n_times=12, n_jogos=900, seed=1, gamma_verd=None, omega_verd=None, mu=0.1, h0=0.25) -> m1.DadosV1:
    rng = np.random.default_rng(seed)
    gamma = rng.normal(0, 0.45, n_times) if gamma_verd is None else gamma_verd
    omega = rng.normal(0, 0.1, n_times) if omega_verd is None else omega_verd
    hk = rng.integers(0, n_times, n_jogos)
    ak = (hk + rng.integers(1, n_times, n_jogos)) % n_times
    s = 0.5 * (gamma[hk] - gamma[ak])
    o = 0.5 * (omega[hk] + omega[ak])
    gh = rng.poisson(np.exp(mu + h0 + s + o)).astype(float)
    ga = rng.poisson(np.exp(mu - s + o)).astype(float)
    t = np.sort(rng.uniform(0, 700, n_jogos))
    d = m1.DadosV1(t=t, comp=np.zeros(n_jogos, int), hk=hk, ak=ak, hk_c=hk.copy(), ak_c=ak.copy(), gh=gh, ga=ga,
                   xh=np.full(n_jogos, np.nan), xa=np.full(n_jogos, np.nan), season_start=np.zeros(n_jogos), n_comp=1,
                   n_team=n_times, n_team_c=n_times, ids=[str(i) for i in range(n_jogos)])
    d.gamma_verd, d.omega_verd = gamma, omega
    return d


class TestGradienteEAjuste(unittest.TestCase):
    def test_gradiente_confere_com_diferencas_finitas(self):
        d = dados_sinteticos(n_jogos=300)
        hp = m1.HP(meia_vida=200.0)
        fg, x0 = m1.construir_fg(d, hp, 300, 700.0)
        x = np.random.default_rng(0).normal(0, 0.1, len(x0))
        f, g = fg(x)
        for k in np.random.default_rng(1).choice(len(x), 12, replace=False):
            e = np.zeros_like(x)
            e[k] = 1e-6
            num = (fg(x + e)[0] - fg(x - e)[0]) / 2e-6
            self.assertAlmostEqual(g[k], num, delta=1e-4 * max(1.0, abs(num)))

    def test_recupera_forca_verdadeira(self):
        d = dados_sinteticos(n_jogos=2500, seed=3)
        hp = m1.HP(lam_gamma=0.5, lam_omega=2.0, meia_vida=None)
        x = m1.ajustar(d, hp, 2500, 700.0, max_iter=200)
        _, _, _, _, gam, _ = m1._desempacotar(x, 1, d.n_team)
        gam = gam - gam.mean()
        verd = d.gamma_verd - d.gamma_verd.mean()
        self.assertGreater(np.corrcoef(gam, verd)[0, 1], 0.95)
        self.assertAlmostEqual(x[1], 0.25, delta=0.08)  # mando

    def test_mais_ridge_encolhe_para_a_liga_media(self):
        d = dados_sinteticos(n_jogos=400, seed=4)
        fraco = m1.ajustar(d, m1.HP(lam_gamma=0.5, meia_vida=None), 400, 700.0, max_iter=150)
        forte = m1.ajustar(d, m1.HP(lam_gamma=200.0, meia_vida=None), 400, 700.0, max_iter=150)
        g = lambda x: m1._desempacotar(x, 1, d.n_team)[4]
        self.assertLess(np.abs(g(forte)).sum(), 0.3 * np.abs(g(fraco)).sum())

    def test_ancoragem_omega_enorme_zera_o_desvio_de_total(self):
        d = dados_sinteticos(n_jogos=500, seed=5, omega_verd=np.random.default_rng(9).normal(0, 0.4, 12))
        livre = m1.ajustar(d, m1.HP(lam_omega=1.0, meia_vida=None), 500, 700.0, max_iter=150)
        ancora = m1.ajustar(d, m1.HP(lam_omega=1e7, meia_vida=None), 500, 700.0, max_iter=150)
        om = lambda x: m1._desempacotar(x, 1, d.n_team)[5]
        self.assertLess(np.abs(om(ancora)).max(), 1e-4)
        self.assertGreater(np.abs(om(livre)).max(), 0.05)

    def test_otimizador_resolve_quadratica(self):
        A = np.diag([1.0, 10.0, 100.0])
        b = np.array([1.0, -2.0, 3.0])
        x = m1.lbfgs(lambda x: (0.5 * x @ A @ x - b @ x, A @ x - b), np.zeros(3), max_iter=100, gtol=1e-10)
        self.assertTrue(np.allclose(x, np.linalg.solve(A, b), atol=1e-7))


class TestSemVazamento(unittest.TestCase):
    def test_futuro_nao_altera_o_ajuste(self):
        d = dados_sinteticos(n_jogos=300, seed=6)
        hp = m1.HP(meia_vida=300.0)
        a = m1.ajustar(d, hp, 200, 350.0)
        d.gh[200:], d.ga[200:] = 15.0, 0.0        # muda TODOS os resultados após o corte de treino
        d.xh[200:] = 9.0
        b = m1.ajustar(d, hp, 200, 350.0)
        self.assertTrue(np.array_equal(a, b))

    def test_xg_ausente_nunca_vira_zero(self):
        d = dados_sinteticos(n_jogos=50, seed=7)
        d.xh[:25], d.xa[:25] = 1.2, 0.9          # primeiros 25 com xG; os demais ausentes (NaN)
        w, yh, ya = m1.pesos_e_alvos(d, m1.HP(alfa_xg=0.5, meia_vida=None), 50, 700.0)
        self.assertTrue(np.allclose(yh[:25], 0.5 * d.gh[:25] + 0.5 * 1.2))
        self.assertTrue(np.array_equal(yh[25:], d.gh[25:]))   # sem xG: só gols (não "metade dos gols")
        _, yh1, _ = m1.pesos_e_alvos(d, m1.HP(alfa_xg=1.0, meia_vida=None), 50, 700.0)
        self.assertTrue(np.array_equal(yh1, d.gh[:50]))

    def test_pesos_decaimento_e_temporada_anterior(self):
        d = dados_sinteticos(n_jogos=40, seed=8)
        d.t = np.linspace(0, 390, 40)
        d.season_start = np.where(d.t < 200, 0.0, 200.0)   # duas temporadas; a atual começa no dia 200
        w, _, _ = m1.pesos_e_alvos(d, m1.HP(meia_vida=100.0, kappa=1.0), 40, 400.0)
        self.assertAlmostEqual(w[0], 0.5 ** (400 / 100), places=12)
        w2, _, _ = m1.pesos_e_alvos(d, m1.HP(meia_vida=None, kappa=0.4), 40, 400.0)
        self.assertTrue(np.allclose(w2[d.t < 200], 0.4) and np.allclose(w2[d.t >= 200], 1.0))
        w3, _, _ = m1.pesos_e_alvos(d, m1.HP(meia_vida=None, kappa=0.0), 40, 400.0)
        self.assertTrue(np.all(w3[d.t < 200] == 0.0))

    def test_rating_nao_compartilhado_tem_mais_parametros(self):
        d = dados_sinteticos()
        self.assertGreaterEqual(m1.n_parametros(d, m1.HP(compartilhado=False)), m1.n_parametros(d, m1.HP(compartilhado=True)))

    def test_distribuicao_de_placar_soma_um(self):
        m = m1.distribuicao_placar(np.array([1.4, 5.0, 0.3]), np.array([1.1, 5.0, 0.3]))
        self.assertTrue(np.allclose(m.sum(axis=(1, 2)), 1.0))


class TestLacrado(unittest.TestCase):
    def test_dev_nao_contem_jogos_lacrados_e_o_conjunto_nao_mudou(self):
        if not (v0.PASTA_DADOS / "partidas.csv").exists():
            self.skipTest("dados extraídos ausentes")
        dev, lados, gt = lacrado.carregar_dev()
        self.assertTrue(all(p.date < lacrado.CORTE for p in dev))
        self.assertTrue(all(k[0] in {p.id for p in dev} for k in list(lados)[:2000]))
        lacrado.verificar_integridade()   # hash e contagem iguais aos registrados em DECISOES.md
        todas = v0.carregar_partidas()
        validos_lacrados = [p for p in todas if p.home_name and p.away_name and p.date >= lacrado.CORTE]
        self.assertEqual(len(validos_lacrados), lacrado.N_LACRADO)
        self.assertEqual(len(dev), len(todas) - sum(1 for p in todas if p.date >= lacrado.CORTE))


class TestDescanso(unittest.TestCase):
    def test_descanso_desligado_nao_afeta_o_ajuste_nem_depende_de_lam_beta(self):
        d = dados_sinteticos(n_jogos=300, seed=12)
        d.desc = np.random.default_rng(0).uniform(-1, 1, 300)   # covariável com ruído: se vazar para o ajuste, o teste pega
        a = m1.ajustar(d, m1.HP(usa_descanso=False, lam_beta=5.0), 300, 700.0, max_iter=100)
        b = m1.ajustar(d, m1.HP(usa_descanso=False, lam_beta=1e6), 300, 700.0, max_iter=100)
        self.assertTrue(np.allclose(a, b, atol=1e-8))
        self.assertEqual(a[-1], 0.0)                              # β exatamente 0
        d.desc = np.zeros(300)
        c = m1.ajustar(d, m1.HP(usa_descanso=False), 300, 700.0, max_iter=100)
        self.assertTrue(np.allclose(a, c, atol=1e-8))             # e o resultado é o mesmo sem nenhuma covariável

    def test_descanso_ligado_recupera_efeito_simulado(self):
        rng = np.random.default_rng(13)
        n_t, n = 10, 3000
        gamma = rng.normal(0, 0.3, n_t)
        hk = rng.integers(0, n_t, n)
        ak = (hk + rng.integers(1, n_t, n)) % n_t
        desc = rng.uniform(-1, 1, n)
        beta = 0.30
        gh = rng.poisson(np.exp(0.1 + 0.25 + 0.5 * (gamma[hk] - gamma[ak]) + beta * desc)).astype(float)
        ga = rng.poisson(np.exp(0.1 - 0.5 * (gamma[hk] - gamma[ak]) - beta * desc)).astype(float)
        d = m1.DadosV1(t=np.sort(rng.uniform(0, 700, n)), comp=np.zeros(n, int), hk=hk, ak=ak, hk_c=hk.copy(), ak_c=ak.copy(), gh=gh, ga=ga,
                       xh=np.full(n, np.nan), xa=np.full(n, np.nan), season_start=np.zeros(n), n_comp=1, n_team=n_t, n_team_c=n_t,
                       ids=[str(i) for i in range(n)], desc=desc)
        x = m1.ajustar(d, m1.HP(usa_descanso=True, lam_beta=0.1, meia_vida=None, lam_gamma=1.0), n, 700.0, max_iter=200)
        self.assertAlmostEqual(x[-1], beta, delta=0.08)


class TestProtocolo(unittest.TestCase):
    def test_blocos_e_janelas_ficam_antes_do_lacrado_e_a_selecao_antes_do_bloco(self):
        import protocolo_v1 as pr
        corte = np.datetime64(lacrado.CORTE.replace(tzinfo=None))
        for nome, (ini, fim, (iv_ini, iv_fim)) in pr.BLOCOS.items():
            self.assertLessEqual(np.datetime64(fim), corte)             # nenhum bloco passa do corte
            self.assertLessEqual(np.datetime64(iv_fim), np.datetime64(ini))  # a seleção usa só dados ANTERIORES ao bloco
            self.assertLess(np.datetime64(iv_ini), np.datetime64(iv_fim))

    def test_grade_tem_valores_distintos_e_cobre_o_padrao(self):
        import protocolo_v1 as pr
        chaves = {tuple(sorted(g.items())) for g in pr.GRADE}
        self.assertEqual(len(chaves), len(pr.GRADE))

    def test_refit_diario_nao_usa_jogos_do_proprio_dia(self):
        import protocolo_v1 as pr
        d = dados_sinteticos(n_jogos=400, seed=11)
        d.t = np.linspace(0, 200, 400)          # ~2 jogos por dia
        idx = np.arange(300, 340)
        a = pr.rodar_janela(d, m1.HP(meia_vida=100.0), idx, max_iter=15)[0]
        d.gh[300:], d.ga[300:] = 9.0, 0.0       # muda o resultado de TODOS os jogos da janela e depois
        b = pr.rodar_janela(d, m1.HP(meia_vida=100.0), idx[:1], max_iter=15)[0]
        self.assertAlmostEqual(a[0], b[0], places=10)   # a previsão do 1º jogo da janela não depende dos resultados da janela


if __name__ == "__main__":
    unittest.main(verbosity=1)
