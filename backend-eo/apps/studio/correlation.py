"""Relação entre duas métricas: Pearson, Spearman, IC95% de Fisher, reta de ajuste e pontos do gráfico de dispersão (docs/CALCULOS.md, 9.3 e 9.12).

Somente leitura. Reaproveita o caminho do Comparador (`observations`, regra de dado ausente corrigida, apelido `totalShots`) e, no modo "Entre times",
a carga em lote da comparação com a liga. Dado ausente em X ou Y tira o jogo do par (nunca vira zero); contagem validada ausente em jogo com estatísticas
já chega como 0 (regra de 9.10). p-valor não é calculado/mostrado. Não há matriz de todos os pares.
"""
from rest_framework import serializers

from apps.catalog import models as c
from apps.catalog.metrics import label as metric_label, number
from . import comparison as cmp
from . import stats as st
from .analysis import AnalysisInput, canonical_metric, observations
from .highlights import _table

MIN_PAIRS = 10           # abaixo disso: só o gráfico
LOW_PRECISION = 30       # abaixo disso: aviso "baixa precisão"
DIVERGENCE = 0.20        # |Pearson − Spearman| acima disso: aviso de valores extremos
DERIVED = {'points': 'Pontos no jogo', 'goal_diff': 'Saldo de gols'}      # só times; calculadas do placar
# Pares em que uma métrica é (quase) função da outra: a correlação alta é aritmética, não descoberta.
MECHANICAL = [{'goals_for', 'goal_diff'}, {'goals_against', 'goal_diff'}, {'points', 'goal_diff'}, {'points', 'goals_for'}, {'points', 'goals_against'},
              {'expectedGoals', 'goals_for'}, {'expectedGoals', 'goals_against'}, {'expectedGoals', 'goals'}]
NOTES = [
    'Correlação não é causa. Times fortes tendem a ter mais posse e mais gols; o placar durante o jogo também altera a posse. Use como pista para investigar, não como explicação.',
    'Quanto mais pares de métricas você testa, mais fácil é achar uma relação por acaso.',
]
GAME_NOTE = 'No modo "Jogo a jogo", jogos seguidos de um mesmo time não são independentes (forma, lesões, calendário); o intervalo de confiança tende a ser otimista.'
MECHANICAL_NOTE = 'Relação mecânica: esta métrica é calculada a partir da outra (por exemplo, o saldo é gols marcados menos sofridos), então uma correlação alta é esperada e não revela nada novo.'


class CorrelationInput(AnalysisInput):
    x_metric = serializers.CharField(max_length=80)
    y_metric = serializers.CharField(max_length=80)
    mode = serializers.ChoiceField(choices=['game', 'teams'], default='game')

    def validate(self, attrs):
        attrs = super().validate(attrs)
        kind = attrs.get('kind', 'teams')
        if kind == 'competitions':
            raise serializers.ValidationError('A relação entre métricas está disponível para times e jogadores.')
        if kind == 'players' and attrs['mode'] == 'teams':
            raise serializers.ValidationError('O modo "Entre times" existe só para times.')
        if attrs['mode'] == 'teams' and not attrs.get('competition'):
            raise serializers.ValidationError({'competition': 'Escolha o campeonato para comparar os times entre si.'})
        for field in ('x_metric', 'y_metric'):
            attrs[field] = canonical_metric(attrs[field], kind)
            if attrs[field] in DERIVED and kind != 'teams':
                raise serializers.ValidationError({field: 'Pontos e saldo de gols existem só para times.'})
        if attrs['x_metric'] == attrs['y_metric']:
            raise serializers.ValidationError('Escolha duas métricas diferentes.')
        return attrs


def _name(key):
    return DERIVED.get(key) or metric_label(key)


def _is_mechanical(x, y):
    return {x, y} in MECHANICAL


def _stats(xs, ys):
    """Coeficientes e reta de um conjunto de pares. Abaixo de 10 pares não calcula; série constante devolve "—" com a razão."""
    n = len(xs)
    out = {'n': n, 'status': 'ok', 'reason': None, 'pearson': None, 'spearman': None, 'pearson_ci': None, 'spearman_ci': None,
           'low_precision': False, 'divergence': False, 'line': None}
    if n < MIN_PAIRS:
        out.update(status='poucos_pares', reason=f'Com menos de {MIN_PAIRS} pares a correlação não é calculada; o gráfico mostra os pontos.')
        return out
    r = st.pearson(xs, ys)
    if r is None:
        const = 'X' if st.pearson(xs, xs) is None else 'Y'
        out.update(status='constante', reason=f'A métrica {const} não varia neste recorte (todos os valores iguais): não há correlação a medir.')
        return out
    rho = st.spearman(xs, ys)
    line = st.fit_line(xs, ys)
    out.update(pearson=round(r, 4), spearman=None if rho is None else round(rho, 4), low_precision=n < LOW_PRECISION,
               line={'a': round(line[0], 6), 'b': round(line[1], 6), 'x0': min(xs), 'x1': max(xs)})
    ci = st.fisher_ci(r, n)
    out['pearson_ci'] = [round(v, 4) for v in ci] if ci else None
    if rho is not None:
        ci = st.fisher_ci(rho, n, spearman_se=True)
        out['spearman_ci'] = [round(v, 4) for v in ci] if ci else None
        out['divergence'] = abs(r - rho) > DIVERGENCE
    return out


def _game_extras(obj, game, metrics, kind):
    """Pontos e saldo do jogo para o time `obj` (só placar do jogo completo)."""
    if kind != 'teams':
        return metrics
    home = game.home_team_id == obj.pk
    gf, ga = (game.home_score, game.away_score) if home else (game.away_score, game.home_score)
    return metrics + [{'key': 'points', 'value': 3 if gf > ga else 1 if gf == ga else 0}, {'key': 'goal_diff', 'value': gf - ga}]


def _by_game(params):
    x_key, y_key, kind = params['x_metric'], params['y_metric'], params['kind']
    profiles, until = [], []
    for identifier in params['entities']:
        scope = params.get('entity_scopes', {}).get(identifier, {})
        obj, observed = observations({**params, **scope}, identifier)
        points, x_games = [], 0
        y_games = 0
        for game, metrics in observed:
            metrics = _game_extras(obj, game, metrics, kind)
            values = {m['key']: number(m['value']) for m in metrics}
            x, y = values.get(x_key), values.get(y_key)
            x_games += x is not None
            y_games += y is not None
            if x is not None and y is not None:
                points.append({'label': f'{game.date:%d/%m} · {game.home_team_name} x {game.away_team_name}', 'x': x, 'y': y})
        if observed:
            until.append(max(g.date for g, _ in observed).isoformat())
        profiles.append({'id': str(obj.pk), 'name': obj.name, 'context': scope.get('label', ''), 'games': len(observed), 'x_games': x_games, 'y_games': y_games,
                         'pairs': len(points), 'discarded': len(observed) - len(points), 'points': points,
                         **_stats([p['x'] for p in points], [p['y'] for p in points])})
    return profiles, (max(until) if until else None)


def _between_teams(params, memo):
    x_key, y_key = params['x_metric'], params['y_metric']
    uq = cmp.universe_params({**params, 'min_minutes': 0, 'venue': params.get('venue') or 'all'}, 'teams')
    entities = cmp._universe(uq, 'teams', memo)['entities']
    derived = {}
    until = None
    if x_key in DERIVED or y_key in DERIVED:
        table, until = _table(uq)
        derived = {tid: {'points': (t['home'][1] + t['away'][1]) / t['games'], 'goal_diff': (t['gf'] - t['ga']) / t['games'], 'n': t['games']}
                   for tid, t in table.items() if t['games']}
    names = {str(k): v for k, v in c.Team.objects.filter(pk__in=list(entities)).values_list('pk', 'name')}
    chosen = {str(i) for i in params['entities']}

    def mean_of(tid, key):
        if key in DERIVED:
            d = derived.get(tid)
            return d[key] if d and d['n'] >= cmp.MIN_GAMES['teams'] else None
        kd = entities[tid]['keys'].get(key)
        return kd[1] if kd and kd[0] >= cmp.MIN_GAMES['teams'] else None

    points = []
    for tid in entities:
        x, y = mean_of(tid, x_key), mean_of(tid, y_key)
        if x is not None and y is not None:
            points.append({'id': tid, 'label': names.get(tid, ''), 'x': round(x, 6), 'y': round(y, 6), 'selected': tid in chosen})
    points.sort(key=lambda p: p['label'].casefold())
    return {'teams': len(entities), 'pairs': len(points), 'discarded': len(entities) - len(points), 'points': points,
            **_stats([p['x'] for p in points], [p['y'] for p in points])}, until or cmp._stamp(uq, memo)[1]


def correlate(params, memo=None):
    memo = {} if memo is None else memo
    mode = params['mode']
    if mode == 'game':
        profiles, until = _by_game(params)
        league = None
    else:
        league, until = _between_teams(params, memo)
        profiles = []
    x, y = params['x_metric'], params['y_metric']
    notes = list(NOTES) + ([GAME_NOTE] if mode == 'game' else [])
    mechanical = _is_mechanical(x, y)
    if mechanical:
        notes.insert(1, MECHANICAL_NOTE)
    return {'mode': mode, 'kind': params['kind'], 'x': {'key': x, 'label': _name(x)}, 'y': {'key': y, 'label': _name(y)}, 'profiles': profiles, 'league': league,
            'mechanical': mechanical, 'min_pairs': MIN_PAIRS, 'low_precision_below': LOW_PRECISION, 'divergence_above': DIVERGENCE,
            'data_until': until, 'notes': notes}
