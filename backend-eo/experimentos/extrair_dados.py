"""
Extração ÚNICA dos dados do Neon para arquivos locais (SOMENTE LEITURA).

Por que existe: o backtest percorre milhares de partidas; consultar o Neon a cada
jogo seria lento (1 a 3 s por jogo) e arriscado para um banco compartilhado com o
EntreOdds. Aqui lemos tudo uma vez e gravamos em `experimentos/dados/` (ignorado
pelo git, pois é regenerável). Todo o resto do trabalho roda offline.

Garantias de segurança:
  * só `SELECT` (usa `.values_list()`/`.iterator()`), nenhuma escrita;
  * tenta abrir a sessão do Postgres como READ ONLY (trava extra no servidor);
  * não importa nem executa nenhum comando de coleta do app `sofascore`.

Como rodar (a partir de `backend-eo/`):
    venv\\Scripts\\python experimentos\\extrair_dados.py

Saídas (em `experimentos/dados/`):
    partidas.csv               uma linha por partida ENCERRADA, valores BRUTOS do banco
    lados_jogadores.csv        soma de PlayerMatchStat por (partida, lado) — grandes chances e defesas
    gols_por_tempo.csv         gols a favor/contra por tempo, por (partida, lado), como o coletor atual calcula
    divergencias_times.csv     nomes de time em texto que diferem de Team.name, e times duplicados
    resumo_extracao.json       contagens e data da extração
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# Permite rodar de qualquer pasta: coloca `backend-eo/` no caminho e aponta as configurações.
RAIZ_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_BACKEND))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.db.models import Count, Sum  # noqa: E402

from apps.catalog.models import Match, MatchEvent, PlayerMatchStat, Team  # noqa: E402

PASTA_DADOS = Path(__file__).resolve().parent / "dados"

#: Colunas brutas de `Match` copiadas SEM transformação. O motor atual (v0) usa os
#: valores como estão (inclusive 0 no lugar de "sem dado"), então precisamos do bruto.
COLUNAS_PARTIDA = [
    "id", "competition_id", "competition_name", "season_id", "group_name", "matchday", "date", "status",
    "home_team_id", "away_team_id", "home_team_name", "away_team_name",
    "home_score", "away_score", "home_penalties", "away_penalties",
    "home_xg", "away_xg", "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target",
    "home_corners", "away_corners", "home_fouls", "away_fouls",
    "home_yellow_cards", "away_yellow_cards", "home_red_cards", "away_red_cards",
    "home_possession", "away_possession", "home_passes", "away_passes",
    "referee_name", "venue_city", "sofascore_id",
    # NOTA: as colunas `odds_home/odds_draw/odds_away` NÃO são extraídas, de propósito
    # (decisão do usuário: o modelo ignora completamente odds do catálogo).
]


def _valor(v):
    """Converte tipos do banco para algo gravável em CSV sem perder informação."""
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).isoformat()
    return v


def tentar_sessao_somente_leitura() -> bool:
    """Pede ao Postgres que recuse qualquer escrita nesta sessão. Pode falhar atrás de pooler; não é fatal."""
    try:
        with connection.cursor() as cur:
            cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        return True
    except Exception as erro:  # noqa: BLE001 - só informativo
        print(f"[aviso] não consegui travar a sessão em READ ONLY ({type(erro).__name__}); seguimos só com SELECTs.")
        return False


def extrair_partidas() -> list[dict]:
    """Partidas ENCERRADAS com o formato efetivo da competição/temporada (a temporada tem prioridade sobre a competição)."""
    qs = (
        Match.objects.filter(status="finished")
        .select_related("season", "competition")
        .order_by("date", "id")
    )
    linhas = []
    for m in qs.iterator(chunk_size=2000):
        linha = {c: _valor(getattr(m, c)) for c in COLUNAS_PARTIDA}
        # Formato efetivo: Season.format sobrepõe Competition.format (ver docstring do modelo Season).
        formato = (m.season.format if m.season_id and m.season.format else None) or (m.competition.format if m.competition_id else "")
        linha["season_name"] = m.season.name if m.season_id else ""
        linha["format"] = formato
        linha["competition_country"] = ""  # preenchido abaixo, se existir o campo
        linhas.append(linha)
    return linhas


def extrair_lados_jogadores() -> list[dict]:
    """Soma por (partida, lado) dos campos de PlayerMatchStat que o coletor atual usa."""
    consulta = (
        PlayerMatchStat.objects.filter(match__status="finished")
        .values("match_id", "team")
        .annotate(
            big_chances=Sum("big_chances"), big_chances_scored=Sum("big_chances_scored"),
            saves=Sum("saves"), big_saves=Sum("big_saves"),
        )
    )
    return [
        {
            "match_id": str(r["match_id"]), "side": r["team"],
            "big_chances": r["big_chances"] or 0, "big_chances_scored": r["big_chances_scored"] or 0,
            "saves": r["saves"] or 0, "big_saves": r["big_saves"] or 0,
        }
        for r in consulta.iterator(chunk_size=5000)
    ]


def extrair_gols_por_tempo() -> list[dict]:
    """
    Reproduz EXATAMENTE a regra de `predictions/collector.py::collect_team_stats` para gols por tempo:
    gol/pênalti do próprio lado conta a favor; gol contra (own_goal) do adversário conta a favor;
    o inverso conta contra. 1º tempo = minuto <= 45.
    """
    acumulado: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])  # f1_pro, f1_contra, f2_pro, f2_contra
    eventos = MatchEvent.objects.filter(type__in=["goal", "penalty", "own_goal"], match__status="finished").values_list("match_id", "type", "team", "minute")
    for match_id, tipo, time, minuto in eventos.iterator(chunk_size=5000):
        for lado in ("home", "away"):
            pro = (tipo in ("goal", "penalty") and time == lado) or (tipo == "own_goal" and time != lado)
            contra = (tipo in ("goal", "penalty") and time != lado) or (tipo == "own_goal" and time == lado)
            primeiro_tempo = minuto <= 45
            if pro:
                acumulado[(str(match_id), lado)][0 if primeiro_tempo else 2] += 1
            if contra:
                acumulado[(str(match_id), lado)][1 if primeiro_tempo else 3] += 1
    return [
        {"match_id": mid, "side": lado, "h1_pro": v[0], "h1_contra": v[1], "h2_pro": v[2], "h2_contra": v[3]}
        for (mid, lado), v in acumulado.items()
    ]


def extrair_divergencias_times() -> list[dict]:
    """Lista (sem corrigir) os casos em que o nome em texto da partida difere de Team.name, e times duplicados."""
    saida: list[dict] = []
    for lado in ("home", "away"):
        pares = (
            Match.objects.filter(**{f"{lado}_team__isnull": False}, status="finished")
            .values(f"{lado}_team_id", f"{lado}_team_name", f"{lado}_team__name")
            .annotate(n=Count("id"))
        )
        for p in pares:
            texto, oficial = p[f"{lado}_team_name"], p[f"{lado}_team__name"]
            if texto != oficial:
                saida.append({"tipo": "nome_diferente_da_chave", "team_id": str(p[f"{lado}_team_id"]),
                              "nome_na_partida": texto, "nome_oficial": oficial, "partidas": p["n"]})
    duplicados = Team.objects.values("name").annotate(n=Count("id")).filter(n__gt=1)
    for d in duplicados:
        for t in Team.objects.filter(name=d["name"]).order_by("created_at"):
            usos = Match.objects.filter(home_team=t).count() + Match.objects.filter(away_team=t).count()
            saida.append({"tipo": "time_duplicado", "team_id": str(t.id), "nome_na_partida": t.name,
                          "nome_oficial": t.name, "partidas": usos})
    vazios = Match.objects.filter(status="finished", home_team_name="").count()
    saida.append({"tipo": "partidas_com_nome_vazio", "team_id": "", "nome_na_partida": "", "nome_oficial": "", "partidas": vazios})
    return saida


def gravar_csv(nome: str, linhas: list[dict]) -> None:
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    caminho = PASTA_DADOS / nome
    if not linhas:
        caminho.write_text("", encoding="utf-8")
        return
    with caminho.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"  {nome}: {len(linhas)} linhas")


def main() -> None:
    print("Extração SOMENTE LEITURA do Neon -> arquivos locais")
    somente_leitura = tentar_sessao_somente_leitura()
    partidas = extrair_partidas()
    gravar_csv("partidas.csv", partidas)
    gravar_csv("lados_jogadores.csv", extrair_lados_jogadores())
    gravar_csv("gols_por_tempo.csv", extrair_gols_por_tempo())
    gravar_csv("divergencias_times.csv", extrair_divergencias_times())
    resumo = {
        "extraido_em_utc": datetime.now(timezone.utc).isoformat(),
        "partidas_encerradas": len(partidas),
        "sessao_somente_leitura": somente_leitura,
        "observacao": "Colunas de odds do catálogo NÃO foram extraídas (decisão do usuário).",
    }
    (PASTA_DADOS / "resumo_extracao.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Concluído.", resumo)


if __name__ == "__main__":
    main()
