"""Regra de dado ausente das métricas de CONTAGEM no Studio (docs/CALCULOS.md, seção 9.0 e 9.10).

A fonte (Sofascore) às vezes OMITE a chave de uma contagem quando o valor é zero e às vezes grava 0. Dentro de um jogo que TEM estatísticas
coletadas, a chave ausente de uma contagem validada vale 0; fora desse caso (jogo sem nenhuma estatística, taxa, nota, modelo como xG) continua
"sem dado" e fica fora da média. Só entram aqui as métricas cuja ausência foi VALIDADA contra uma fonte independente (diagnóstico de 25/11/2026,
Série A 2026 e banco inteiro); as demais seguem como estavam. Vale para o jogo completo; períodos (1º e 2º tempo) não são preenchidos.
"""
from apps.catalog.metrics import metric, periods

# Times (estatísticas do jogo, período ALL).
#  - Validadas contra MatchEvent (Série A 2026: chave ausente = 0 eventos em 100% dos casos): cartões.
#  - Validadas contra a soma dos jogadores do mesmo time (chave ausente = soma 0 em 100% dos casos): demais.
TEAM_ZERO_KEYS = frozenset({
    'yellowCards', 'redCards',
    'offsides', 'hitWoodwork', 'bigChanceCreated', 'bigChanceMissed', 'errorsLeadToShot', 'errorsLeadToGoal',
    'goalkeeperSaves', 'punches', 'highClaims', 'penaltySaves',
})
# Jogadores (JSON `extra_stats`, só em linha com estatísticas: tem `minutesPlayed` e minutos > 0).
#  - gols e gols contra: validados contra MatchEvent e contra o placar (Σ gols + gols contra do rival = placar, 100%).
#  - demais: o total do time bate com a soma dos jogadores, tratando a ausência como 0, em 97% a 100% dos lados-jogo comparáveis.
PLAYER_ZERO_KEYS = frozenset({
    'goals', 'ownGoals',
    'fouls', 'totalOffside', 'hitWoodwork', 'saves', 'totalTackle', 'interceptionWon', 'totalClearance', 'ballRecovery', 'dispossessed',
    'totalPass', 'accuratePass', 'accurateCross', 'accurateLongBalls', 'blockedScoringAttempt',
})
_NOT_COLLECTED_GROUPS = {'Estatísticas publicadas', 'Placar do período'}     # blocos montados a partir de CSV/placar, não da coleta de estatísticas
# Chaves centrais: um bloco de estatísticas só conta como COMPLETO se trouxer posse e finalizações, com valor nos dois lados. Nenhuma das duas é
# contagem que a fonte omita por ser zero; a falta delas indica bloco parcial. Jogo parcial NÃO preenche zero (CALCULOS 9.10.9).
CENTRAL_KEYS = ('ballPossession', 'totalShotsOnGoal')


def absent_rule(key, kind):
    """'zero' = ausente em jogo com estatísticas conta 0; 'sem_dado' = ausente fica de fora (taxa, nota, modelo, ou não validada)."""
    keys = PLAYER_ZERO_KEYS if kind == 'players' else TEAM_ZERO_KEYS
    return 'zero' if key in keys else 'sem_dado'


def stats_status(match, stats_cache=None):
    """'completo' (bloco coletado com as chaves centrais nos dois lados), 'parcial' (bloco coletado sem alguma delas) ou 'sem' (nenhuma estatística coletada)."""
    items = [i for p in periods(match, stats_cache) if p['period'] == 'ALL' for g in p['groups'] if g['name'] not in _NOT_COLLECTED_GROUPS for i in g['items']]
    if not items:
        return 'sem'
    present = {i['key'] for i in items if i['home_value'] is not None and i['away_value'] is not None}
    return 'completo' if all(k in present for k in CENTRAL_KEYS) else 'parcial'


def has_collected_stats(match, stats_cache=None):
    """O jogo tem estatísticas COMPLETAS coletadas: só nele a contagem validada ausente vale 0. Parcial e sem estatísticas ficam como antes."""
    return stats_status(match, stats_cache) == 'completo'


def fill_team(match, metrics, stats_cache=None):
    """Acrescenta valor 0 às contagens validadas ausentes de um jogo que tem estatísticas."""
    missing = TEAM_ZERO_KEYS - {m['key'] for m in metrics}
    if not missing or not has_collected_stats(match, stats_cache):
        return metrics
    return metrics + [metric(key, 0) for key in sorted(missing)]


def fill_player(row, metrics, minutes):
    """Idem para a linha de um jogador: só com estatísticas (`minutesPlayed` no JSON) e minutos > 0."""
    if minutes <= 0 or 'minutesPlayed' not in (row.extra_stats or {}):
        return metrics
    missing = PLAYER_ZERO_KEYS - {m['key'] for m in metrics}
    return metrics + [metric(key, 0) for key in sorted(missing)] if missing else metrics
