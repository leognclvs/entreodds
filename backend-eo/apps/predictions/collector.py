"""
Monta `engine.TeamAggregatedStats` a partir de dados REAIS do catálogo
(`apps.catalog.Match`/`PlayerMatchStat`) — a etapa de coleta que a própria
docstring de `engine.TeamAggregatedStats` deixava como "próxima extensão
natural" (os endpoints de cálculo, até aqui, só aceitavam essas estatísticas
já agregadas por fora). Usado por `views.MatchPredictionView`, que dá o
"botão de previsão" para uma partida real do catálogo, sem o cliente
precisar montar esse payload gigante na mão.
"""

from __future__ import annotations

from apps.catalog import standings as standings_lib
from apps.catalog.models import Match, MatchEvent

from . import engine


def _resultado(gols_pro: int, gols_contra: int) -> str:
    if gols_pro > gols_contra:
        return "W"
    if gols_pro < gols_contra:
        return "L"
    return "D"


def collect_team_stats(matches: list[Match], team_name: str, decay_factor: float = 0.90) -> engine.TeamAggregatedStats:
    """
    `matches`: partidas FINALIZADAS de UM time (`team_name` já jogou em casa
    OU fora em cada uma), ORDENADAS DA MAIS RECENTE PARA A MAIS ANTIGA — a
    ordem importa para `weighted_xg`/`weighted_xga` (decaimento: peso máximo
    no jogo mais recente) e para `recent_form` (mais recente primeiro).

    Os campos que `Match` não guarda em coluna própria (grandes chances,
    defesas do goleiro) vêm de `PlayerMatchStat`, somados por time em cada
    partida via `standings.sum_player_stats_by_match_side` — a mesma função
    que alimenta a tabela de classificação, aqui reaproveitada.
    """
    stats_por_lado = standings_lib.sum_player_stats_by_match_side([m.id for m in matches])

    resultado = engine.TeamAggregatedStats(team_name=team_name, matches_played=len(matches))
    if not matches:
        return resultado

    gols_marcados = gols_sofridos = xg_total = xga_total = 0.0
    finalizacoes = finalizacoes_alvo = 0.0
    escanteios_pro = escanteios_contra = faltas = amarelos = 0.0
    posse_soma = 0.0
    zeros_sofridos = 0
    grandes_chances = grandes_chances_convertidas = 0.0
    defesas_goleiro = defesas_dificeis = 0.0
    passes_total = 0.0
    gols_1o_tempo_pro = gols_1o_tempo_contra = 0.0
    gols_2o_tempo_pro = gols_2o_tempo_contra = 0.0
    forma: list[str] = []
    xg_ponderado = xga_ponderado = 0.0

    ids_partidas = [m.id for m in matches]
    eventos_gol = list(
        MatchEvent.objects.filter(match_id__in=ids_partidas, type__in=["goal", "penalty", "own_goal"])
        .only("match_id", "minute", "team", "type"),
    )
    eventos_por_partida: dict[str, list[MatchEvent]] = {}
    for ev in eventos_gol:
        eventos_por_partida.setdefault(str(ev.match_id), []).append(ev)

    for i, m in enumerate(matches):
        # Pré-condição do parâmetro `matches` (ver docstring): o time já foi
        # filtrado para aparecer de um lado ou de outro em cada partida —
        # então "jogou em casa" é só checar de que lado o nome bate.
        em_casa = m.home_team_name == team_name
        gols_time = m.home_score if em_casa else m.away_score
        gols_adv = m.away_score if em_casa else m.home_score
        xg_time = float((m.home_xg if em_casa else m.away_xg) or 0)
        xg_adv = float((m.away_xg if em_casa else m.home_xg) or 0)

        gols_marcados += gols_time
        gols_sofridos += gols_adv
        xg_total += xg_time
        xga_total += xg_adv
        finalizacoes += float((m.home_shots if em_casa else m.away_shots) or 0)
        finalizacoes_alvo += float((m.home_shots_on_target if em_casa else m.away_shots_on_target) or 0)
        escanteios_pro += float((m.home_corners if em_casa else m.away_corners) or 0)
        escanteios_contra += float((m.away_corners if em_casa else m.home_corners) or 0)
        faltas += float((m.home_fouls if em_casa else m.away_fouls) or 0)
        amarelos += float((m.home_yellow_cards if em_casa else m.away_yellow_cards) or 0)
        posse_soma += float((m.home_possession if em_casa else m.away_possession) or 0)
        passes_total += float((m.home_passes if em_casa else m.away_passes) or 0)
        if gols_adv == 0:
            zeros_sofridos += 1

        lado = "home" if em_casa else "away"
        stats_time = stats_por_lado.get((str(m.id), lado))
        if stats_time:
            grandes_chances += stats_time["big_chances"] or 0
            grandes_chances_convertidas += stats_time["big_chances_scored"] or 0
            defesas_goleiro += stats_time["saves"] or 0
            defesas_dificeis += stats_time["big_saves"] or 0

        # Gols por tempo — a partir de `MatchEvent.minute` (1º tempo: até 45').
        for ev in eventos_por_partida.get(str(m.id), []):
            marcou_time_ou_contra_adversario = (
                (ev.type in ("goal", "penalty") and ev.team == lado)
                or (ev.type == "own_goal" and ev.team != lado)
            )
            marcou_adversario_ou_contra_time = (
                (ev.type in ("goal", "penalty") and ev.team != lado)
                or (ev.type == "own_goal" and ev.team == lado)
            )
            if marcou_time_ou_contra_adversario:
                if ev.minute <= 45:
                    gols_1o_tempo_pro += 1
                else:
                    gols_2o_tempo_pro += 1
            if marcou_adversario_ou_contra_time:
                if ev.minute <= 45:
                    gols_1o_tempo_contra += 1
                else:
                    gols_2o_tempo_contra += 1

        forma.append(_resultado(gols_time, gols_adv))
        peso = decay_factor**i
        xg_ponderado += xg_time * peso
        xga_ponderado += xg_adv * peso

    n = len(matches)
    resultado.goals_scored = gols_marcados
    resultado.goals_conceded = gols_sofridos
    resultado.xg_total = round(xg_total, 2)
    resultado.xga_total = round(xga_total, 2)
    resultado.shots_total = finalizacoes
    resultado.shots_on_target_total = finalizacoes_alvo
    resultado.big_chances_total = grandes_chances
    resultado.big_chances_scored_total = grandes_chances_convertidas
    resultado.big_saves_total = defesas_dificeis
    resultado.gk_saves_total = defesas_goleiro
    resultado.passes_total = passes_total
    resultado.corners_for = escanteios_pro
    resultado.corners_against = escanteios_contra
    resultado.fouls_total = faltas
    resultado.yellow_cards_total = amarelos
    resultado.clean_sheets = zeros_sofridos
    resultado.first_half_goals_scored = gols_1o_tempo_pro
    resultado.first_half_goals_conceded = gols_1o_tempo_contra
    resultado.second_half_goals_scored = gols_2o_tempo_pro
    resultado.second_half_goals_conceded = gols_2o_tempo_contra
    resultado.possession_avg = round(posse_soma / n, 1) if n else 0
    resultado.recent_form = forma[:5]
    resultado.weighted_xg = round(xg_ponderado, 2)
    resultado.weighted_xga = round(xga_ponderado, 2)
    return resultado


def collect_league_averages(matches: list[Match]) -> engine.LeagueAverages:
    """Médias da competição/temporada (total dos DOIS times por partida) — usadas como linha de base para normalizar a força de cada time."""
    finalizadas = [m for m in matches if m.home_score is not None and m.away_score is not None]
    if not finalizadas:
        return engine.LeagueAverages()

    n = len(finalizadas)
    gols = sum(m.home_score + m.away_score for m in finalizadas)
    xg = sum(float(m.home_xg or 0) + float(m.away_xg or 0) for m in finalizadas)
    finalizacoes = sum(float(m.home_shots or 0) + float(m.away_shots or 0) for m in finalizadas)

    return engine.LeagueAverages(
        goals_per_game=round(gols / n, 2) or 2.7,
        xg_per_game=round(xg / n, 2) or 2.7,
        shots_per_game=round(finalizacoes / n, 2) or 24.0,
    )
