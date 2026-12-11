"""
Auxiliar do ciclo de coleta (SOMENTE LEITURA do banco; só `preparar` grava arquivos locais de retrato). Não chama a fonte.

  python coleta\\ciclo.py preparar <slug>   -> retrato "antes" + contagens "antes" + dry-run; imprime os tetos (pior caso × 1,25 + 10; tempo × 6 s)
  python coleta\\ciclo.py fechar <slug>     -> depois da execução real (saída em coleta/logs/_saida_<slug>.txt): verifica e lista os motivos de PARADA

Condições de parada avaliadas em `fechar`: status diferente de success (403/429, teto, falha), média > 8 s/pedido, categoria (c), duplicata, órfã,
partida sumida, mudança de status além de agendada → encerrada, eventos/estatísticas que encolheram, jogo lacrado com placar/status alterado ou selo violado.
"""
import glob
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}


def rodar(*args):
    return subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", env=ENV).stdout


def contagens(slug, marca):
    return json.loads(rodar("coleta/contagens_liga.py", slug, marca).splitlines()[-1])


def preparar(slug):
    saida_antes = rodar("coleta/verificar_liga.py", "antes", slug).strip()
    c = contagens(slug, "antes")
    dr = rodar("coleta/coletar_lacuna.py", "--liga", slug, "--max-requests", "250", "--max-minutes", "25", "--banco-esperado", "entreodds", "--dry-run")
    m = re.search(r"total entre (\d+).*? e (\d+)", dr)
    ok = "Checagens: TUDO OK" in dr
    minimo, maximo = (int(m[1]), int(m[2])) if m else (None, None)
    teto_regra = math.ceil(maximo * 1.25 + 10) if maximo else None
    teto = min(teto_regra, 250) if teto_regra else None
    print(json.dumps({"liga": slug, "antes": saida_antes, "contagens_antes": c, "checagens_ok": ok, "pedidos_min": minimo, "pedidos_max": maximo,
                      "teto_regra": teto_regra, "teto_usado": teto, "minutos": math.ceil(teto * 6 / 60) if teto else None,
                      "parcial_esperado": bool(teto_regra and teto_regra > 250),
                      "comando": f"python coleta\\coletar_lacuna.py --liga {slug} --max-requests {teto} --max-minutes {math.ceil(teto * 6 / 60) if teto else '?'} --banco-esperado entreodds"},
                     ensure_ascii=False))
    if not ok:
        print(dr)


def fechar(slug):
    txt = (PASTA / "logs" / f"_saida_{slug}.txt").read_text(encoding="utf-8")
    i = txt.find("{")
    d = json.loads(txt[i:txt.rindex("}") + 1])
    log = sorted(glob.glob(str(PASTA / "logs" / f"{slug}_*Z.jsonl")))[-1]
    L = [json.loads(x) for x in open(log, encoding="utf-8")]
    ts = [datetime.fromisoformat(x["t"]) for x in L]
    seg = (ts[-1] - ts[0]).total_seconds() if len(ts) > 1 else 0
    spp = seg / len(L) if L else 0
    diario = sorted(glob.glob(str(PASTA / "diarios" / f"{slug}_*[0-9]Z.jsonl")))[-1]
    dl = [json.loads(x) for x in open(diario, encoding="utf-8")]
    v = json.loads(re.search(r"\{.*\}", rodar("coleta/verificar_liga.py", "depois", slug), re.S)[0])
    antes = json.loads((PASTA / "verificacoes" / f"contagens_{slug}_antes.json").read_text(encoding="utf-8"))
    depois = contagens(slug, "depois")
    cl = rodar("coleta/classificar_alteracoes.py", slug)
    mc = re.search(r"a=(\d+) a2=(\d+) b=(\d+) c=(\d+)", cl)
    a, a2, b, c = (int(mc[1]), int(mc[2]), int(mc[3]), int(mc[4])) if mc else (None, None, None, None)
    ml = re.search(r"lacrado com placar/status alterado: (\d+)", cl)
    selo_ok = "ÍNTEGRO" in cl
    trans = {k: n for k, n in v.get("transicoes_de_status", {}).items() if k not in ("scheduled->finished", "finished->finished", "scheduled->scheduled")}
    parar = []
    if d["status"] != "success": parar.append(f"status {d['status']}: {d.get('erro')}")
    if spp > 8: parar.append(f"média {spp:.1f} s/pedido (> 8 s)")
    if c: parar.append(f"classificação (c): {c} partidas")
    if v.get("duplicadas"): parar.append("duplicatas")
    if v.get("orfas_sem_time") or v.get("sem_sofascore_id"): parar.append("órfãs/sem id")
    if v.get("sumidas"): parar.append("partidas sumidas")
    if trans: parar.append(f"status inesperado: {trans}")
    if depois["eventos"] < antes["eventos"] or depois["estatisticas_jogador"] < antes["estatisticas_jogador"]: parar.append("eventos/estatísticas encolheram")
    if (ml and int(ml[1])) or not selo_ok: parar.append("lacrado alterado ou selo violado")
    if any(x.get("op") == "delete" for x in dl): parar.append("exclusões no diário")
    novas_dec = 0
    try:
        sys.path.insert(0, str(RAIZ))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from datetime import timezone as tz
        from apps.catalog.models import Match
        from apps.sofascore.models import TrackedLeague
        liga = TrackedLeague.objects.get(slug=slug)
        novas_dec = Match.objects.filter(competition__sofascore_id=liga.tournament_id, season__sofascore_id=liga.season_id,
                                         date__gte=datetime(2026, 12, 1, tzinfo=tz.utc)).count()
    except Exception as exc:  # contagem informativa
        novas_dec = f"erro {exc}"
    print(json.dumps({
        "liga": slug, "status": d["status"], "pedidos": d["pedidos_http"], "seg": round(seg), "s_por_pedido": round(spp, 2), "resumo": d["resumo"],
        "protegidas": d["partidas_protegidas"], "finished_at_assumido": len(d["finished_at_assumido_pela_hora_da_coleta"]),
        "adiadas_vencidas": d["agendadas_vencidas_por_status_da_fonte"], "diario_linhas": len(dl), "diario_mb": round(os.path.getsize(diario) / 1e6, 2),
        "partidas": [antes["partidas"], depois["partidas"]], "encerradas": [antes["encerradas"], depois["encerradas"]],
        "eventos": [antes["eventos"], depois["eventos"]], "estat_jogador": [antes["estatisticas_jogador"], depois["estatisticas_jogador"]],
        "apicache_total": [antes["apicache_total"], depois["apicache_total"]], "syncrun_total": [antes["syncrun_total"], depois["syncrun_total"]],
        "transicoes": v.get("transicoes_de_status"), "novas": v.get("novas"), "classificacao_a_a2_b_c": [a, a2, b, c], "selo_ok": selo_ok,
        "qualidade": v.get("qualidade_dos_encerrados_novos_ou_atualizados"), "partidas_datadas_a_partir_de_2026-12-01": novas_dec,
        "PARAR": parar}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    {"preparar": preparar, "fechar": fechar}[sys.argv[1]](sys.argv[2])
