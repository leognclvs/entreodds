"""
SELO DE CONTEÚDO do conjunto lacrado (reforço do hash de ids; H21).

O hash de ids (`lacrado.HASH_LACRADO`) só prova QUE jogos são lacrados. Este selo prova também O QUE está nos arquivos do snapshot
(`experimentos/dados`): placar e todas as estatísticas dos jogos lacrados, mais o hash de cada arquivo inteiro.
  * Avaliações do lacrado leem SEMPRE do snapshot (arquivos CSV), NUNCA do banco vivo: `verificar_selo()` deve ser chamado antes
    de qualquer avaliação do lacrado; levanta erro se o conteúdo diferir do selo registrado.
  * O selo fica em `resultados/lacrado/SELO_CONTEUDO_20261124.json` (arquivo novo; `ABERTURA_TRAVA.json` e o hash de ids NÃO são alterados).
Uso:  python experimentos\\selo_lacrado.py --gravar     (cria o selo; recusa sobrescrever)
      python experimentos\\selo_lacrado.py             (verifica)
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lacrado  # noqa: E402
import v0_offline as v0  # noqa: E402

ARQUIVO_SELO = Path(__file__).resolve().parent / "resultados" / "lacrado" / "SELO_CONTEUDO_20261124.json"
ARQUIVOS = ("partidas.csv", "lados_jogadores.csv", "gols_por_tempo.csv", "xg_status.csv")


def _sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _linhas(pasta: Path, nome: str):
    with (pasta / nome).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def calcular(pasta: Path = v0.PASTA_DADOS) -> dict:
    """Hash dos arquivos inteiros e hash de CONTEÚDO das linhas dos jogos lacrados (todas as colunas)."""
    ids = {p.id for p in v0.carregar_partidas(pasta) if p.home_name and p.away_name and lacrado.eh_lacrado(p.date)}
    chave = {"partidas.csv": "id", "lados_jogadores.csv": "match_id", "gols_por_tempo.csv": "match_id", "xg_status.csv": "match_id"}
    por_arquivo, h_total = {}, hashlib.sha256()
    for nome in ARQUIVOS:
        sel = sorted((r for r in _linhas(pasta, nome) if r[chave[nome]] in ids), key=lambda r: json.dumps(r, sort_keys=True))
        dados = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in sel).encode()
        por_arquivo[nome] = {"linhas_lacradas": len(sel), "sha256_conteudo": _sha(dados)}
        h_total.update(dados)
    return {"n_lacrados": len(ids), "hash_ids": lacrado.hash_dos_lacrados(v0.carregar_partidas(pasta))[0],
            "hash_conteudo_lacrados": h_total.hexdigest(), "por_arquivo": por_arquivo,
            "hash_arquivos_inteiros": {n: _sha((pasta / n).read_bytes()) for n in ARQUIVOS}}


def verificar_selo(pasta: Path = v0.PASTA_DADOS, arquivo: Path = ARQUIVO_SELO) -> None:
    """Falha se o snapshot (ids OU conteúdo) diferir do selo. Chamar antes de QUALQUER avaliação do lacrado."""
    esperado = json.loads(arquivo.read_text(encoding="utf-8"))
    atual = calcular(pasta)
    for campo in ("n_lacrados", "hash_ids", "hash_conteudo_lacrados", "por_arquivo", "hash_arquivos_inteiros"):
        if atual[campo] != esperado[campo]:
            raise RuntimeError(f"Selo do lacrado violado em '{campo}': o snapshot mudou. Avaliação do lacrado proibida.")
    if esperado["hash_ids"] != lacrado.HASH_LACRADO:
        raise RuntimeError("Hash de ids do selo difere do registrado em lacrado.py.")


def main():
    if "--gravar" in sys.argv:
        if ARQUIVO_SELO.exists():
            raise SystemExit(f"{ARQUIVO_SELO} já existe: nunca sobrescrevo o selo.")
        selo = calcular()
        selo["observacao"] = ("Selo de conteúdo do snapshot do lacrado (H21). O hash de ids registrado em ABERTURA_TRAVA.json não foi alterado. "
                              "Avaliações do lacrado leem só dos arquivos de experimentos/dados e verificam este selo.")
        ARQUIVO_SELO.write_text(json.dumps(selo, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Selo gravado:", ARQUIVO_SELO, "\n", json.dumps(selo, ensure_ascii=False, indent=1))
    else:
        verificar_selo()
        print("Selo íntegro: ids e conteúdo do snapshot conferem.")


if __name__ == "__main__":
    main()
