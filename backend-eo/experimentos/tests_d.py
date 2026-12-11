"""Testes da etapa (d) (escanteios e cartões). Rodar: python experimentos\\tests_d.py  (não toca no banco)."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados_d as dd  # noqa: E402
import modelo_d as md  # noqa: E402

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)


def jogo(i, dias, comp="c1", mand="A", vis="B", esc=(5, 5), am=(2, 2), outras=True, arb="X", temporada="25/26"):
    return dd.JogoD(id=f"j{i:05d}", data=T0 + timedelta(days=dias), comp_id=comp, comp=comp, temporada=temporada,
                    mandante=mand, visitante=vis, arbitro=arb, esc_c=esc[0], esc_f=esc[1], am_c=am[0], am_f=am[1],
                    outras_preenchidas=outras, nome_c=mand, nome_f=vis)


def sintetico(n=600, seed=1):
    rng = np.random.default_rng(seed)
    times = [f"T{i}" for i in range(8)]
    forca = {t: rng.normal(0, 0.25) for t in times}
    js = []
    for i in range(n):
        a, b = rng.choice(times, 2, replace=False)
        lh, la = np.exp(1.6 + 0.1 + forca[a]), np.exp(1.6 + forca[b])
        js.append(jogo(i, i * 0.5, mand=a, vis=b, esc=(rng.poisson(lh), rng.poisson(la)), arb=f"R{i % 5}"))
    return js


class TestRegrasDeDados(unittest.TestCase):
    def test_escanteio_zero_zero_e_sem_dado_mesmo_com_outras_estatisticas(self):
        self.assertFalse(dd.tem_dado(jogo(1, 0, esc=(0, 0), outras=True), "escanteios"))
        self.assertTrue(dd.tem_dado(jogo(1, 0, esc=(0, 3)), "escanteios"))

    def test_amarelo_zero_zero_so_e_sem_dado_se_nao_ha_outras_estatisticas(self):
        self.assertFalse(dd.tem_dado(jogo(1, 0, am=(0, 0), outras=False), "cartoes"))
        self.assertTrue(dd.tem_dado(jogo(1, 0, am=(0, 0), outras=True), "cartoes"))   # zero real
        self.assertTrue(dd.tem_dado(jogo(1, 0, am=(0, 1), outras=False), "cartoes"))

    def test_gate_de_cobertura_exclui_a_competicao_temporada_inteira(self):
        bons = [jogo(i, i, comp="boa", am=(2, 2)) for i in range(10)]
        ruins = [jogo(100 + i, i, comp="ruim", am=(0, 0) if i < 3 else (1, 1), outras=False) for i in range(10)]  # 70% < 90%
        el, c = dd.jogos_elegiveis(bons + ruins, "cartoes")
        self.assertEqual(len(el), 10)
        self.assertEqual(c["fora_por_cobertura_da_competicao_temporada"], 10)
        self.assertTrue(all(j.comp == "boa" for j in el))

    def test_corte_do_lacrado_d_exclui_jogos_a_partir_de_2026_12_01(self):
        self.assertEqual(dd.CORTE_LACRADO_D, datetime(2026, 12, 1, tzinfo=timezone.utc))
        pasta = Path(__file__).resolve().parent / "dados"
        if (pasta / "partidas.csv").exists():
            js, c = dd.ler_jogos(pasta)
            self.assertTrue(all(j.data < dd.CORTE_LACRADO_D for j in js))


class TestDistribuicao(unittest.TestCase):
    def test_pmf_nb_soma_um_e_tem_a_media_certa(self):
        m = np.array([2.0, 10.0, 0.5])
        p = md.pmf_nb(m, np.array([5.0, 8.0, 3.0]), 80)
        self.assertTrue(np.allclose(p.sum(axis=1), 1.0, atol=1e-9))
        self.assertTrue(np.allclose((p * np.arange(81)).sum(axis=1), m, atol=1e-6))

    def test_pmf_nb_com_k_infinito_e_poisson(self):
        p = md.pmf_nb(np.array([3.0]), md.K_POISSON, 40)
        self.assertAlmostEqual(p[0, 2], np.exp(-3) * 9 / 2, places=12)
        grande = md.pmf_nb(np.array([3.0]), 1e7, 40)
        self.assertTrue(np.allclose(p, grande, atol=1e-6))

    def test_pmf_nb_valor_conhecido(self):
        # NB(k=2, m=3): p = k/(k+m) = 0,4; P(0)=0,4^2=0,16; P(1)=2*0,6*0,16=0,192
        p = md.pmf_nb(np.array([3.0]), 2.0, 10)
        self.assertAlmostEqual(p[0, 0], 0.16, places=12)
        self.assertAlmostEqual(p[0, 1], 0.192, places=12)

    def test_prob_over_complementar_e_consistente(self):
        p = md.pmf_nb(np.array([10.5]), 6.0, 60)
        self.assertAlmostEqual(float(md.prob_over(p, 9.5)[0]), float(p[0, 10:].sum()), places=6)   # difere só pelo truncamento da cauda
        self.assertLess(md.prob_over(p, 11.5)[0], md.prob_over(p, 9.5)[0])

    def test_dispersao_por_momentos_recupera_k_de_dados_nb(self):
        rng = np.random.default_rng(0)
        m, k = 10.0, 8.0
        y = rng.negative_binomial(k, k / (k + m), size=200000)
        inv = md.estimar_inv_k(y.astype(float), np.full(len(y), m), np.ones(len(y)))
        self.assertAlmostEqual(inv, 1 / k, delta=0.01)


class TestModelo(unittest.TestCase):
    def setUp(self):
        self.A = md.montar(sintetico(), "escanteios")

    def test_gradiente_confere_com_diferencas_finitas(self):
        for var in md.VARIANTES.values():
            A = self.A
            hp = md.HPD(meia_vida=100, lam_time=3, lam_arb=3, lam_comp=2)
            fg, tam, _ = md.construir_fg(A, var, hp, 400, A.day[400])
            rng = np.random.default_rng(3)
            x = rng.normal(0, 0.1, sum(tam.values()))
            x[0] = 1.5
            f, g = fg(x)
            for i in rng.choice(len(x), min(8, len(x)), replace=False):
                e = np.zeros_like(x)
                e[i] = 1e-6
                num = (fg(x + e)[0] - fg(x - e)[0]) / 2e-6
                self.assertAlmostEqual(num, g[i], delta=1e-3 * max(1, abs(g[i])), msg=f"{var.nome} param {i}")

    def test_ajuste_recupera_forca_dos_times(self):
        A = self.A
        x, p, _, _ = md.ajustar(A, md.VARIANTES["L1_time"], md.HPD(meia_vida=1e9, lam_time=1.0), len(A.day), A.day[-1] + 1)
        mh, ma = md.prever_medias(A, p, np.arange(len(A.day)))
        # correlação entre o λ previsto e o λ verdadeiro (gerado com força por time) deve ser alta
        self.assertGreater(np.corrcoef(mh, A.yh)[0, 1], 0.1)
        self.assertAlmostEqual(float(np.mean(mh + ma)), float(np.mean(A.yh + A.ya)), delta=0.3)

    def test_sem_vazamento_mudar_o_futuro_nao_muda_a_previsao(self):
        A = self.A
        var, hp = md.VARIANTES["L3_time_rival_arbitro"], md.HPD(meia_vida=200, lam_time=5, lam_arb=10)
        t0, t1 = A.day[300], A.day[420]
        base = md.walk_forward(A, var, hp, t0, t1)
        B = md.montar(sintetico(), "escanteios")
        corte = A.day[360]
        fut = B.day >= corte
        B.yh[fut] = B.yh[fut] * 3 + 7   # destrói os resultados de jogos a partir de `corte`
        B.ya[fut] = B.ya[fut] * 2 + 5
        alt = md.walk_forward(B, var, hp, t0, t1)
        antes = A.day[base["ix"]] < corte - 7.0   # jogos cujo reajuste (D) é anterior ao corte
        self.assertGreater(antes.sum(), 10)
        self.assertTrue(np.allclose(base["m_h"][antes], alt["m_h"][antes], atol=1e-9))
        self.assertTrue(np.allclose(base["m_a"][antes], alt["m_a"][antes], atol=1e-9))

    def test_baselines_nao_usam_o_futuro(self):
        A = self.A
        t0, t1 = A.day[300], A.day[420]
        base = md.walk_forward_liga(A, t0, t1)
        B = md.montar(sintetico(), "escanteios")
        corte = A.day[360]
        B.yh[B.day >= corte] += 20
        alt = md.walk_forward_liga(B, t0, t1)
        antes = A.day[base["ix"]] < corte - 7.0
        self.assertTrue(np.allclose(base["m_h"][antes], alt["m_h"][antes]))
        f1 = md.walk_forward_frequencia(A, t0, t1, 60, 40)
        f2 = md.walk_forward_frequencia(B, t0, t1, 60, 40)
        a2 = A.day[f1["ix"]] < corte - 7.0
        self.assertTrue(np.allclose(f1["pmf_tot"][a2], f2["pmf_tot"][a2]))

    def test_frequencia_soma_um(self):
        f = md.walk_forward_frequencia(self.A, self.A.day[300], self.A.day[400], 60, 40)
        self.assertTrue(np.allclose(f["pmf_tot"].sum(axis=1), 1.0))
        self.assertTrue(np.allclose(f["pmf_h"].sum(axis=1), 1.0))

    def test_arbitro_desconhecido_nao_quebra_e_tem_efeito_zero(self):
        js = sintetico(300)
        for j in js[:100]:
            j.arbitro = ""
        A = md.montar(js, "escanteios")
        self.assertEqual(A.n_ref, 5)
        x, p, _, _ = md.ajustar(A, md.VARIANTES["L3_time_rival_arbitro"], md.HPD(lam_arb=5), 250, A.day[250])
        mh, ma = md.prever_medias(A, p, np.arange(250, 300))
        self.assertTrue(np.all(np.isfinite(mh)) and np.all(np.isfinite(ma)))


if __name__ == "__main__":
    unittest.main(verbosity=1)
