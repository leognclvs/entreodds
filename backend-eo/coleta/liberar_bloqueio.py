"""
Encerra ANTES DO PRAZO a suspensão local registrada após um 403 (`ApiCache sofascore:block:*`, campo `until`), SOMENTE por ordem explícita do usuário
(25/11/2026: "Pode continuar já"). Escrita diarizada (reversível: `coleta/reverter.py <diario> --aplicar`). Não faz nenhum pedido.
Uso: python coleta\liberar_bloqueio.py --aplicar --banco-esperado entreodds   (sem --aplicar: só mostra)
"""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402
django.setup()
from django.db import connection  # noqa: E402
from coleta import diario as diario_mod, guarda_ddl  # noqa: E402
from apps.sofascore.models import ApiCache  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--aplicar", action="store_true")
ap.add_argument("--banco-esperado", default=None)
a = ap.parse_args()
guarda_ddl.instalar()
banco = connection.settings_dict["NAME"]
linhas = list(ApiCache.objects.filter(cache_key__startswith="sofascore:block"))
for r in linhas:
    print(banco, r.cache_key, r.payload)
if not a.aplicar:
    raise SystemExit("Nada alterado (sem --aplicar).")
if a.banco_esperado != banco:
    raise SystemExit("Banco diferente do esperado: nada feito.")
dia = diario_mod.Diario(PASTA / "diarios" / f"liberar_bloqueio_{datetime.now(timezone.utc):%Y-%m-%d_%H%M%SZ}.jsonl", {"acao": "liberar_bloqueio"})
diario_mod.instalar(dia)
try:
    agora = datetime.now(timezone.utc).isoformat()
    for r in linhas:
        ApiCache.objects.filter(pk=r.pk).update(payload={**(r.payload or {}), "until": agora})
finally:
    diario_mod.desinstalar()
    dia.fechar()
print("Suspensão encerrada. Diário:", dia.caminho)
