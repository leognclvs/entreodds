"""
EXECUTOR FINITO do lote de coleta (autorizado pelo usuário em 25/11/2026: "continue rápido, só pare se tiver 403; colete tudo o que tiver na frente").

Percorre UMA VEZ a lista de ligas, UMA POR VEZ, chamando `coletar_lacuna.py` (mesmo script, mesmo diário write-ahead, mesma guarda de DDL, mesma regra de
proteção). Não é worker nem agendamento: termina sozinho. Para IMEDIATAMENTE (e não tenta de novo) se uma liga devolver bloqueio (403/429, código 3).
Todas as outras condições (lentidão, teto de pedidos, categoria (c), etc.) NÃO param o lote; ficam registradas no relatório (`fechar`).
Ligas que pararam no teto de pedidos (parcial) são repetidas UMA vez no fim (o script é incremental).

Uso: python coleta\\rodar_grupos.py [--simular]    (--simular: só imprime o plano e os tetos; nenhum pedido, nenhuma escrita)
"""
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parent
PY = sys.executable
ORDEM = [
    # Europa principais
    "premier-league-2627", "bundesliga-2627", "laliga-2627", "serie-a-italia-2627", "ligue-1-2627", "primeira-liga-2627",
    # continentais
    "champions-league-2627", "europa-league-2627", "conference-league-2627", "libertadores-2026", "sudamericana-2026", "recopa-sul-americana-2026",
    # Europa 2ªs/3ªs
    "efl-championship-2627", "efl-league-one-2627", "efl-league-two-2627", "bundesliga-2-2627", "3-liga-2627", "laliga-2-2627",
    "serie-b-italia-2627", "ligue-2-2627", "segunda-liga-2627",
    # copas
    "fa-cup-2627", "efl-cup-2627", "dfb-pokal-2627", "copa-del-rey-2627", "coppa-italia-2627", "taca-de-portugal-2627",
    "copa-do-brasil-2026", "supercopa-do-brasil-2026", "dfl-supercup-2627", "coupe-de-france-2627",
]
ENV = {"PYTHONIOENCODING": "utf-8"}


def sh(*args, **kw):
    import os
    return subprocess.run([PY, *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", env={**os.environ, **ENV}, **kw)


def log(arq, texto):
    with arq.open("a", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(texto, flush=True)


def preparar(slug):
    p = sh("coleta/ciclo.py", "preparar", slug).stdout
    return json.loads(p.splitlines()[0])


def uma_liga(slug, progresso, lote, rodada):
    # `preparar` roda o dry-run (cuja checagem exige 1 min sem escrita em ApiCache) e tira o retrato "antes"
    for tentativa in range(3):
        prep = preparar(slug)
        if prep.get("checagens_ok"):
            break
        log(progresso, f"  {slug}: checagens do dry-run não passaram ({tentativa + 1}/3); aguardo 70 s")
        time.sleep(70)
    else:
        log(progresso, f"  {slug}: PULADA (checagens não passaram): {prep}")
        return {"liga": slug, "pulada": True, "prep": prep}
    teto = math.ceil((prep["pedidos_max"] or 0) * 1.25 + 10)
    cmd = [PY, "coleta/coletar_lacuna.py", "--liga", slug, "--max-requests", str(teto), "--max-minutes", "240", "--banco-esperado", "entreodds"]
    log(progresso, f"[{datetime.now(timezone.utc):%H:%M:%S}Z] {slug}: pedidos {prep['pedidos_min']}–{prep['pedidos_max']}, teto {teto}")
    saida = PASTA / "logs" / f"_saida_{slug}.txt"
    import os
    with saida.open("w", encoding="utf-8") as f:
        rc = subprocess.run(cmd, cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **ENV}).returncode
    try:
        fechar = json.loads(sh("coleta/ciclo.py", "fechar", slug).stdout.strip().splitlines()[-1])
    except Exception as exc:
        fechar = {"erro_fechar": f"{type(exc).__name__}: {exc}"}
    reg = {"rodada": rodada, "liga": slug, "returncode": rc, "teto": teto, **fechar}
    with lote.open("a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False, default=str) + "\n")
    log(progresso, f"[{datetime.now(timezone.utc):%H:%M:%S}Z] {slug}: rc={rc} status={fechar.get('status')} pedidos={fechar.get('pedidos')} "
                   f"{fechar.get('seg')}s ({fechar.get('s_por_pedido')} s/ped) lidas={fechar.get('resumo')} classif={fechar.get('classificacao_a_a2_b_c')} "
                   f"avisos={fechar.get('PARAR')}")
    return reg


def main():
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%MZ")
    (PASTA / "lotes").mkdir(exist_ok=True)
    lote, progresso = PASTA / "lotes" / f"lote_{ts}.jsonl", PASTA / "lotes" / f"lote_{ts}.progresso.txt"
    if "--simular" in sys.argv:
        for slug in ORDEM:
            p = preparar(slug)
            print(slug, {k: p[k] for k in ("checagens_ok", "pedidos_min", "pedidos_max", "teto_regra")}, flush=True)
        return
    log(progresso, f"LOTE {ts}: {len(ORDEM)} ligas, uma por vez; para só em 403/429")
    parciais, bloqueio = [], None
    for slug in ORDEM:
        reg = uma_liga(slug, progresso, lote, 1)
        if reg.get("returncode") == 3:
            bloqueio = slug
            log(progresso, f"BLOQUEIO (403/429) em {slug}: lote INTERROMPIDO, sem nova tentativa.")
            break
        if reg.get("status") == "partial" and re.search(r"teto de \d+ pedidos", str(reg.get("PARAR", "")).lower()):
            parciais.append(slug)
        time.sleep(65)                               # a trava "escrita recente em ApiCache" do script exige 1 min entre execuções
    if not bloqueio:
        for slug in parciais:                        # 2ª passada, uma vez, nas que pararam no teto de pedidos
            reg = uma_liga(slug, progresso, lote, 2)
            if reg.get("returncode") == 3:
                log(progresso, f"BLOQUEIO (403/429) em {slug}: lote INTERROMPIDO.")
                bloqueio = slug
                break
            time.sleep(65)
    log(progresso, f"LOTE {'INTERROMPIDO POR BLOQUEIO em ' + bloqueio if bloqueio else 'CONCLUÍDO'} ({datetime.now(timezone.utc):%H:%M:%S}Z)")


if __name__ == "__main__":
    main()
