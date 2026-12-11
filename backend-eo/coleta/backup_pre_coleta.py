"""
CÓPIA LOCAL PRÉ-COLETA (SOMENTE LEITURA, sessão READ ONLY): exporta o conteúdo ATUAL das linhas que a coleta pode atualizar,
para arquivos .jsonl.gz datados, FORA de experimentos/dados/.

Escopo (35 liga-temporadas de coleta/ligas_aprovadas.json):
  * Match: TODAS as partidas dessas liga-temporadas (o calendário atualiza placar/status/data de qualquer uma delas);
  * partidas CANDIDATAS (agendadas com data passada + encerradas nunca lidas): lista em candidatas.json, e seus MatchEvent,
    PlayerMatchStat e ApiCache de detalhes (event-*, postmatch-json) que a leitura de detalhes atualizaria;
  * Competition, Season, Team (das partidas) e Player (dos times) que o upsert pode atualizar;
  * ApiCache: standings/rounds/fixtures/topscorers/json-calendar/json-round das liga-temporadas e event:<id> de todas as partidas;
  * CatalogImportState desses ApiCache; TrackedLeague das 35.
Uso: python coleta\\backup_pre_coleta.py        (recusa rodar se a pasta já existir: nunca sobrescreve)
"""
import gzip
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
DESTINO = PASTA / "backup_pre_coleta_20261124"
sys.path.insert(0, str(PASTA.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402
from django.db.models import Q  # noqa: E402
from django.utils import timezone as djtz  # noqa: E402

from apps.catalog import models as c  # noqa: E402
from apps.sofascore.models import ApiCache, CatalogImportState, TrackedLeague  # noqa: E402


def exportar(nome, queryset, manifesto):
    caminho = DESTINO / f"{nome}.jsonl.gz"
    n = 0
    with gzip.open(caminho, "wt", encoding="utf-8", compresslevel=6) as f:
        for linha in queryset.values().iterator(chunk_size=500):
            f.write(json.dumps(linha, ensure_ascii=False, default=str) + "\n")
            n += 1
    h = hashlib.sha256(caminho.read_bytes()).hexdigest()
    manifesto["arquivos"][caminho.name] = {"linhas": n, "bytes": caminho.stat().st_size, "sha256": h}
    print(f"  {caminho.name}: {n} linhas, {caminho.stat().st_size / 1e6:.1f} MB")


def main():
    if DESTINO.exists():
        raise SystemExit(f"{DESTINO} já existe: nunca sobrescrevo cópias. Nada feito.")
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        cur.execute("select current_database()")
        banco = cur.fetchone()[0]
    DESTINO.mkdir()
    slugs = json.loads((PASTA / "ligas_aprovadas.json").read_text(encoding="utf-8"))["slugs"]
    ligas = list(TrackedLeague.objects.filter(slug__in=slugs))
    assert len(ligas) == len(slugs) == 35, (len(ligas), len(slugs))
    pares = [(l.tournament_id, l.season_id) for l in ligas]
    q_matches = Q()
    for t, s in pares:
        q_matches |= Q(competition__sofascore_id=t, season__sofascore_id=s)
    matches = c.Match.objects.filter(q_matches)
    agora = djtz.now()
    pend = list(matches.exclude(status="finished").filter(date__lt=agora).values_list("pk", "sofascore_id"))
    lidas = set(ApiCache.objects.filter(cache_key__startswith="postmatch-json:").values_list("cache_key", flat=True))
    nunca = [(pk, sid) for pk, sid in matches.filter(status="finished", sofascore_id__isnull=False).values_list("pk", "sofascore_id")
             if f"postmatch-json:{sid}" not in lidas]
    cand_pk = [pk for pk, _ in pend + nunca]
    cand_sid = [sid for _, sid in pend + nunca if sid]
    manifesto = {"gerado_em_utc": agora.isoformat(), "banco": banco, "somente_leitura": True, "ligas": slugs,
                 "partidas_candidatas": {"agendadas_com_data_passada": len(pend), "encerradas_nunca_lidas": len(nunca), "total": len(cand_pk)},
                 "arquivos": {}}
    (DESTINO / "candidatas.json").write_text(json.dumps({"agendadas_data_passada": [s for _, s in pend], "encerradas_nunca_lidas": [s for _, s in nunca]}), encoding="utf-8")
    print(f"Candidatas: {len(pend)} agendadas vencidas + {len(nunca)} encerradas nunca lidas = {len(cand_pk)}")
    exportar("trackedleague", TrackedLeague.objects.filter(slug__in=slugs), manifesto)
    exportar("catalog_match", matches, manifesto)
    exportar("catalog_competition", c.Competition.objects.filter(sofascore_id__in={t for t, _ in pares}), manifesto)
    exportar("catalog_season", c.Season.objects.filter(sofascore_id__in={s for _, s in pares}), manifesto)
    team_ids = set(matches.values_list("home_team_id", flat=True)) | set(matches.values_list("away_team_id", flat=True))
    team_ids.discard(None)
    exportar("catalog_team", c.Team.objects.filter(pk__in=team_ids), manifesto)
    exportar("catalog_player", c.Player.objects.filter(team_id__in=team_ids), manifesto)
    exportar("catalog_matchevent_candidatas", c.MatchEvent.objects.filter(match_id__in=cand_pk), manifesto)
    exportar("catalog_playermatchstat_candidatas", c.PlayerMatchStat.objects.filter(match_id__in=cand_pk), manifesto)
    chaves_liga = Q()
    for t, s in pares:
        chaves_liga |= Q(cache_key__in=[f"standings:{t}:{s}", f"rounds:{t}:{s}", f"fixtures:{t}:{s}", f"topscorers:{t}:{s}", f"json-calendar:{t}:{s}", f"cuptrees:{t}:{s}"])
        chaves_liga |= Q(cache_key__startswith=f"json-round:{t}:{s}:")
    todos_sid = [sid for sid in matches.filter(sofascore_id__isnull=False).values_list("sofascore_id", flat=True)]
    chaves_evento = [f"event:{sid}" for sid in todos_sid]
    chaves_cand = []
    for sid in cand_sid:
        chaves_cand += [f"postmatch-json:{sid}", f"event-stats:{sid}", f"event-lineups:{sid}", f"event-incidents:{sid}",
                        f"event-extra:{sid}:shotmap", f"event-extra:{sid}:average-positions", f"event-extra:{sid}:graph/momentum"]
    ac = ApiCache.objects.filter(chaves_liga | Q(cache_key__in=chaves_evento) | Q(cache_key__in=chaves_cand))
    exportar("sofascore_apicache", ac, manifesto)
    exportar("sofascore_catalogimportstate", CatalogImportState.objects.filter(cache_id__in=ac.values("pk")), manifesto)
    manifesto["total_bytes"] = sum(v["bytes"] for v in manifesto["arquivos"].values())
    manifesto["total_linhas"] = sum(v["linhas"] for v in manifesto["arquivos"].values())
    (DESTINO / "MANIFESTO.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nTOTAL: {manifesto['total_linhas']} linhas, {manifesto['total_bytes'] / 1e6:.1f} MB em {DESTINO}")


if __name__ == "__main__":
    main()
