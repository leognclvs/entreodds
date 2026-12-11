"""Grava na temporada da Série A 2026 o resultado das finais continentais (passo 3 de docs/PROCEDIMENTO_PROJECAO_APOS_COPAS.md).

Escreve SÓ em `Season.format_config["qualification"]` de UMA linha. Sem `--aplicar`, apenas mostra o antes e o depois (sessão somente
leitura). Antes de escrever, guarda o valor anterior em `correcoes/diarios/vagas_<hora>.json`; `--reverter <arquivo> --aplicar` desfaz.

Uso (a partir de backend-eo/):
  python scripts/aplicar_vagas_apos_finais.py --libertadores nenhum --sula nenhum [--aplicar]
  python scripts/aplicar_vagas_apos_finais.py --libertadores 1963 --sula nenhum [--aplicar]      (1963 = Palmeiras)
  python scripts/aplicar_vagas_apos_finais.py --reverter correcoes/diarios/vagas_<hora>.json [--aplicar]
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection, transaction  # noqa: E402

from apps.catalog import models as c  # noqa: E402
from apps.sofascore import qualification  # noqa: E402
from apps.sofascore.models import ApiCache  # noqa: E402
from apps.sofascore.season_forecast import PROFILES  # noqa: E402

CHAVE = (325, 87678)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--libertadores", help="id Sofascore do campeão BRASILEIRO, ou 'nenhum'")
    ap.add_argument("--sula", help="id Sofascore do campeão BRASILEIRO, ou 'nenhum'")
    ap.add_argument("--devolve-rebaixado", choices=("sim", "nao"), help="a vaga de um finalista da Copa rebaixado volta à tabela")
    ap.add_argument("--reverter", help="arquivo gravado por uma aplicação anterior")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    if not a.reverter and not (a.libertadores and a.sula):
        ap.error("informe --libertadores e --sula, ou --reverter")
    with transaction.atomic():
        if not a.aplicar:
            with connection.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
        temporada = c.Season.objects.select_for_update().get(sofascore_id=CHAVE[1]) if a.aplicar else c.Season.objects.get(sofascore_id=CHAVE[1])
        competicao = c.Competition.objects.get(sofascore_id=CHAVE[0])
        if (competicao.format_config or {}).get("qualification"):
            sys.exit("A competição já define 'qualification': revise antes de gravar na temporada. Nada feito.")
        antes = temporada.format_config
        if a.reverter:
            registro = json.loads(Path(a.reverter).read_text(encoding="utf-8"))
            if registro["temporada"] != str(temporada.pk) or antes != registro["depois"]:
                sys.exit("A configuração atual não é a que este arquivo gravou. Nada feito.")
            depois = registro["antes"]
        else:
            tabela = ApiCache.objects.get(cache_key=f"standings:{CHAVE[0]}:{CHAVE[1]}").payload[0]["rows"]
            ids = [str(r["team"]["id"]) for r in sorted(tabela, key=lambda r: r["position"])]
            vencedor = {"libertadores_winner": a.libertadores, "sudamericana_winner": a.sula}
            vencedor = {k: None if v.lower() in ("nenhum", "none", "-") else v for k, v in vencedor.items()}
            q = {**PROFILES[CHAVE]["qualification"], **((antes or {}).get("qualification") or {}), **vencedor, "continental_definido": True}
            if a.devolve_rebaixado:
                q["devolve_rebaixado"] = a.devolve_rebaixado == "sim"
            faixas = qualification.area_positions(qualification.from_config(ids, q))     # recusa time fora da tabela
            depois = {**(antes or {}), "qualification": q}
            print("faixas da tabela (grupos, pré, Sul-Americana, rebaixamento):",
                  *[faixas[k] for k in (qualification.GROUPS, qualification.PRE, qualification.SULA, qualification.REB)])
        print("antes: ", json.dumps(antes, ensure_ascii=False))
        print("depois:", json.dumps(depois, ensure_ascii=False))
        if not a.aplicar:
            print("SIMULAÇÃO: nada gravado.")
            return
        pasta = RAIZ / "correcoes" / "diarios"
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / f"vagas_{datetime.now(timezone.utc):%Y-%m-%d_%H%M%SZ}.json"
        with arquivo.open("x", encoding="utf-8") as f:                                  # diário ANTES de escrever
            json.dump({"temporada": str(temporada.pk), "antes": antes, "depois": depois}, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        temporada.format_config = depois
        temporada.save(update_fields=["format_config"])
        print("GRAVADO. Diário:", arquivo)


if __name__ == "__main__":
    main()
