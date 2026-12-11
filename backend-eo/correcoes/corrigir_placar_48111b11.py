"""Correção de UMA linha do banco (H112): Blumenau EC x São Luiz (Série D, 27/06/2026), gravado 0 x -1; o certo é 1 x 1, pênaltis 1 x 3.

  python correcoes/corrigir_placar_48111b11.py                          -> SIMULAÇÃO (padrão): só lê, mostra antes e depois
  python correcoes/corrigir_placar_48111b11.py --aplicar                -> aplica (só com autorização do usuário)
  python correcoes/corrigir_placar_48111b11.py --reverter <diario>      -> simula a volta ao valor anterior
  python correcoes/corrigir_placar_48111b11.py --reverter <diario> --aplicar

Proteções: só o id abaixo; o UPDATE filtra também pelos valores esperados e tem de atingir exatamente 1 linha; o placar novo é recalculado do
payload da fonte em cache (`transform.resolve_score`) e tem de bater; guarda contra DDL; diário write-ahead (`coleta/diario.py`) gravado ANTES
do UPDATE; os demais jogos são conferidos por impressão digital dentro da mesma transação. Nenhuma outra tabela é escrita."""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import transaction  # noqa: E402

from apps.catalog.models import Match  # noqa: E402
from apps.sofascore.models import ApiCache  # noqa: E402
from apps.sofascore.transform import resolve_score  # noqa: E402
from coleta import diario, guarda_ddl  # noqa: E402

ID = "48111b11-6cad-4a7a-b8a6-474896030668"
SOFASCORE_ID = 16340351
ESPERADO = dict(sofascore_id=SOFASCORE_ID, status="finished", home_score=0, away_score=-1, home_penalties=1, away_penalties=3)
NOVO = dict(home_score=1, away_score=1)
CAMPOS = ("sofascore_id", "status", "home_team_name", "away_team_name", "date", "home_score", "away_score", "home_penalties", "away_penalties", "source_coverage")


def linha():
    return Match.objects.filter(pk=ID).values(*CAMPOS).get()


def digital_dos_demais() -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    for row in Match.objects.exclude(pk=ID).order_by("pk").values_list("pk", "status", "home_score", "away_score", "home_penalties", "away_penalties", "source_coverage").iterator(chunk_size=2000):
        h.update(json.dumps(row, default=str, sort_keys=True).encode())
        n += 1
    return n, h.hexdigest()


def mostrar(titulo, r):
    print(f"{titulo}: {r['home_team_name']} {r['home_score']} x {r['away_score']} {r['away_team_name']} | pên. {r['home_penalties']} x {r['away_penalties']} | "
          f"status {r['status']} | origem do placar: {r['source_coverage'].get('score_origin', '(não registrada)')}")


def conferir_fonte():
    evento = ApiCache.objects.get(cache_key=f"event:{SOFASCORE_ID}").payload
    evento = evento.get("event", evento)
    incidentes = ApiCache.objects.get(cache_key=f"event-incidents:{SOFASCORE_ID}").payload
    incidentes = incidentes.get("incidents", incidentes) if isinstance(incidentes, dict) else incidentes
    casa, fora, origem = resolve_score(evento.get("homeScore"), evento.get("awayScore"), incidentes)
    pen = (evento["homeScore"].get("penalties"), evento["awayScore"].get("penalties"))
    print(f"fonte em cache -> {casa} x {fora} ({origem}), pênaltis {pen[0]} x {pen[1]}")
    if (casa, fora, origem) != (NOVO["home_score"], NOVO["away_score"], "incidentes_da_fonte") or pen != (ESPERADO["home_penalties"], ESPERADO["away_penalties"]):
        sys.exit("RECUSADO: a fonte em cache não confirma o placar novo.")


def escrever(filtro: dict, valores: dict, rotulo: str):
    destino = PASTA / "diarios" / f"{rotulo}_48111b11_{datetime.now(timezone.utc):%Y-%m-%d_%H%M%SZ}.jsonl"
    destino.parent.mkdir(exist_ok=True)
    d = diario.Diario(destino, {"tarefa": rotulo, "id": ID, "filtro": filtro, "valores": valores})
    try:
        with transaction.atomic():
            Match.objects.select_for_update().filter(pk=ID).values("pk").get()
            antes_demais = digital_dos_demais()
            diario.instalar(d)
            try:
                n = Match.objects.filter(pk=ID, **filtro).update(**valores)
            finally:
                diario.desinstalar()
            if n != 1:
                raise RuntimeError(f"o UPDATE atingiu {n} linhas (esperado 1): transação desfeita")
            if digital_dos_demais() != antes_demais:
                raise RuntimeError("outro jogo mudou durante a transação: desfeita")
            d.escrever({"op": "verificado", "linhas": n, "demais_jogos": antes_demais[0], "digital_demais": antes_demais[1]})
        d.escrever({"op": "confirmado", "linha_depois": linha()})
    finally:
        d.fechar()
    print(f"diário: {destino}")
    print(f"demais jogos conferidos sem mudança: {antes_demais[0]} (impressão digital {antes_demais[1][:16]}…)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--reverter", metavar="DIARIO")
    a = ap.parse_args()
    guarda_ddl.instalar()
    atual = linha()
    mostrar("ANTES", atual)

    if a.reverter:
        entradas = [json.loads(x) for x in Path(a.reverter).read_text(encoding="utf-8").splitlines() if x.strip()]
        antigo = next(e["antigo"] for e in entradas if e.get("op") == "queryset_update" and e["tabela"] == "catalog.Match" and e["pk"] == ID)
        mostrar("DEPOIS da volta (previsto)", {**atual, **antigo})
        if not a.aplicar:
            print("simulação: nada foi escrito (use --aplicar).")
            return
        escrever({"sofascore_id": SOFASCORE_ID, **NOVO}, antigo, "reversao_placar")
    else:
        conferir_fonte()
        for campo, valor in ESPERADO.items():
            if atual[campo] != valor:
                sys.exit(f"RECUSADO: {campo} é {atual[campo]!r}, esperado {valor!r} (nada foi escrito).")
        cobertura = {**atual["source_coverage"], "score_origin": "incidentes_da_fonte",
                     "score_correction": {"registro": "H112", "antes": [ESPERADO["home_score"], ESPERADO["away_score"]], "em": datetime.now(timezone.utc).isoformat(timespec="seconds")}}
        mostrar("DEPOIS (previsto)", {**atual, **NOVO, "source_coverage": cobertura})
        if not a.aplicar:
            print("simulação: nada foi escrito (use --aplicar).")
            return
        escrever(ESPERADO, {**NOVO, "source_coverage": cobertura}, "correcao_placar")
    mostrar("DEPOIS (lido do banco)", linha())
    print("placares negativos no banco:", Match.objects.filter(home_score__lt=0).count() + Match.objects.filter(away_score__lt=0).count())


if __name__ == "__main__":
    main()
