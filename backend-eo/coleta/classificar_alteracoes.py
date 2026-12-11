"""Classifica (SOMENTE LEITURA) as alterações em partidas ENCERRADAS de uma coleta (regra H20/H21):
 (a) só acréscimo de round_info em source_coverage -> esperado; (b) releitura de "encerrada sem leitura de detalhes" (listada no dry-run/candidatas.json),
 dados só preenchidos/corrigidos, sem encolher, placar/status iguais -> esperado, listada; (a2) [aprovada pelo usuário em 25/11/2026] só o campo textual de nome de time atualizado para o nome atual de `Team.name` (renomeação na fonte) -> esperado, listada; (c) qualquer outra -> PARA.
 Também: lacrado (snapshot íntegro? placar/status de partida lacrada mudou?), eventos/estatísticas antes x depois das (b).
Uso: python coleta\classificar_alteracoes.py <slug>"""
import glob, gzip, json, os, sys
from pathlib import Path
PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent)); sys.path.insert(0, str(PASTA.parent / "experimentos"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django; django.setup()
from django.db import connection
with connection.cursor() as cur: cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
from apps.catalog import models as c
import selo_lacrado, lacrado, v0_offline as v0
slug = sys.argv[1]
# Uma coleta interrompida e retomada no mesmo dia deixa vários diários e retratos "antes": o "antes" é o PRIMEIRO retrato do dia
# e o diário reúne todas as execuções do dia (senão o que a execução interrompida já gravou parece "alteração de partida antiga").
_diarios = sorted(glob.glob(str(PASTA / "diarios" / f"{slug}_*[0-9]Z.jsonl")))
_dia = os.path.basename(_diarios[-1])[len(slug) + 1:][:10]
_diarios = [f for f in _diarios if os.path.basename(f)[len(slug) + 1:][:10] == _dia]
_retratos = sorted(glob.glob(str(PASTA / "verificacoes" / f"{slug}_antes_{_dia}_*.json"))) or sorted(glob.glob(str(PASTA / "verificacoes" / f"{slug}_antes_*.json")))[-1:]
antes = json.load(open(_retratos[0], encoding="utf-8")); antes = antes.get("partidas", antes)
D = [json.loads(l) for f in _diarios for l in open(f, encoding="utf-8")]
cand = set(json.load(open(PASTA / "backup_pre_coleta_20261124" / "candidatas.json"))["encerradas_nunca_lidas"])
primeiro, ultimo = {}, {}
for x in D:
    if x.get("tabela") == "catalog.Match" and x["op"] == "update":
        primeiro.setdefault(x["pk"], x.get("antigo") or {}); ultimo.setdefault(x["pk"], {}).update(x["novo"])
lac = {p.id for p in v0.carregar_partidas() if p.home_name and p.away_name and lacrado.eh_lacrado(p.date)}
cat = {"a": [], "a2": [], "b": [], "c": []}; lac_toc = []; lac_crit = []
for pk, nov in ultimo.items():
    if antes.get(pk, {}).get("status") != "finished": continue
    ant = primeiro[pk]
    mud = {k for k, v in nov.items() if k in ant and str(ant[k]) != str(v) and not (k == "source_coverage")}
    sc_a, sc_n = ant.get("source_coverage") or {}, nov.get("source_coverage") or {}
    sc_dif = {k for k in set(sc_a) | set(sc_n) if sc_a.get(k) != sc_n.get(k)}
    sid = antes[pk]["sofascore_id"]
    if pk in lac: lac_toc.append(pk)
    crit = {"home_score", "away_score", "status"} & mud
    if pk in lac and crit: lac_crit.append(pk)
    nomes = {"home_team_name": "home_team", "away_team_name": "away_team"}
    if not mud and sc_dif <= {"round_info"}: cat["a"].append(pk)
    elif mud and mud <= set(nomes) and sc_dif <= {"round_info"} and all(
            getattr(c.Match.objects.select_related(nomes[k]).get(pk=pk), nomes[k]).name == nov[k] for k in mud):
        cat["a2"].append((pk, sid, sorted(mud)))
    elif sid in cand and not crit: cat["b"].append((pk, sid, sorted(mud)))
    elif not mud and sid in cand: cat["b"].append((pk, sid, sorted(sc_dif)))
    else: cat["c"].append((pk, sid, sorted(mud), sorted(sc_dif)))
print(f"{slug}: encerradas antigas tocadas: a={len(cat['a'])} a2={len(cat['a2'])} b={len(cat['b'])} c={len(cat['c'])}")
for pk, sid, m in cat["a2"]: print("  (a2) nome textual atualizado:", sid, m)
for pk, sid, m in cat["b"]: print("  (b)", sid, "campos:", m)
for r in cat["c"]: print("  (c) PARA:", r)
print("lacrados entre as encerradas tocadas:", len(lac_toc), "| lacrado com placar/status alterado:", len(lac_crit))
try: selo_lacrado.verificar_selo(); print("selo do snapshot: ÍNTEGRO")
except Exception as e: print("selo do snapshot: VIOLADO", e)
B = PASTA / "backup_pre_coleta_20261124"
pk2 = {pk: sid for pk, sid, _ in cat["b"]}
if pk2:
    ev, ps = {}, {}
    for nome, d in (("catalog_matchevent_candidatas", ev), ("catalog_playermatchstat_candidatas", ps)):
        for l in gzip.open(B / f"{nome}.jsonl.gz", "rt", encoding="utf-8"):
            r = json.loads(l); d[str(r["match_id"])] = d.get(str(r["match_id"]), 0) + 1
    for pk, sid in pk2.items():
        m = c.Match.objects.get(pk=pk); e1, p1 = m.eventos.count(), c.PlayerMatchStat.objects.filter(match=m).count()
        print(f"  (b) {sid}: eventos {ev.get(pk, 0)}->{e1}, estat. jogador {ps.get(pk, 0)}->{p1}", "ENCOLHEU" if e1 < ev.get(pk, 0) or p1 < ps.get(pk, 0) else "ok")
