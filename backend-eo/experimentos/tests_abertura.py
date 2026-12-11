"""
Testes do script de abertura do lacrado: regra R1 por tipo, inconclusivo, trava, recusas e ensaio. NENHUM teste abre o lacrado real.
Rodar (de `backend-eo/`):   python experimentos\\tests_abertura.py
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abrir_lacrado as ab  # noqa: E402
import avaliacao_final as af  # noqa: E402

REGRAS = {
    "margem_nao_inferioridade_1x2": {"brier": 0.005, "rps": 0.005},
    "tipos_com_regra_de_inconclusivo": ["misto", "copa"],
}


def r(media, lo, hi):
    return {"media": media, "ic_baixo": lo, "ic_alto": hi}


MELHOR = dict(a_brier=r(-0.006, -0.010, 0.001), a_rps=r(-0.002, -0.004, 0.001), b_over=r(-0.002, -0.004, -0.0001), b_placar=r(-0.04, -0.06, -0.02),
              c_over=r(-0.005, -0.02, 0.01), c_btts=r(0.001, -0.01, 0.012))


class TestRegraR1(unittest.TestCase):
    def test_liga_que_passa_nas_tres_condicoes_adota_c1(self):
        d = af.decisao_R1(**MELHOR, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)
        self.assertTrue(d["ok_a"] and d["ok_b"] and d["ok_c"])
        self.assertEqual(d["veredito"], "C1 adotado")

    def test_margem_e_estrita_limite_superior_igual_a_margem_falha(self):
        ruim = dict(MELHOR, a_brier=r(-0.001, -0.007, 0.005))     # limite superior = margem: NÃO é < margem
        d = af.decisao_R1(**ruim, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)
        self.assertFalse(d["ok_a"])
        self.assertEqual(d["veredito"], "híbrido (C4)")

    def test_rps_tambem_precisa_passar(self):
        ruim = dict(MELHOR, a_rps=r(0.001, -0.002, 0.006))
        self.assertFalse(af.decisao_R1(**ruim, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)["ok_a"])

    def test_b_exige_melhora_com_evidencia_ic_inteiro_abaixo_de_zero(self):
        # melhor no ponto, mas o IC contém 0: pela emenda H9 NÃO passa em (b) e o veredito é o híbrido, mesmo com (a) e (c) ok
        d = af.decisao_R1(**dict(MELHOR, b_over=r(-0.002, -0.006, 0.002)), ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)
        self.assertTrue(d["ok_a"] and d["ok_c"])
        self.assertFalse(d["ok_b"])
        self.assertEqual(d["veredito"], "híbrido (C4)")
        d2 = af.decisao_R1(**dict(MELHOR, b_placar=r(-0.04, -0.07, 0.0)), ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)   # limite superior = 0: não é < 0
        self.assertFalse(d2["ok_b"])

    def test_b_falha_se_piora_com_evidencia_ou_ponto_positivo(self):
        for piora in (dict(MELHOR, b_over=r(0.003, 0.001, 0.005)), dict(MELHOR, b_placar=r(0.01, -0.02, 0.03))):
            d = af.decisao_R1(**piora, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)
            self.assertFalse(d["ok_b"])
            self.assertEqual(d["veredito"], "híbrido (C4)")

    def test_c_aceita_ece_pior_se_ic_contem_zero_e_recusa_se_pior_com_evidencia(self):
        ok = dict(MELHOR, c_over=r(0.02, -0.01, 0.05))            # pior no ponto, mas o IC contém 0 -> ok
        self.assertTrue(af.decisao_R1(**ok, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)["ok_c"])
        ruim = dict(MELHOR, c_btts=r(0.03, 0.01, 0.05))           # pior com evidência -> falha
        self.assertFalse(af.decisao_R1(**ruim, ep_brier=0.004, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)["ok_c"])

    def test_ligas_nunca_sao_inconclusivas_mesmo_com_ep_enorme(self):
        d = af.decisao_R1(**MELHOR, ep_brier=0.05, delta_dev_brier=-0.0064, tipo="liga", regras=REGRAS)
        self.assertFalse(d["inconclusivo"])
        self.assertEqual(d["veredito"], "C1 adotado")

    def test_misto_e_copa_inconclusivos_quando_o_ganho_dev_nao_e_detectavel(self):
        for tipo, delta in (("misto", -0.0080), ("copa", -0.0127)):
            d = af.decisao_R1(**MELHOR, ep_brier=0.0134, delta_dev_brier=delta, tipo=tipo, regras=REGRAS)   # 1,96·EP = 0,026 > |Δ|
            self.assertTrue(d["inconclusivo"])
            self.assertEqual(d["veredito"], "INCONCLUSIVO -> híbrido (C4)")        # padrão: híbrido, mesmo passando a/b/c
            self.assertTrue(d["passa_R1"])

    def test_misto_com_ep_pequeno_decide_pelas_condicoes(self):
        d = af.decisao_R1(**MELHOR, ep_brier=0.002, delta_dev_brier=-0.0080, tipo="misto", regras=REGRAS)   # 1,96·EP = 0,0039 < 0,008
        self.assertFalse(d["inconclusivo"])
        self.assertEqual(d["veredito"], "C1 adotado")


class TestTravaERecusas(unittest.TestCase):
    def test_trava_so_pode_ser_criada_uma_vez(self):
        with tempfile.TemporaryDirectory() as t:
            caminho = Path(t) / "lac" / "ABERTURA_TRAVA.json"
            af.criar_trava(caminho, {"x": 1})
            self.assertTrue(caminho.exists())
            with self.assertRaises(FileExistsError):
                af.criar_trava(caminho, {"x": 2})
            self.assertIn('"x": 1', caminho.read_text(encoding="utf-8"))     # a 1ª abertura não foi sobrescrita

    def test_sem_flag_ou_com_as_duas_nao_executa_nada(self):
        with mock.patch.object(ab, "carregar_regras", side_effect=AssertionError("não devia ler nada")), \
             mock.patch.object(ab.lacrado, "verificar_integridade", side_effect=AssertionError("não devia abrir")):
            self.assertEqual(ab.main([]), 2)
            self.assertEqual(ab.main(["--simular", "--confirmar-abertura"]), 2)

    def test_abertura_recusada_se_a_trava_existe_antes_de_ler_qualquer_dado(self):
        with tempfile.TemporaryDirectory() as t:
            trava = Path(t) / "ABERTURA_TRAVA.json"
            trava.write_text("{}", encoding="utf-8")
            with mock.patch.object(ab, "TRAVA", trava), mock.patch.object(ab.lacrado, "verificar_integridade", side_effect=AssertionError("não devia ler")), \
                 mock.patch.object(ab.v0, "carregar_partidas", side_effect=AssertionError("não devia ler")):
                self.assertEqual(ab.abrir({}), 3)

    def test_abertura_recusada_se_o_git_tem_alteracoes_ou_falta_a_marca(self):
        sujo = " M docs/DECISOES.md"
        with mock.patch.object(af, "git", side_effect=lambda *a, cwd=None: {"rev-parse": "abc", "status": sujo, "show": ab.MARCA_DECISOES, "log": "def"}[a[0]]):
            with self.assertRaises(RuntimeError):
                ab.verificar_git(estrito=True)
        with mock.patch.object(af, "git", side_effect=lambda *a, cwd=None: {"rev-parse": "abc", "status": "", "show": "sem marca", "log": "def"}[a[0]]):
            with self.assertRaises(RuntimeError):
                ab.verificar_git(estrito=True)
        with mock.patch.object(af, "git", side_effect=lambda *a, cwd=None: {"rev-parse": "abc", "status": "", "show": ab.MARCA_DECISOES, "log": "def"}[a[0]]):
            self.assertTrue(ab.verificar_git(estrito=True)["ok"])

    def test_hash_de_arquivos_e_determinístico(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "a.txt"
            f.write_text("x", encoding="utf-8")
            self.assertEqual(af.hash_arquivos([f]), af.hash_arquivos([f]))
            self.assertEqual(len(af.hash_arquivos([f])["a.txt"]), 64)

    def test_simulacao_nao_usa_o_corte_real(self):
        self.assertLess(ab.CORTE_SIMULACAO, ab.lacrado.CORTE)


class TestEnsaio(unittest.TestCase):
    def test_simulacao_roda_ponta_a_ponta_sem_criar_trava_nem_ler_o_lacrado(self):
        if not (ab.v0.PASTA_DADOS / "partidas.csv").exists():
            self.skipTest("dados extraídos ausentes")
        existia = ab.TRAVA.exists()
        recebidas = {}
        original = af.calcular_candidatos

        def espiao(partidas, *a, **k):
            recebidas["max_data"] = max(p.date for p in partidas)       # o que o ensaio entrega ao cálculo
            return original(partidas, *a, **k)

        with mock.patch.object(ab.af, "calcular_candidatos", side_effect=espiao),              mock.patch.object(ab.lacrado, "verificar_integridade", side_effect=AssertionError("a simulação não deve verificar/abrir o lacrado")),              mock.patch.object(ab.lacrado, "hash_dos_lacrados", side_effect=AssertionError("a simulação não deve tocar o lacrado")):
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                codigo = ab.simular(ab.carregar_regras())
        self.assertLess(recebidas["max_data"], ab.lacrado.CORTE)        # só partidas de desenvolvimento chegaram ao cálculo
        self.assertEqual(codigo, 0)
        self.assertEqual(ab.TRAVA.exists(), existia)                  # nenhuma trava criada
        self.assertIn("SIMULAÇÃO", buf.getvalue())
        self.assertTrue((ab.SAIDA_SIM / "relatorio.md").exists())


if __name__ == "__main__":
    unittest.main(verbosity=1)
