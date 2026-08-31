"""
Transformações de visualização plugáveis no Construtor de Consultas —
tradução de `src/services/analyticsVisualizations.ts`. Operam sobre as
mesmas `rows` (lista de dicts) que `dataset.py` já filtrou.
"""

from __future__ import annotations

from apps.catalog.models import MatchEvent

from .dataset import GroupedMetricRow, MetricField, group_key_of

MAX_PIVOT_AXIS = 20
MAX_HEATMAP_ROUNDS = 20


def compute_histogram(rows: list[dict], field: MetricField, bins: int = 10) -> list[dict]:
    valores = sorted(v for r in rows if (v := field.get(r)) is not None)
    if not valores:
        return []
    minimo, maximo = valores[0], valores[-1]
    if minimo == maximo:
        return [{"label": f"{minimo:.2f}", "value": len(valores), "range_start": minimo, "range_end": maximo}]

    largura = (maximo - minimo) / bins
    baldes = [0] * bins
    for v in valores:
        idx = min(bins - 1, int((v - minimo) / largura))
        baldes[idx] += 1

    return [
        {
            "label": f"{minimo + i * largura:.2f}–{minimo + (i + 1) * largura:.2f}",
            "value": baldes[i],
            "range_start": minimo + i * largura,
            "range_end": minimo + (i + 1) * largura,
        }
        for i in range(bins)
    ]


def compute_box_plot_data(grouped: list[GroupedMetricRow]) -> list[dict]:
    return [
        {
            "group": row.group,
            "min": row.stats.min,
            "q1": row.stats.p25,
            "median": row.stats.median,
            "q3": row.stats.p75,
            "max": row.stats.max,
            "count": row.stats.count,
        }
        for row in grouped
    ]


def compute_scatter_data(rows: list[dict], x_field: MetricField, y_field: MetricField) -> list[dict]:
    pontos = []
    for r in rows:
        x, y = x_field.get(r), y_field.get(r)
        if x is None or y is None:
            continue
        pontos.append({
            "x": x, "y": y,
            "label": f"{r.get('home_team_name')} {r.get('home_score')}-{r.get('away_score')} {r.get('away_team_name')}",
        })
    return pontos


def compute_pivot_table(rows: list[dict], row_dimension: str, col_dimension: str, field: MetricField) -> dict:
    somas: dict[tuple[str, str], float] = {}
    contagens: dict[tuple[str, str], int] = {}
    totais_linha: dict[str, int] = {}
    totais_coluna: dict[str, int] = {}

    for r in rows:
        rk, ck = group_key_of(row_dimension, r), group_key_of(col_dimension, r)
        valor = field.get(r)
        if rk is None or ck is None:
            continue
        totais_linha[rk] = totais_linha.get(rk, 0) + 1
        totais_coluna[ck] = totais_coluna.get(ck, 0) + 1
        if valor is None:
            continue
        chave = (rk, ck)
        somas[chave] = somas.get(chave, 0) + valor
        contagens[chave] = contagens.get(chave, 0) + 1

    linhas = sorted(totais_linha, key=lambda k: totais_linha[k], reverse=True)[:MAX_PIVOT_AXIS]
    colunas = sorted(totais_coluna, key=lambda k: totais_coluna[k], reverse=True)[:MAX_PIVOT_AXIS]

    celulas = []
    counts = []
    for rk in linhas:
        linha_valores, linha_counts = [], []
        for ck in colunas:
            chave = (rk, ck)
            n = contagens.get(chave, 0)
            linha_valores.append((somas[chave] / n) if n else None)
            linha_counts.append(n)
        celulas.append(linha_valores)
        counts.append(linha_counts)

    return {"rows": linhas, "columns": colunas, "cells": celulas, "counts": counts}


def compute_goals_heatmap_by_matchday_and_minute(rows: list[dict]) -> dict:
    from .overview import MINUTE_BUCKETS, _minute_bucket

    match_ids = [r["id"] for r in rows]
    matchday_by_id = {r["id"]: r.get("matchday") or 0 for r in rows}
    rodadas = sorted({d for d in matchday_by_id.values()})[:MAX_HEATMAP_ROUNDS]
    rodadas_set = set(rodadas)

    celulas: dict[int, dict[str, int]] = {r: {b: 0 for b in MINUTE_BUCKETS} for r in rodadas}
    max_valor = 0

    eventos = MatchEvent.objects.filter(match_id__in=match_ids, type__in=["goal", "own_goal"]).values("match_id", "minute", "type")
    for e in eventos:
        if e["type"] != "goal":
            continue
        rodada = matchday_by_id.get(e["match_id"])
        if rodada not in rodadas_set:
            continue
        balde = _minute_bucket(e["minute"])
        celulas[rodada][balde] += 1
        max_valor = max(max_valor, celulas[rodada][balde])

    return {
        "rounds": rodadas,
        "buckets": MINUTE_BUCKETS,
        "cells": {str(r): celulas[r] for r in rodadas},
        "max_value": max_valor,
    }
