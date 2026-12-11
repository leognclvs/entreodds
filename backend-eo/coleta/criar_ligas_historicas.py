"""
Cria as TrackedLeague das temporadas históricas das Séries A–D do Brasil (2022–2025), autorizado pelo usuário em 25/11/2026
("baixe as temporadas 2022–2025 das séries A à D"). Cria INATIVAS (is_active=False, sync_enabled=False): não aparecem no site nem entram no
sync automático; o único uso é permitir o escopo da coleta (`scope.allowed_pairs` = qualquer TrackedLeague). Diário write-ahead (reversível).

  python coleta\criar_ligas_historicas.py                                  -> SIMULAÇÃO
  python coleta\criar_ligas_historicas.py --aplicar --banco-esperado entreodds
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
from django.db import connection, transaction  # noqa: E402
from coleta import diario as diario_mod, guarda_ddl  # noqa: E402
from apps.sofascore.models import TrackedLeague  # noqa: E402

# (série, torneio, {ano: season_id}) — ids lidos da página pública de cada torneio em 25/11/2026
SERIES = {
    "a": ("Brasileirão Série A", 325, {2025: 72034, 2024: 58766, 2023: 48982, 2022: 40557}, "serie-a"),
    "b": ("Brasileirão Série B", 390, {2025: 72603, 2024: 59015, 2023: 49058, 2022: 40560}, "brasileirao-serie-b-2026"),
    "c": ("Brasileirão Série C", 1281, {2025: 72841, 2024: 59016, 2023: 49328, 2022: 40640}, "brasileirao-serie-c-2026"),
    "d": ("Brasileirão Série D", 10326, {2025: 72842, 2024: 59244, 2023: 49355, 2022: 40711}, "brasileirao-serie-d-2026"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--banco-esperado", default=None)
    a = ap.parse_args()
    guarda_ddl.instalar()
    banco = connection.settings_dict["NAME"]
    print(f"Banco conectado: {banco!r}")
    novos = []
    for letra, (nome, tid, anos, slug_modelo) in SERIES.items():
        modelo = TrackedLeague.objects.get(slug=slug_modelo)
        for ano, sid in sorted(anos.items()):
            slug = f"brasileirao-serie-{letra}-{ano}"
            ja = TrackedLeague.objects.filter(slug=slug).first() or TrackedLeague.objects.filter(tournament_id=tid, season_id=sid).first()
            print(f"  {slug}: torneio={tid} temporada={sid} {'JÁ EXISTE (' + ja.slug + ')' if ja else 'criar'}")
            if not ja:
                novos.append(dict(tournament_id=tid, season_id=sid, season_label=str(ano), name=nome, country=modelo.country, logo=modelo.logo, slug=slug,
                                  is_active=False, sort_order=modelo.sort_order, source_url=modelo.source_url, sync_enabled=False,
                                  sync_interval_minutes=modelo.sync_interval_minutes))
    if not a.aplicar:
        print(f"SIMULAÇÃO: {len(novos)} ligas seriam criadas. Nada foi gravado.")
        return
    if a.banco_esperado != banco:
        raise SystemExit(f"Banco conectado ({banco!r}) difere do esperado ({a.banco_esperado!r}): nada feito.")
    dia = diario_mod.Diario(PASTA / "diarios" / f"criar_ligas_historicas_{datetime.now(timezone.utc):%Y-%m-%d_%H%M%SZ}.jsonl", {"acao": "criar_ligas_historicas"})
    diario_mod.instalar(dia)
    try:
        with transaction.atomic():
            for d in novos:
                TrackedLeague.objects.create(**d)
    finally:
        diario_mod.desinstalar()
        dia.fechar()
    print(f"Criadas {len(novos)} ligas. Diário: {dia.caminho}")


if __name__ == "__main__":
    main()
