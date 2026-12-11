"""
Proteção do CONJUNTO LACRADO da v1 (ver docs/DECISOES.md, seção "CONJUNTO LACRADO").

Regra: jogos com data de início >= CORTE ficam fora de TODO desenvolvimento (treino, validação, escolha de
hiperparâmetros e de modelo). Só serão abertos UMA vez, no final da v1, com autorização do usuário.

Todo código de desenvolvimento da v1 carrega dados SOMENTE por `carregar_dev()`, que descarta os jogos lacrados
logo na leitura do arquivo. Os resultados das etapas anteriores (parquets de previsões que cobrem todo o período)
NÃO devem ser usados no desenvolvimento da v1.
"""
from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v0_offline as v0  # noqa: E402

#: Corte por data (UTC). Escolhido olhando só contagens de jogos por semana (ver DECISOES.md).
CORTE = datetime(2026, 10, 5, tzinfo=timezone.utc)
#: Impressão digital da lista ordenada de ids dos jogos lacrados (com nomes de time válidos), registrada ANTES da v1.
HASH_LACRADO = "5d0dd6dd9776944d127db6bf4f1f0d3578aed24085b49c79795d92b738ee63d4"
N_LACRADO = 1073


def eh_lacrado(data: datetime) -> bool:
    return data >= CORTE


def carregar_dev(pasta: Path = v0.PASTA_DADOS) -> tuple[list, dict, dict]:
    """Partidas (sem os jogos lacrados), lados de jogadores e gols por tempo. Os lacrados são descartados na leitura."""
    todas = v0.carregar_partidas(pasta)
    dev = [p for p in todas if not eh_lacrado(p.date)]
    ids_dev = {p.id for p in dev}
    lados = {k: v for k, v in v0.carregar_lados(pasta).items() if k[0] in ids_dev}
    gt = {k: v for k, v in v0.carregar_gols_por_tempo(pasta).items() if k[0] in ids_dev}
    return dev, lados, gt


def hash_dos_lacrados(partidas_todas: list) -> tuple[str, int]:
    """Recalcula o hash a partir de TODAS as partidas (só ids/nomes/datas), para provar que o conjunto não mudou. Não lê desfechos."""
    ids = sorted(p.id for p in partidas_todas if p.home_name and p.away_name and eh_lacrado(p.date))
    return hashlib.sha256("\n".join(ids).encode()).hexdigest(), len(ids)


def verificar_integridade() -> None:
    """Falha se o conjunto lacrado de hoje for diferente do registrado (ex.: nova extração mudou os jogos)."""
    h, n = hash_dos_lacrados(v0.carregar_partidas())
    if (h, n) != (HASH_LACRADO, N_LACRADO):
        raise RuntimeError(f"Conjunto lacrado mudou: {n} jogos, hash {h}")
