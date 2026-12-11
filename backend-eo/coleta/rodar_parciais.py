"""Retoma UMA vez as ligas que ficaram parciais no lote de 25/11/2026 (autorizado pelo usuário). Reusa rodar_grupos.uma_liga. Para só em 403/429 (rc 3)."""
import sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import rodar_grupos as rg
LIGAS = ["ligue-1-2627", "efl-championship-2627", "fa-cup-2627", "efl-cup-2627", "dfb-pokal-2627", "copa-del-rey-2627", "coppa-italia-2627", "coupe-de-france-2627"]
ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%MZ")
lote, prog = rg.PASTA / "lotes" / f"parciais_{ts}.jsonl", rg.PASTA / "lotes" / f"parciais_{ts}.progresso.txt"
rg.log(prog, f"PARCIAIS {ts}: {len(LIGAS)} ligas; para só em 403/429")
for slug in LIGAS:
    reg = rg.uma_liga(slug, prog, lote, 3)
    if reg.get("returncode") == 3:
        rg.log(prog, f"BLOQUEIO (403/429) em {slug}: INTERROMPIDO"); break
    time.sleep(65)
rg.log(prog, f"PARCIAIS FIM ({datetime.now(timezone.utc):%H:%M:%S}Z)")
