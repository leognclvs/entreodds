"""
Serviços do app `predictions` — hoje só `gerar_previsao_partida`, extraída
de `views.MatchPredictionView` para poder ser reaproveitada por outro app
sem duplicar o pipeline de coleta+motor (ver `apps.boloes.services.
pull_matches_into_bolao`, que usa isto para gerar as odds de uma partida
puxada para dentro de um bolão).
"""

from dataclasses import dataclass

from apps.catalog.models import Match

from . import collector, engine
from .models import PredictionSettings

#: Mínimo de partidas encerradas anteriores, de cada time, para a coleta não
#: virar "quase só zero" (o motor até lida com isso — ver `_safe_div`/`_clamp`
#: em `engine.py` — mas o resultado fica sem sentido estatístico com uma
#: amostra tão pequena).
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


def gerar_previsao_partida(match: Match) -> PrevisaoPartida | None:
    """
    Roda o pipeline completo do motor (`engine.py`) para uma partida REAL do
    catálogo: coleta o histórico de partidas finalizadas de cada time ANTES
    desta (na mesma competição/temporada, quando a partida tiver uma — ver
    `collector.py`) e devolve todos os mercados/probabilidades. `None`
    quando o histórico é insuficiente (ver `MINIMO_PARTIDAS`).
    """
    anteriores_qs = Match.objects.filter(status="finished", date__lt=match.date)
    if match.competition_id:
        anteriores_qs = anteriores_qs.filter(competition_id=match.competition_id)
    if match.season_id:
        anteriores_qs = anteriores_qs.filter(season_id=match.season_id)
    todas = list(anteriores_qs.order_by("-date"))

    partidas_casa = [m for m in todas if match.home_team_name in (m.home_team_name, m.away_team_name)]
    partidas_fora = [m for m in todas if match.away_team_name in (m.home_team_name, m.away_team_name)]
    # Contexto de mando: só os jogos EM CASA do mandante / só os jogos FORA
    # do visitante — cai para o histórico geral do time se ele não tiver
    # jogos suficientes nesse recorte específico ainda.
    partidas_casa_mandante = [m for m in partidas_casa if m.home_team_name == match.home_team_name] or partidas_casa
    partidas_fora_visitante = [m for m in partidas_fora if m.away_team_name == match.away_team_name] or partidas_fora

    if len(partidas_casa) < MINIMO_PARTIDAS or len(partidas_fora) < MINIMO_PARTIDAS:
        return None

    home_stats = collector.collect_team_stats(partidas_casa, match.home_team_name)
    away_stats = collector.collect_team_stats(partidas_fora, match.away_team_name)
    home_context = collector.collect_team_stats(partidas_casa_mandante, match.home_team_name)
    away_context = collector.collect_team_stats(partidas_fora_visitante, match.away_team_name)
    league_avg = collector.collect_league_averages(todas)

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
    markets = engine.generate_all_markets(
        score_matrix, home_strength, away_strength, match.home_team_name, match.away_team_name,
    )

    return PrevisaoPartida(
        home_team=match.home_team_name,
        away_team=match.away_team_name,
        matches_used={"home": len(partidas_casa), "away": len(partidas_fora)},
        lambda_home=lambda_home,
        lambda_away=lambda_away,
        home_strength=home_strength,
        away_strength=away_strength,
        markets=markets,
    )
