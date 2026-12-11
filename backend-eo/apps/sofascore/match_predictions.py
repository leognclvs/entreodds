"""Prediction presentation using only this competition/season's earlier games."""
from django.utils import timezone
from apps.predictions.services import gerar_previsao_partida
from apps.predictions.inplay import condition_prediction, serialize_prediction
from .models import ApiCache
from .live_details import fixture_freshness


def prediction_for_match(match):
    base = gerar_previsao_partida(match)
    if base is None:
        return None
    from .live_overlay import match_header
    event = match_header(match)
    if event.get('status', {}).get('type') == 'notstarted':
        from apps.predictions import hibrido      # só o placar exato, atrás da chave PREDICTION_EXACT_SCORE_ENGINE (desligada = v0)
        return {**serialize_prediction(hibrido.aplicar_placar_exato(base, match.competition_id, match.date)), "mode": "prematch"}
    row = ApiCache.objects.filter(cache_key=f"event:{match.sofascore_id}").first() if match.sofascore_id else None
    _, stale, _ = fixture_freshness(match)
    xg = None
    statistics = ApiCache.objects.filter(cache_key=f"event-stats:{match.sofascore_id}").first() if match.sofascore_id else None
    if statistics:
        for period in statistics.payload:
            if period.get("period") == "ALL":
                for group in period.get("groups", []):
                    for metric in group.get("statisticsItems", []):
                        if metric.get("key") == "expectedGoals":
                            from apps.catalog.metrics import number
                            xg = (number(metric.get("homeValue", metric.get("home"))), number(metric.get("awayValue", metric.get("away"))))
    from django.utils.dateparse import parse_datetime
    snapshot = parse_datetime(event['_live_confirmed_at']) if event.get('_live_confirmed_at') else None
    snapshot_now = snapshot.timestamp() if snapshot else row.fetched_at.timestamp() if stale and row else timezone.now().timestamp()
    return condition_prediction(base, event, live_xg=xg, now=snapshot_now, stale=stale)
