"""
Verificação SOMENTE LEITURA (sessão READ ONLY) de uma liga-temporada, antes e depois de uma coleta.
  python coleta\\verificar_liga.py antes  <slug>    -> grava coleta\\verificacoes\\<slug>_antes_<hora>.json
  python coleta\\verificar_liga.py depois <slug>    -> compara com o último 'antes' e relata:
      partidas novas, atualizadas (por tipo de mudança), ANTIGAS ALTERADAS DE FORMA INESPERADA (encerradas que mudaram),
      duplicadas (mesma competição, temporada, times e data), sem sofascore_id, órfãs (sem times/temporada/competição),
      e a qualidade dos dados novos (placar, xG, escanteios, amarelos, árbitro; 0x0 que parece "sem dado").
"""
import hashlib
import json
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
from django.db import connection  # noqa: E402
from django.db.models import Count  # noqa: E402

from apps.catalog import models as c  # noqa: E402
from apps.sofascore.models import TrackedLeague  # noqa: E402

with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

CAMPOS = [f for f in c.Match._meta.fields if f.name not in ("created_at",)]


def partidas(liga):
    return c.Match.objects.filter(competition__sofascore_id=liga.tournament_id, season__sofascore_id=liga.season_id)


def tirar(liga):
    saida = {}
    for m in partidas(liga).annotate(ev=Count("eventos", distinct=True)):
        dados = [str(getattr(m, f.attname)) for f in CAMPOS]
        saida[str(m.pk)] = {"status": m.status, "data": m.date.isoformat(), "sofascore_id": m.sofascore_id,
                            "hash": hashlib.md5("|".join(dados).encode()).hexdigest(), "eventos": m.ev}
    return saida


def qualidade(liga, ids):
    q = Counter()
    for m in partidas(liga).filter(pk__in=ids, status="finished"):
        q["encerradas_novas"] += 1
        q["com_placar"] += m.home_score is not None and m.away_score is not None
        for nome, a, b in (("xg", "home_xg", "away_xg"), ("escanteios", "home_corners", "away_corners"),
                           ("amarelos", "home_yellow_cards", "away_yellow_cards"), ("chutes", "home_shots", "away_shots")):
            if hasattr(m, a):
                va, vb = getattr(m, a) or 0, getattr(m, b) or 0
                q[f"{nome}_preenchido"] += (va != 0 or vb != 0)
                q[f"{nome}_zero_zero"] += (va == 0 and vb == 0)
        if hasattr(m, "referee_name"):
            q["arbitro_preenchido"] += bool(m.referee_name)
    return dict(q)


def main(modo, slug):
    liga = TrackedLeague.objects.get(slug=slug)
    pasta = PASTA / "verificacoes"
    pasta.mkdir(exist_ok=True)
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%MZ")
    if modo == "antes":
        snap = tirar(liga)
        arq = pasta / f"{slug}_antes_{agora}.json"
        assert not arq.exists()
        arq.write_text(json.dumps(snap), encoding="utf-8")
        print("antes:", len(snap), "partidas;", dict(Counter(v["status"] for v in snap.values())), "->", arq.name)
        return
    antes_arq = sorted(pasta.glob(f"{slug}_antes_*.json"))[-1]
    antes = json.loads(antes_arq.read_text(encoding="utf-8"))
    depois = tirar(liga)
    novas = [k for k in depois if k not in antes]
    sumidas = [k for k in antes if k not in depois]
    mudou = [k for k in antes if k in depois and antes[k]["hash"] != depois[k]["hash"]]
    transicao = Counter((antes[k]["status"], depois[k]["status"]) for k in mudou)
    inesperadas = [k for k in mudou if antes[k]["status"] == "finished"]
    dup = Counter()
    for m in partidas(liga).values("home_team_id", "away_team_id", "date"):
        dup[(m["home_team_id"], m["away_team_id"], m["date"])] += 1
    duplicadas = sum(1 for v in dup.values() if v > 1)
    sem_id = partidas(liga).filter(sofascore_id__isnull=True).count()
    orfas = partidas(liga).filter(home_team__isnull=True).count() + partidas(liga).filter(away_team__isnull=True).count()
    print(json.dumps({
        "liga": slug, "antes_arquivo": antes_arq.name, "partidas_antes": len(antes), "partidas_depois": len(depois),
        "novas": len(novas), "sumidas": len(sumidas), "alteradas": len(mudou), "transicoes_de_status": {f"{a}->{b}": n for (a, b), n in transicao.items()},
        "ANTIGAS_ENCERRADAS_ALTERADAS": len(inesperadas), "ids_antigas_encerradas_alteradas": inesperadas[:20],
        "duplicadas": duplicadas, "sem_sofascore_id": sem_id, "orfas_sem_time": orfas,
        "qualidade_dos_encerrados_novos_ou_atualizados": qualidade(liga, set(novas) | {k for k in mudou if antes[k]["status"] != "finished"}),
        "totais_depois": dict(Counter(v["status"] for v in depois.values())),
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
