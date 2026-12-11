"""
TESTE MÍNIMO da fonte: UM ÚNICO pedido de leitura (lista de rodadas da Premier League 26/27), sem gravar nada.

- Sessão do banco em modo READ ONLY: mesmo que o código tentasse gravar (por exemplo, o registro de bloqueio num 403),
  o banco recusa; o resultado do pedido NÃO é salvo em lugar nenhum.
- Usa o mesmo transporte da coleta (`apps.sofascore.json_client.read`), com a mesma verificação de escopo e de bloqueio.
- Faz exatamente 1 pedido HTTP e termina. Ao primeiro 403/429, para e relata; não tenta de novo.
Uso: python coleta\\teste_um_pedido.py
"""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402

with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

from apps.sofascore import json_client  # noqa: E402
from apps.sofascore.public_pages import NotProvided, PageBlocked, Unavailable  # noqa: E402

CAMINHO = "/unique-tournament/17/season/96668/rounds"
inicio = time.monotonic()
codigo = 0
try:
    dados = json_client.read(CAMINHO)
    rodadas = dados.get("rounds", [])
    print(f"OK: pedido atendido em {time.monotonic() - inicio:.1f}s; {len(rodadas)} rodadas; chaves: {sorted(dados)}")
except PageBlocked as exc:
    codigo = 3
    print(f"BLOQUEIO (403/429 ou bloqueio recente registrado): {exc}")
    print("Parei. Nenhuma nova tentativa.")
except (Unavailable, NotProvided) as exc:
    codigo = 2
    print(f"INDISPONÍVEL (não é bloqueio): {exc}")
print("Pedidos HTTP feitos: no máximo 1. Nada foi gravado.")
sys.exit(codigo)
