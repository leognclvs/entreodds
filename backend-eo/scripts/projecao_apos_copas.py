"""Projeção da Série A 2026 DEPOIS da Libertadores (28/11) e da final da Copa do Brasil (06/12): simulação EM SECO, sem gravar nada (H58).

Calcula a projeção com o regime de vagas atual e com os resultados reais informados (só na memória deste processo: não altera configuração,
não grava no banco e não toca em cache compartilhado) e mostra, lado a lado, as chances de Libertadores (grupos), pré-Libertadores,
Sul-Americana e rebaixamento. Depois de conferir, o procedimento para valer (item 4 do checklist, em docs/PROCEDIMENTO_PROJECAO_APOS_COPAS.md)
é registrar os resultados na configuração da temporada.

Uso (a partir de backend-eo/):
  python scripts/projecao_apos_copas.py --libertadores nenhum                      (estado atual, sem título continental brasileiro)
  python scripts/projecao_apos_copas.py --libertadores Flamengo --copa Palmeiras    (nome ou id Sofascore do time)
  python scripts/projecao_apos_copas.py --libertadores nenhum --sula Bahia
Parâmetros: --libertadores / --sula = campeão BRASILEIRO do torneio (ou "nenhum"); --copa = campeão da Copa do Brasil (só confere se é um dos dois
finalistas já cadastrados; pelo regulamento o resultado da final não altera a tabela do Brasileirão).
"""
import argparse
import copy
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.core.cache import cache  # noqa: E402
from django.db import connection  # noqa: E402

with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")        # nenhuma escrita é possível nesta sessão

from apps.catalog import models as c  # noqa: E402
from apps.sofascore import season_forecast as sf  # noqa: E402
from apps.sofascore.models import TrackedLeague  # noqa: E402

CHAVE = (325, 87678)


def resolver(texto):
    if texto is None or texto.lower() in ("nenhum", "none", "-"):
        return None
    achados = list(c.Team.objects.filter(sofascore_id=int(texto)) if texto.isdigit() else c.Team.objects.filter(name__icontains=texto))
    if len(achados) != 1:
        sys.exit(f"Time '{texto}': {len(achados)} resultados ({[t.name for t in achados][:5]}). Use o id Sofascore exato.")
    return str(achados[0].sofascore_id), achados[0].name


def projetar(liga, qualificacao):
    original = sf.PROFILES[CHAVE]
    sf.PROFILES[CHAVE] = {**original, "qualification": qualificacao}
    try:
        cache.clear()                                                           # cache só em memória deste processo
        return sf.forecast(liga, scenario_scores={}, persist=False)      # como no Studio (cenário sem placares): 10.000 simulações e a tabela atual
    finally:
        sf.PROFILES[CHAVE] = original


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--libertadores", default="nenhum")
    ap.add_argument("--sula", default="nenhum")
    ap.add_argument("--copa", default=None)
    a = ap.parse_args()
    liga = TrackedLeague.objects.filter(tournament_id=CHAVE[0], season_id=CHAVE[1], is_active=True).first()
    if not liga:
        sys.exit("Liga da Série A 2026 não encontrada/ativa.")
    temporada = c.Season.objects.get(sofascore_id=CHAVE[1])
    competicao = c.Competition.objects.get(sofascore_id=CHAVE[0])
    if (competicao.format_config or {}).get("qualification") or (temporada.format_config or {}).get("qualification"):
        sys.exit("A configuração do banco já define 'qualification' (ela tem precedência sobre o padrão do código): esta simulação não a sobrescreveria. Abortado.")
    base = copy.deepcopy(sf.PROFILES[CHAVE]["qualification"])
    lib, sula, copa = resolver(a.libertadores), resolver(a.sula), resolver(a.copa)
    novo = {**base, "libertadores_winner": lib[0] if lib else None, "sudamericana_winner": sula[0] if sula else None}
    print("Finalistas da Copa do Brasil cadastrados:", base["copa_finalists"])
    if copa:
        print(f"Campeão da Copa informado: {copa[1]} ({copa[0]}) ->", "é finalista cadastrado" if copa[0] in base["copa_finalists"] else "NÃO é um dos finalistas cadastrados: revise `copa_finalists`")
        print("  (o resultado da final não altera a tabela; só importa quem são os finalistas e se algum cair)")
    print(f"Atual: Libertadores={base.get('libertadores_winner')} Sul-Americana={base.get('sudamericana_winner')}  ->  Simulado: Libertadores={lib and lib[1]} Sul-Americana={sula and sula[1]}")
    antes = projetar(liga, base)
    depois = projetar(liga, novo)
    if not antes.get("available") or not depois.get("available"):
        sys.exit(f"Projeção indisponível: {antes.get('reason') or depois.get('reason')}")
    nomes = {str(r["team_id"]): r.get("team_name") for r in antes["table"]}
    rot = {col["id"]: col["label"] for col in antes["columns"]}
    colunas = [col["id"] for col in antes["columns"]]
    pa = {str(t["team_id"]): t["probabilities"] for t in antes["teams"]}
    pd = {str(t["team_id"]): t["probabilities"] for t in depois["teams"]}
    print(f"\n{'#':>2} {'Time':22s} " + " ".join(f"{rot[k][:14]:>16s}" for k in colunas) + "   (antes → depois, em %)")
    for r in antes["table"]:
        tid = str(r["team_id"])
        cel = []
        for k in colunas:
            x, y = pa[tid].get(k), pd[tid].get(k)
            f = lambda v: "—" if v is None else f"{v * 100:.1f}"
            cel.append(f"{f(x):>6s}→{f(y):<6s}" + (" *" if x is not None and y is not None and abs(x - y) > 0.005 else "  "))
        print(f"{r['position']:>2} {(nomes.get(tid) or tid)[:22]:22s} " + " ".join(cel))
    print("\n* = mudou mais de 0,5 p.p. Nada foi gravado (sessão do banco somente leitura; configuração só em memória).")


if __name__ == "__main__":
    main()
