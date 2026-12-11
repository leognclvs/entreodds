"""Marca como FALHA (abortada) execuções `running` órfãs de SyncRun, com nota, diário write-ahead e estado anterior salvo (H55).

Só altera `status` e `error` das linhas informadas, e só se ainda estiverem `running` e sem batimento há mais de 24 h. Nunca toca na execução
em andamento. O modelo não tem o status "aborted" (sem migração), então usa "failed" com a nota "ABORTADA ...", como na execução 267.
Uso:  python scripts/marcar_execucoes_orfas.py 189 204            (simula)   |   ... --aplicar   |   ... --reverter <arquivo_antes.json> --aplicar
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from apps.sofascore.models import SyncRun  # noqa: E402

PASTA = RAIZ / "coleta" / "diarios"
NOTA = "ABORTADA (órfã): execução anterior que ficou como 'running' sem batimento desde {hb}; o processo não existe mais. Marcada em {agora} por revisão manual (H55); nenhum dado foi alterado."


def main(argv):
    aplicar = "--aplicar" in argv
    if "--reverter" in argv:
        arq = Path(argv[argv.index("--reverter") + 1])
        antes = json.loads(arq.read_text(encoding="utf-8"))
        print("Reverter:", antes["id"], "->", antes["status"], "| erro:", repr(antes["error"]))
        if aplicar:
            SyncRun.objects.filter(pk=int(antes["id"])).update(status=antes["status"], error=antes["error"])
            print("revertido.")
        return
    ids = [int(a) for a in argv if a.isdigit()]
    agora = datetime.now(timezone.utc)
    ts = agora.strftime("%Y-%m-%d_%H%M%SZ")
    diario = PASTA / f"orfas_syncrun_{ts}.jsonl"
    for pk in ids:
        r = SyncRun.objects.filter(pk=pk).select_related("league").first()
        if not r:
            print(f"{pk}: NÃO EXISTE; nada a fazer.")
            continue
        hb = r.heartbeat_at or r.created_at
        if r.status != "running" or agora - hb < timedelta(hours=24):
            print(f"{pk}: RECUSADA (status={r.status}, último batimento há {(agora - hb).total_seconds() / 3600:.1f} h): só marco 'running' sem batimento há mais de 24 h.")
            continue
        antes = {"id": str(r.pk), "league": r.league.slug, "status": r.status, "created_at": str(r.created_at), "started_at": str(r.started_at), "heartbeat_at": str(r.heartbeat_at),
                 "progress": r.progress, "total": r.total, "current": r.current, "error": r.error}
        nota = NOTA.format(hb=hb.strftime("%d/%m/%Y %H:%M"), agora=agora.strftime("%d/%m/%Y %H:%M"))
        print(f"{pk} ({r.league.slug}): running -> failed | nota: {nota}")
        if not aplicar:
            continue
        arq = PASTA / f"syncrun_{pk}_antes_de_marcar_orfa_{ts}.json"
        arq.write_text(json.dumps(antes, indent=1, ensure_ascii=False), encoding="utf-8")
        with open(diario, "a", encoding="utf-8") as f:                                   # write-ahead: o diário recebe a linha ANTES da escrita
            f.write(json.dumps({"op": "queryset_update", "tabela": "sofascore_syncrun", "pk": pk, "antigo": {"status": r.status, "error": r.error}, "novo": {"status": "failed", "error": nota},
                                "estado_anterior": arq.name, "t": agora.isoformat()}, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        SyncRun.objects.filter(pk=pk, status="running").update(status="failed", error=nota)
        print(f"   gravado; estado anterior em {arq.name}; diário {diario.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
