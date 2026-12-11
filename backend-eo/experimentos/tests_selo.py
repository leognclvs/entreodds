"""Testes do selo de conteúdo do lacrado e da regra "avaliações leem só do snapshot". Rodar: python -m unittest experimentos.tests_selo (da pasta backend-eo) ou direto."""
import json, re, shutil, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import selo_lacrado as sl
import v0_offline as v0


class TestSelo(unittest.TestCase):
    def test_selo_do_snapshot_real_integro(self):
        sl.verificar_selo()

    def test_alterar_um_valor_lacrado_viola_o_selo(self):
        tmp = Path(tempfile.mkdtemp())
        for n in sl.ARQUIVOS:
            shutil.copy(v0.PASTA_DADOS / n, tmp / n)
        sl.verificar_selo(tmp)                       # cópia idêntica: ok
        texto = (tmp / "partidas.csv").read_text(encoding="utf-8").splitlines()
        cab = texto[0].split(",")
        alvo = next(p for p in v0.carregar_partidas(tmp) if sl.lacrado.eh_lacrado(p.date) and p.home_name and p.away_name)
        i_xg = cab.index("home_xg")
        for k, l in enumerate(texto):
            if l.startswith(alvo.id + ","):
                partes = l.split(","); partes[i_xg] = "9.99"; texto[k] = ",".join(partes)
        (tmp / "partidas.csv").write_text("\n".join(texto) + "\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            sl.verificar_selo(tmp)

    def test_nenhum_script_de_experimento_le_o_banco_exceto_a_extracao(self):
        proib = re.compile(r"^\s*(import django|from django|from apps\.(catalog|sofascore))", re.M)
        for arq in Path(__file__).resolve().parent.glob("*.py"):
            if arq.name in ("extrair_dados.py", "verificar_paridade.py") or arq.name.startswith("tests_"):
                continue
            self.assertIsNone(proib.search(arq.read_text(encoding="utf-8")), f"{arq.name} acessa o banco vivo")


if __name__ == "__main__":
    unittest.main()
