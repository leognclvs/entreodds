"""
Roda o motor de previsão (`apps.predictions.engine`) pra uma partida do
Sofascore — equivalente de `apps.predictions.services.gerar_previsao_partida`,
mas coletando o histórico via `apps.sofascore.collector` em vez do catálogo
próprio (sem partida real gravada, não tem `Match` pra consultar).
"""

from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

from apps.predictions import engine
from apps.predictions.models import PredictionSettings

from . import collector
from .models import ApiCache

#: Mínimo de partidas encerradas anteriores, de cada time, pra coleta não
#: virar "quase só zero" (mesmo critério do motor baseado em catálogo).
MINIMO_PARTIDAS = 2


@dataclass
class PrevisaoPartida:
    home_team: str
    away_team: str
    matches_used: dict
    lambda_home: float
    lambda_away: float
    home_strength: engine.TeamStrength
    away_strength: engine.TeamStrength
    markets: list[engine.MarketPrediction]


def gerar_previsao_sofascore(event: dict) -> PrevisaoPartida | None:
    """Com cache curto: a previsão só muda quando uma partida nova termina, e o cálculo é caro (consultas ao banco remoto)."""
    home_id, away_id = (event.get("homeTeam") or {}).get("id"), (event.get("awayTeam") or {}).get("id")
    ttl = getattr(settings, "PREDICTION_CACHE_SECONDS", 0)
    key = f"previsao:{home_id}:{away_id}"
    if ttl and home_id and away_id:
        hit = cache.get(key, "ausente")
        if hit != "ausente":
            return hit
    resultado = _calcular_previsao(event)
    if ttl and home_id and away_id:
        cache.set(key, resultado, ttl)
    return resultado


def _calcular_previsao(event: dict) -> PrevisaoPartida | None:
    home = event.get("homeTeam") or {}
    away = event.get("awayTeam") or {}
    home_id, away_id = home.get("id"), away.get("id")
    home_name, away_name = home.get("name") or "", away.get("name") or ""
    if not home_id or not away_id:
        return None

    eventos_casa = collector.fetch_recent_finished_events(home_id)
    eventos_fora = collector.fetch_recent_finished_events(away_id)
    if len(eventos_casa) < MINIMO_PARTIDAS or len(eventos_fora) < MINIMO_PARTIDAS:
        return None

    # Contexto de mando: só os jogos EM CASA do mandante / só os jogos FORA
    # do visitante — cai pro histórico geral se não houver amostra suficiente
    # nesse recorte específico.
    eventos_casa_mandante = [e for e in eventos_casa if (e.get("homeTeam") or {}).get("id") == home_id] or eventos_casa
    eventos_fora_visitante = [e for e in eventos_fora if (e.get("awayTeam") or {}).get("id") == away_id] or eventos_fora

    # Estatísticas de todas as partidas da amostra em UMA consulta (antes: uma por partida, repetida 4 vezes).
    chaves = {f"event-stats:{e['id']}" for e in eventos_casa + eventos_fora if e.get("id")}
    stats_cache = dict(ApiCache.objects.filter(cache_key__in=chaves).values_list("cache_key", "payload"))

    home_stats = collector.collect_team_stats(eventos_casa, home_id, home_name, stats_cache=stats_cache)
    away_stats = collector.collect_team_stats(eventos_fora, away_id, away_name, stats_cache=stats_cache)
    home_context = collector.collect_team_stats(eventos_casa_mandante, home_id, home_name, stats_cache=stats_cache)
    away_context = collector.collect_team_stats(eventos_fora_visitante, away_id, away_name, stats_cache=stats_cache)
    league_avg = collector.collect_league_averages(eventos_casa + eventos_fora)

    settings_atual = PredictionSettings.carregar()
    settings_motor = engine.PredictionSettingsData(
        weight_xg=settings_atual.weight_xg,
        weight_goals=settings_atual.weight_goals,
        weight_recent_form=settings_atual.weight_recent_form,
        weight_home_advantage=settings_atual.weight_home_advantage,
        weight_head_to_head=settings_atual.weight_head_to_head,
        weight_defense=settings_atual.weight_defense,
        weight_possession=settings_atual.weight_possession,
        weight_shots=settings_atual.weight_shots,
        decay_factor=float(settings_atual.decay_factor),
        home_advantage_factor=float(settings_atual.home_advantage_factor),
    )

    home_strength = engine.calculate_team_strength(home_stats, home_context, league_avg, settings_motor)
    away_strength = engine.calculate_team_strength(away_stats, away_context, league_avg, settings_motor)
    lambda_home, lambda_away = engine.calculate_lambdas(
        home_strength, away_strength, league_avg, settings_motor.home_advantage_factor,
    )
    score_matrix = engine.build_score_matrix(lambda_home, lambda_away)
    markets = engine.generate_all_markets(score_matrix, home_strength, away_strength, home_name, away_name)

    return PrevisaoPartida(
        home_team=home_name,
        away_team=away_name,
        matches_used={"home": len(eventos_casa), "away": len(eventos_fora)},
        lambda_home=lambda_home,
        lambda_away=lambda_away,
        home_strength=home_strength,
        away_strength=away_strength,
        markets=markets,
    )
