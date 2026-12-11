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

import os

from apps.catalog import standings as standings_lib
from apps.catalog.models import Match, MatchEvent

from . import engine


def _resultado(gols_pro: int, gols_contra: int) -> str:
    if gols_pro > gols_contra:
        return "W"
    if gols_pro < gols_contra:
        return "L"
    return "D"


def _collect_team_stats_v0(matches: list[Match], team_name: str, decay_factor: float = 0.90) -> engine.TeamAggregatedStats:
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


def _collect_league_averages_v0(matches: list[Match]) -> engine.LeagueAverages:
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


# ═══════════════════════════════════════════════════════════════════════════
# Regra "v0c-xg" — dado ausente NÃO vira zero (chave reversível, DESLIGADA por padrão)
# ═══════════════════════════════════════════════════════════════════════════
#
# `Match` guarda estatística ausente como 0 (coluna com padrão 0), e o `or 0` acima soma esse 0 como se fosse um valor real. Em competições sem xG
# (cerca de 30% dos jogos recentes) isso faz o xG do time parecer ~0 contra uma média da liga também ~0, e o motor erra a escala dos gols
# esperados. A regra abaixo é a do estudo (`experimentos/xg_regra.py` + `v0c.py` B1) estendida às demais estatísticas pela regra do Studio
# (docs/CALCULOS.md 9.10). Só vale quando `PREDICTION_STATS_MISSING_RULE=v0c-xg`. Sem a variável (padrão) o resultado é IDÊNTICO ao do v0 de
# sempre: as funções públicas devolvem o que as funções `_v0` (corpo original, intacto) calculam e só então, se a chave estiver ligada, a regra
# sobrescreve os campos que ela corrige. Só leitura/cálculo: nada é gravado e não há migração.
#
# Quando uma estatística de um jogo é "ausente" (lida como 0 só por causa do preenchimento):
#   xG            0 nos DOIS lados (regra do `xg_regra.py`; vale com ou sem as outras estatísticas, pois um jogo pode ter chutes e não ter xG)
#   chutes, chutes no alvo, escanteios, faltas, passes, posse   soma dos dois lados = 0
#   amarelos      jogo COMPLETO (tem chutes e posse): 0×0 é zero de verdade (a fonte omite a chave quando é zero; validado no Studio);
#                 jogo PARCIAL ou SEM estatísticas: 0×0 é ausente (não preenche zero)
# Um jogo é "completo" se tem posse e chutes (as chaves centrais do Studio, `studio/zeros.py`); "parcial" se só tem uma delas; "sem" se nenhuma.
# Ausente "fica vazio": o jogo sai da média daquela estatística (a média é só sobre os jogos com o dado) e do xG ponderado (o peso do
# decaimento só conta os jogos com xG). Se o recorte do time (ou a liga) tem MENOS DE 3 jogos com xG (`MIN_JOGOS_XG`), ou nenhum com chutes ou posse, o componente é desligado no motor e seu
# peso é redistribuído entre os demais componentes de ataque, na proporção deles (a soma volta a 1), como no `v0c.forca` (B1). Sem nenhum jogo com
# o dado, escanteios, faltas, passes, amarelos e chutes no alvo ficam 0, como hoje (sem dado não há o que estimar).

REGRA_ENV = "PREDICTION_STATS_MISSING_RULE"
REGRA_VALOR = "v0c-xg"
#: Mínimo de jogos COM xG no recorte (time ou liga) para o componente de xG valer; abaixo disso peso 0 e os demais pesos de ataque são renormalizados.
MIN_JOGOS_XG = 3


def regra_ausente_ativa() -> bool:
    """Lida a cada chamada (sem reiniciar o servidor se a variável de ambiente do processo mudar). Qualquer valor diferente de `v0c-xg` = desligada."""
    return os.environ.get(REGRA_ENV, "").strip().lower() == REGRA_VALOR


def _n(v) -> float:
    return float(v or 0)


def _jogo_valido(m: Match) -> dict[str, bool]:
    """Para cada estatística, o jogo tem o dado (True) ou ele é ausente (False). Ver o bloco de comentário acima."""
    chutes = _n(m.home_shots) + _n(m.away_shots) > 0
    posse = _n(m.home_possession) + _n(m.away_possession) > 0
    completo = chutes and posse
    return {
        "xg": _n(m.home_xg) + _n(m.away_xg) > 0,
        "shots": chutes,
        "sot": _n(m.home_shots_on_target) + _n(m.away_shots_on_target) > 0,
        "possession": posse,
        "corners": _n(m.home_corners) + _n(m.away_corners) > 0,
        "fouls": _n(m.home_fouls) + _n(m.away_fouls) > 0,
        "passes": _n(m.home_passes) + _n(m.away_passes) > 0,
        "yellow": completo or (_n(m.home_yellow_cards) + _n(m.away_yellow_cards) > 0),
    }


def _aplicar_regra_time(resultado: engine.TeamAggregatedStats, matches: list[Match], team_name: str, decay_factor: float) -> engine.TeamAggregatedStats:
    n = len(matches)
    if not n:
        return resultado
    soma = {k: 0.0 for k in ("xg", "xga", "shots", "sot", "corners_pro", "corners_contra", "fouls", "yellow", "possession", "passes")}
    cont = {k: 0 for k in ("xg", "shots", "sot", "corners", "fouls", "passes", "yellow", "possession")}
    wxg = wxga = wpeso_xg = 0.0
    for i, m in enumerate(matches):
        lado, adv = ("home", "away") if m.home_team_name == team_name else ("away", "home")
        v = _jogo_valido(m)
        peso = decay_factor**i
        if v["xg"]:
            soma["xg"] += _n(getattr(m, f"{lado}_xg"))
            soma["xga"] += _n(getattr(m, f"{adv}_xg"))
            wxg += _n(getattr(m, f"{lado}_xg")) * peso
            wxga += _n(getattr(m, f"{adv}_xg")) * peso
            wpeso_xg += peso
            cont["xg"] += 1
        if v["shots"]:
            soma["shots"] += _n(getattr(m, f"{lado}_shots"))
            cont["shots"] += 1
        if v["sot"]:
            soma["sot"] += _n(getattr(m, f"{lado}_shots_on_target"))
            cont["sot"] += 1
        if v["corners"]:
            soma["corners_pro"] += _n(getattr(m, f"{lado}_corners"))
            soma["corners_contra"] += _n(getattr(m, f"{adv}_corners"))
            cont["corners"] += 1
        if v["fouls"]:
            soma["fouls"] += _n(getattr(m, f"{lado}_fouls"))
            cont["fouls"] += 1
        if v["passes"]:
            soma["passes"] += _n(getattr(m, f"{lado}_passes"))
            cont["passes"] += 1
        if v["yellow"]:
            soma["yellow"] += _n(getattr(m, f"{lado}_yellow_cards"))
            cont["yellow"] += 1
        if v["possession"]:
            soma["possession"] += _n(getattr(m, f"{lado}_possession"))
            cont["possession"] += 1

    def total(chave_soma: str, chave_cont: str) -> float:
        # O motor faz total / matches_played; entregar (média dos jogos com dado) × matches_played faz o motor enxergar exatamente a média dos
        # jogos que TÊM o dado, sem mudar uma linha da divisão dele.
        return soma[chave_soma] / cont[chave_cont] * n if cont[chave_cont] else 0.0

    peso_total = sum(decay_factor**i for i in range(n)) or 1
    resultado.xg_total = round(total("xg", "xg"), 2)
    resultado.xga_total = round(total("xga", "xg"), 2)
    resultado.weighted_xg = round(wxg / wpeso_xg * peso_total, 2) if wpeso_xg else 0.0
    resultado.weighted_xga = round(wxga / wpeso_xg * peso_total, 2) if wpeso_xg else 0.0
    resultado.shots_total = total("shots", "shots")
    resultado.shots_on_target_total = total("sot", "sot")
    resultado.corners_for = total("corners_pro", "corners")
    resultado.corners_against = total("corners_contra", "corners")
    resultado.fouls_total = total("fouls", "fouls")
    resultado.yellow_cards_total = total("yellow", "yellow")
    resultado.passes_total = total("passes", "passes")
    resultado.possession_avg = round(soma["possession"] / cont["possession"], 1) if cont["possession"] else 0
    resultado.xg_available = cont["xg"] >= MIN_JOGOS_XG
    resultado.shots_available = cont["shots"] > 0
    resultado.possession_available = cont["possession"] > 0
    return resultado


def collect_team_stats(matches: list[Match], team_name: str, decay_factor: float = 0.90) -> engine.TeamAggregatedStats:
    """Ver `_collect_team_stats_v0` (docstring completa). Com `PREDICTION_STATS_MISSING_RULE=v0c-xg`, estatística ausente não vira zero."""
    resultado = _collect_team_stats_v0(matches, team_name, decay_factor)
    if regra_ausente_ativa():
        resultado = _aplicar_regra_time(resultado, matches, team_name, decay_factor)
    return resultado


def collect_league_averages(matches: list[Match]) -> engine.LeagueAverages:
    """Ver `_collect_league_averages_v0`. Com a regra ligada, xG e finalizações da liga só contam os jogos que têm o dado."""
    resultado = _collect_league_averages_v0(matches)
    if not regra_ausente_ativa():
        return resultado
    finalizadas = [m for m in matches if m.home_score is not None and m.away_score is not None]
    com_xg = [m for m in finalizadas if _jogo_valido(m)["xg"]]
    com_chutes = [m for m in finalizadas if _jogo_valido(m)["shots"]]
    if com_xg:
        resultado.xg_per_game = round(sum(_n(m.home_xg) + _n(m.away_xg) for m in com_xg) / len(com_xg), 2) or 2.7
    resultado.xg_available = len(com_xg) >= MIN_JOGOS_XG
    if com_chutes:
        resultado.shots_per_game = round(sum(_n(m.home_shots) + _n(m.away_shots) for m in com_chutes) / len(com_chutes), 2) or 24.0
    resultado.shots_available = bool(com_chutes)
    return resultado
