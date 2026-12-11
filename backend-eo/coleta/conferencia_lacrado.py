"""Conferência SOMENTE LEITURA do conjunto lacrado frente ao banco após a coleta (hash dos ids + comparação campo a campo)."""
import glob, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "experimentos"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django; django.setup()
from django.db import connection
with connection.cursor() as cur: cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
import lacrado, v0_offline as v0
from apps.catalog import models as c
CORTE = lacrado.CORTE
ps = v0.carregar_partidas()
h, n = lacrado.hash_dos_lacrados(ps)
print("1) hash recalculado (ids do ARQUIVO extraído):", h, n, "| igual ao registrado:", (h, n) == (lacrado.HASH_LACRADO, lacrado.N_LACRADO))
lac = {p.id: p for p in ps if p.home_name and p.away_name and lacrado.eh_lacrado(p.date)}
# hash dos ids lacrados que EXISTEM hoje no banco como encerrados (mesma regra, usando o banco)
import hashlib
db = c.Match.objects.filter(pk__in=list(lac)).values("pk", "status", "date", "home_score", "away_score", "home_xg", "away_xg", "home_shots", "away_shots",
     "home_shots_on_target", "away_shots_on_target", "home_corners", "away_corners", "home_fouls", "away_fouls", "home_yellow_cards", "away_yellow_cards",
     "home_possession", "away_possession", "home_passes", "away_passes", "referee_name")
mapa = {"home_score": "home_score", "away_score": "away_score", "home_xg": "hxg", "away_xg": "axg", "home_shots": "hshots", "away_shots": "ashots",
        "home_shots_on_target": "hsot", "away_shots_on_target": "asot", "home_corners": "hcorners", "away_corners": "acorners", "home_fouls": "hfouls",
        "away_fouls": "afouls", "home_yellow_cards": "hyellow", "away_yellow_cards": "ayellow", "home_possession": "hpossession", "away_possession": "apossession",
        "home_passes": "hpasses", "away_passes": "apasses"}
rows = {str(r["pk"]): r for r in db}
ids_db = sorted(k for k, r in rows.items() if r["status"] == "finished" and r["date"] >= CORTE)
print("   ids lacrados presentes no banco como encerrados com data>=corte:", len(ids_db), "hash:", hashlib.sha256("\n".join(ids_db).encode()).hexdigest()[:16], "...")
print("   O hash cobre SÓ a lista ordenada de ids (pk) dos jogos lacrados; NÃO cobre metadados nem xG.")
dif = {}
for k, p in lac.items():
    r = rows.get(k)
    if r is None: dif.setdefault("ausente_no_banco", []).append(k); continue
    for col, att in mapa.items():
        a = float(r[col] or 0); b = float(getattr(p, att) or 0)
        if abs(a - b) > 1e-9: dif.setdefault(col, []).append(k)
    if (r["referee_name"] or "") != (p.referee or ""): dif.setdefault("referee_name", []).append(k)
    if r["status"] != "finished": dif.setdefault("status", []).append(k)
print("   Comparação campo a campo (extração de dados vs banco hoje), lacrados:", {k: len(v) for k, v in dif.items()} or "NENHUMA diferença")
tocados = set()
for g in glob.glob(str(Path(__file__).parent / "diarios" / "*[0-9]Z.jsonl")):
    for l in open(g, encoding="utf-8"):
        x = json.loads(l)
        if x.get("tabela") == "catalog.Match": tocados.add(x["pk"])
print("   Partidas Match tocadas pelas coletas (Série A+B):", len(tocados), "| delas no conjunto lacrado:", len(tocados & set(lac)), "|", sorted(tocados & set(lac))[:5])
# item 1: 335 marcadas
antes = json.load(open(sorted(glob.glob(str(Path(__file__).parent / "verificacoes" / "serie-a_antes_*.json")))[-1], encoding="utf-8")); antes = antes.get("partidas", antes)
marc = set()
for l in open(sorted(glob.glob(str(Path(__file__).parent / "diarios" / "serie-a_*[0-9]Z.jsonl")))[-1], encoding="utf-8"):
    x = json.loads(l)
    if x.get("tabela") == "catalog.Match" and x["op"] == "update" and antes.get(x["pk"], {}).get("status") == "finished": marc.add(x["pk"])
ant = [pk for pk in marc if datetime.fromisoformat(antes[pk]["data"]) < CORTE]
pos = [pk for pk in marc if datetime.fromisoformat(antes[pk]["data"]) >= CORTE]
print(f"2) Das {len(marc)} encerradas alteradas na Série A: {len(ant)} com data < {CORTE.date()} (desenvolvimento); {len(pos)} com data >= corte (lacrado); dessas, no lacrado extraído: {len(set(pos) & set(lac))}")
# item 2: 5 partidas
campos = ["home_score", "away_score", "status", "home_xg", "away_xg", "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target", "home_corners", "away_corners",
          "home_fouls", "away_fouls", "home_yellow_cards", "away_yellow_cards", "home_red_cards", "away_red_cards", "home_possession", "away_possession", "home_passes", "away_passes",
          "home_pass_accuracy", "away_pass_accuracy", "home_coach", "away_coach", "referee_name"]
campos = [f for f in campos if f in {x.name for x in c.Match._meta.fields}]
alvo = {15238229, 15238231, 15238232, 15238238, 15238239}
D = [json.loads(l) for l in open(sorted(glob.glob(str(Path(__file__).parent / "diarios" / "serie-a_*[0-9]Z.jsonl")))[-1], encoding="utf-8")]
primeiro = {}
for x in D:
    if x.get("tabela") == "catalog.Match" and x["op"] == "update" and x.get("antigo"): primeiro.setdefault(x["pk"], x["antigo"])
print("3) 5 partidas, antes (diário) -> depois (banco):")
for m in c.Match.objects.filter(sofascore_id__in=alvo):
    a = primeiro.get(str(m.pk), {}); 
    print(f"  {m.sofascore_id} data {m.date:%Y-%m-%d} (lacrado: {m.date >= CORTE})")
    muda = []; igual = []
    for f in campos:
        ant_v, dep_v = a.get(f), getattr(m, f)
        if ant_v is None and f not in a: continue
        try: same = abs(float(ant_v) - float(dep_v)) < 1e-9
        except (TypeError, ValueError): same = str(ant_v) == str(dep_v)
        (igual if same else muda).append((f, ant_v, dep_v))
    for f, x1, x2 in muda: print(f"     {f}: {x1} -> {x2}")
    print("     inalterados:", [f for f, _, _ in igual if f in ("home_score", "away_score", "status")], "| outros campos inalterados:", len(igual))
    ev0 = None
