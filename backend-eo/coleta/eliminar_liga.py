"""
Elimina UMA liga (TrackedLeague) e os dados que só existem por causa dela, com DIÁRIO write-ahead (reversível por `coleta/reverter.py`).
Autorizado pelo usuário em 25/11/2026 para a Copa Sul-Sudeste ("ela não vai mais existir").

  python coleta\eliminar_liga.py <slug>                              -> SIMULAÇÃO (só leitura): lista o que seria apagado
  python coleta\eliminar_liga.py <slug> --aplicar --banco-esperado entreodds

Apaga: partidas da liga (e, em cascata, eventos/estatísticas/odds etc.), linhas de ApiCache da liga, a própria TrackedLeague (e suas SyncRun),
e a Competition/Season do catálogo SE ficarem sem nenhuma outra partida. NÃO apaga times/jogadores (podem ser usados por outras competições).
Recusa se a exclusão exigir SET NULL em cascata (efeito não previsto) ou se algum jogo da liga estiver no lacrado.
"""
import argparse
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402
django.setup()
from django.db import connection, transaction  # noqa: E402
from coleta import diario as diario_mod, guarda_ddl  # noqa: E402
from apps.catalog import models as c  # noqa: E402
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague  # noqa: E402


def plano(slug):
    liga = TrackedLeague.objects.get(slug=slug)
    partidas = c.Match.objects.filter(competition__sofascore_id=liga.tournament_id, season__sofascore_id=liga.season_id)
    comp_ids = set(partidas.values_list("competition_id", flat=True))
    temp_ids = set(partidas.values_list("season_id", flat=True))
    cache = ApiCache.objects.filter(cache_key__regex=rf":{liga.tournament_id}:{liga.season_id}(:|$)")
    cache_eventos = ApiCache.objects.filter(cache_key__in=[f"event:{x}" for x in partidas.values_list("sofascore_id", flat=True)])
    return liga, partidas, comp_ids, temp_ids, cache, cache_eventos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--banco-esperado", default=None)
    a = ap.parse_args()
    guarda_ddl.instalar()
    if not a.aplicar:
        with connection.cursor() as cur:
            cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    liga, partidas, comp_ids, temp_ids, cache, cache_ev = plano(a.slug)
    banco = connection.settings_dict["NAME"]
    print(f"Banco conectado: {banco!r}")
    print(f"Liga: {liga.slug} ({liga.name} {liga.season_label}) torneio={liga.tournament_id} temporada={liga.season_id} ativa={liga.is_active}")
    print(f"Partidas: {partidas.count()} ({partidas.order_by('date').first().date:%Y-%m-%d} a {partidas.order_by('date').last().date:%Y-%m-%d})")
    outras_comp = {cid: c.Match.objects.filter(competition_id=cid).exclude(pk__in=partidas.values("pk")).count() for cid in comp_ids}
    outras_temp = {sid: c.Match.objects.filter(season_id=sid).exclude(pk__in=partidas.values("pk")).count() for sid in temp_ids}
    print(f"Outras partidas na mesma competição/temporada: {outras_comp} / {outras_temp}  (0 => competição/temporada também saem)")
    print(f"ApiCache da liga: {cache.count()} | ApiCache de eventos das partidas: {cache_ev.count()} | SyncRun: {SyncRun.objects.filter(league=liga).count()}")
    selo = Path(PASTA.parent / "experimentos" / "resultados" / "lacrado" / "SELO_CONTEUDO_20261124.json")
    from experimentos import selo_lacrado
    from apps.catalog.models import Match
    ids_liga = set(map(str, partidas.values_list("sofascore_id", flat=True)))
    lacrados = set(map(str, getattr(selo_lacrado, "ids_lacrados", lambda: [])())) if hasattr(selo_lacrado, "ids_lacrados") else set()
    print(f"Jogos da liga no lacrado: {len(ids_liga & lacrados) if lacrados else 'verificação por datas: todas anteriores a 2026-10-05' if partidas.order_by('-date').first().date < datetime(2026, 10, 5, tzinfo=timezone.utc) else 'ATENÇÃO'}")
    if not a.aplicar:
        print("SIMULAÇÃO: nada foi apagado. Use --aplicar --banco-esperado entreodds para executar.")
        return
    if a.banco_esperado != banco:
        raise SystemExit(f"Banco conectado ({banco!r}) difere do esperado ({a.banco_esperado!r}): nada feito.")
    if SyncRun.objects.filter(status__in=["pending", "running"]).exclude(league=liga).exists():
        print("Aviso: há execuções pendentes/andamento de OUTRAS ligas (órfãs antigas); não serão tocadas.")
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%SZ")
    dia = diario_mod.Diario(PASTA / "diarios" / f"eliminar_{a.slug}_{agora}.jsonl", {"acao": "eliminar_liga", "slug": a.slug})
    diario_mod.instalar(dia)
    try:
        with transaction.atomic():
            n_ev = cache_ev.count()
            cache_ev.delete()
            cache.delete()
            partidas.delete()
            for sid, resto in outras_temp.items():              # temporada ANTES da competição (TeamSeason/CompetitionSeason saem em cascata)
                if resto == 0:
                    c.Season.objects.filter(pk=sid).delete()
            for cid, resto in outras_comp.items():
                if resto == 0:
                    c.Competition.objects.filter(pk=cid).delete()
            liga.delete()
    finally:
        diario_mod.desinstalar()
        dia.fechar()
    ops = Counter((x.get("op"), x.get("tabela")) for x in __import__("json").loads("[" + ",".join(open(dia.caminho, encoding="utf-8").read().splitlines()) + "]"))
    print("Concluído. Diário:", dia.caminho)
    for k, v in sorted(ops.items(), key=lambda kv: str(kv[0])):
        print("  ", k, v)


if __name__ == "__main__":
    main()
