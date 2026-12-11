"""
Coleta das temporadas históricas 2022–2025 das Séries A–D do Brasil (autorizado pelo usuário em 25/11/2026: "pode criar as 16 ligas e rodar a coleta").
Uma liga por vez, mesmo `coletar_lacuna.py` (diário write-ahead, guarda de DDL, regra de proteção). Termina sozinho; para IMEDIATAMENTE em 403/429.
Como a temporada ainda não tem rodadas no banco, não há estimativa prévia: tetos fixos generosos por série (A/B 3200, C 2000, D 6000 pedidos; 900 min).
Ligas que pararem no teto (parcial) são repetidas UMA vez no fim. Ordem: da temporada mais recente para a mais antiga, série A → D.
"""
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rodar_grupos as rg  # noqa: E402

PAUSA = 0.0          # ritmo anterior restaurado por ordem do usuário; transporte mantém 1 pedido/s
TETO = {"a": 3200, "b": 3200, "c": 2000, "d": 6000}
ORDEM = [f"brasileirao-serie-{l}-{y}" for y in (2025, 2024, 2023, 2022) for l in "abcd"]


def uma(slug, progresso, lote, rodada):
    p = rg.sh("coleta/ciclo.py", "preparar", slug).stdout.splitlines()[0]        # retrato "antes" (e dry-run)
    antes = json.loads(p)
    if not antes.get("checagens_ok"):
        rg.log(progresso, f"  {slug}: checagens do dry-run não passaram; aguardo 70 s e tento de novo")
        time.sleep(70)
        antes = json.loads(rg.sh("coleta/ciclo.py", "preparar", slug).stdout.splitlines()[0])
        if not antes.get("checagens_ok"):
            rg.log(progresso, f"  {slug}: PULADA (checagens não passaram)")
            return {"liga": slug, "pulada": True}
    teto = TETO[slug.split("-")[2]]
    cmd = [rg.PY, "coleta/coletar_lacuna.py", "--liga", slug, "--max-requests", str(teto), "--max-minutes", "1200" if slug.split("-")[2] == "d" else "900", "--pausa", str(PAUSA), "--pausa-lote", "0", "--pedidos-por-lote", "50", "--banco-esperado", "entreodds"]
    if "--usar-calendario-salvo" in sys.argv and slug == ORDEM[0]:
        cmd.append("--usar-calendario-salvo")
    rg.log(progresso, f"[{datetime.now(timezone.utc):%H:%M:%S}Z] {slug}: teto {teto} pedidos / 900 min (rodada {rodada})")
    import os
    saida = rg.PASTA / "logs" / f"_saida_{slug}.txt"
    with saida.open("w", encoding="utf-8") as f:
        rc = subprocess.run(cmd, cwd=rg.RAIZ, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **rg.ENV}).returncode
    try:
        fechar = json.loads(rg.sh("coleta/ciclo.py", "fechar", slug).stdout.strip().splitlines()[-1])
    except Exception as exc:
        fechar = {"erro_fechar": f"{type(exc).__name__}: {exc}"}
    reg = {"rodada": rodada, "liga": slug, "returncode": rc, "teto": teto, **fechar}
    with lote.open("a", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False, default=str) + "\n")
    rg.log(progresso, f"[{datetime.now(timezone.utc):%H:%M:%S}Z] {slug}: rc={rc} status={fechar.get('status')} pedidos={fechar.get('pedidos')} {fechar.get('seg')}s "
                      f"partidas={fechar.get('partidas')} enc={fechar.get('encerradas')} eventos={fechar.get('eventos')} stats={fechar.get('estat_jogador')} "
                      f"classif={fechar.get('classificacao_a_a2_b_c')} avisos={fechar.get('PARAR')}")
    return reg


def esperar_fim_do_bloqueio(progresso):
    """O projeto registra o bloqueio (`sofascore:block:*`, `until`); respeitamos a suspensão e não tentamos antes dela terminar (+5 min)."""
    import os
    sys.path.insert(0, str(rg.RAIZ))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from apps.sofascore.models import ApiCache
    while True:
        ate = None
        for r in ApiCache.objects.filter(cache_key__startswith="sofascore:block"):
            u = (r.payload or {}).get("until")
            if u:
                u = datetime.fromisoformat(u)
                ate = max(ate, u) if ate else u
        falta = (ate - datetime.now(timezone.utc)).total_seconds() + 300 if ate else 0
        if falta <= 0:
            return
        rg.log(progresso, f"  bloqueio registrado até {ate:%H:%M:%S}Z: aguardo {int(falta // 60)} min (sem nenhum pedido)")
        time.sleep(min(falta, 30))


def testar_acesso(progresso):
    teste = rg.sh("coleta/teste_um_pedido.py")
    linhas = teste.stdout.strip().splitlines()
    rg.log(progresso, "teste de 1 pedido: " + (" | ".join(linhas)[:1600] if linhas else "sem saída"))
    if teste.returncode != 0 or "OK: pedido atendido" not in teste.stdout:
        rg.log(progresso, f"Teste sem sucesso (rc={teste.returncode}): NADA iniciado.")
        return False
    return True


def main():
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%MZ")
    lote, prog = rg.PASTA / "lotes" / f"historico_{ts}.jsonl", rg.PASTA / "lotes" / f"historico_{ts}.progresso.txt"
    rg.log(prog, f"HISTÓRICO {ts}: {len(ORDEM)} ligas, uma por vez; para só em 403/429")
    if "--sem-espera" not in sys.argv:
        esperar_fim_do_bloqueio(prog)
    if not testar_acesso(prog):
        return
    parciais = []
    for slug in ORDEM:
        reg = uma(slug, prog, lote, 1)
        if reg.get("returncode") == 3:
            rg.log(prog, f"BLOQUEIO (403/429) em {slug}: INTERROMPIDO, sem nova tentativa.")
            return
        if reg.get("status") == "partial" and re.search(r"teto de \d+ pedidos", str(reg.get("PARAR", "")).lower()):
            parciais.append(slug)
        time.sleep(65)
    for slug in parciais:
        reg = uma(slug, prog, lote, 2)
        if reg.get("returncode") == 3:
            rg.log(prog, f"BLOQUEIO (403/429) em {slug}: INTERROMPIDO.")
            return
        time.sleep(65)
    rg.log(prog, f"HISTÓRICO CONCLUÍDO ({datetime.now(timezone.utc):%H:%M:%S}Z)")


if __name__ == "__main__":
    main()
