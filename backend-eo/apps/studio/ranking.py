"""Rankings (top N por métrica) de times e jogadores. Veja docs/CALCULOS.md, seções 9.2 e 9.9.

Somente leitura. Reaproveita a carga em lote e o cache da comparação (Etapa 1):
- times: a mesma carga de `comparison.load_universe` (Match + event-stats em lote), compartilhada com a comparação com a liga;
- jogadores: lê do banco SÓ a métrica pedida (e os minutos) do JSON `extra_stats`, não as ~60 métricas de cada linha
  (o gargalo da Etapa 1 era processar tudo em Python: 2,5 s para 16 mil linhas; lendo uma chave são ~0,2 s).
Cache de 10 min; a chave inclui o nº de jogos encerrados do recorte e a data do último.
"""
import hashlib
import json
from itertools import groupby

from django.core.cache import cache
from django.db.models import F
from django.db.models.fields.json import KeyTransform
from rest_framework import serializers

from apps.catalog import models as c
from apps.catalog.metrics import number, player_metrics
from apps.catalog.profiles import selected_matches
from . import comparison as cmp
from .zeros import PLAYER_ZERO_KEYS, absent_rule, fill_player
from .analysis import canonical_metric, query_matches
from .seasons import SeasonPeriodField, filter_season

VERSION = '3'
TOPS = (5, 10, 20, 50)
MIN_GAMES = {'teams': 5, 'players': 5}        # jogos com a métrica (piso; o usuário só pode aumentar)
MIN_MINUTES = 300                              # jogadores: minutos nos jogos com a métrica
MIN_MINUTES_PER90 = 450                        # "por 90 minutos": piso maior
SMALL_SAMPLE = cmp.SMALL_SAMPLE
NOTES = [
    'O ranking não ajusta pela força dos adversários enfrentados: quem pegou rivais mais fracos pode subir.',
    'Só entram os jogos já coletados. Perfis sem a métrica ou sem amostra mínima ficam fora da lista (nunca entram com zero por falta de dado).',
    'Em contagens (cartões, faltas, defesas, gols…), a chave ausente num jogo com estatísticas conta como 0; em xG, nota, posse e percentuais, ausente é "sem dado" e o jogo fica fora.',
]


class RankingInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=['teams', 'players'], default='teams')
    metric = serializers.RegexField(r'^[A-Za-z0-9_]{1,80}$', default='goals_for')
    mode = serializers.ChoiceField(choices=['average', 'total', 'per90'], default='average')
    order = serializers.ChoiceField(choices=['desc', 'asc'], default='desc')
    top = serializers.ChoiceField(choices=TOPS, default=10)
    competition = serializers.UUIDField()
    season = SeasonPeriodField(required=False, allow_null=True)
    venue = serializers.ChoiceField(choices=['all', 'home', 'away'], default='all')
    last_matches = serializers.IntegerField(min_value=1, max_value=100, default=None, allow_null=True)
    position = serializers.CharField(max_length=20, required=False, allow_blank=True)
    min_games = serializers.IntegerField(min_value=1, max_value=100, required=False, allow_null=True)
    min_minutes_total = serializers.IntegerField(min_value=1, max_value=5000, required=False, allow_null=True)

    def validate(self, attrs):
        if attrs['mode'] == 'per90' and attrs['kind'] != 'players':
            raise serializers.ValidationError('O modo "por 90 minutos" existe só para jogadores.')
        if attrs['kind'] != 'players' and attrs.get('position'):
            raise serializers.ValidationError('O filtro de posição existe só para jogadores.')
        if attrs.get('season') and not filter_season(selected_matches().filter(competition_id=attrs['competition']), attrs['season']).exists():
            raise serializers.ValidationError({'season': 'Escolha uma temporada deste campeonato.'})
        return attrs


def _load_players(uq, metric):
    """Uma linha por jogador: jogos incluídos, jogos com a métrica, total e minutos desses jogos. Lê só a métrica e os minutos do JSON."""
    rows = (c.PlayerMatchStat.objects.filter(match__in=query_matches(uq)).exclude(player__isnull=True)
            .annotate(match_date=F('match__date'), player_position=F('player__position'),
                      value_raw=KeyTransform(metric, 'extra_stats'), minutes_raw=KeyTransform('minutesPlayed', 'extra_stats')))
    if uq['venue'] != 'all':
        rows = rows.filter(team=uq['venue'])
    if uq.get('position'):
        rows = rows.filter(player_position=uq['position'])
    data = list(rows.order_by('player_id', '-match_date').values_list(
        'pk', 'player_id', 'player__name', 'player__team__name', 'team', 'is_starter', 'minutes_played', 'source_key', 'value_raw', 'minutes_raw'))
    # Linhas lançadas à mão (sem origem e sem a chave no JSON) usam os campos do modelo, como no Comparador: poucas, buscadas à parte.
    manual = [r[0] for r in data if r[7] is None and r[8] is None]
    manual_values = {}
    if manual:
        for row in c.PlayerMatchStat.objects.filter(pk__in=manual):
            minutes = number((row.extra_stats or {}).get('minutesPlayed', row.minutes_played)) or 0
            metrics = fill_player(row, player_metrics(row), minutes)                   # mesma regra do Comparador (contagem ausente = 0)
            manual_values[row.pk] = next((number(m['value']) for m in metrics if m['key'] == metric), None)
    out, last_matches = [], uq['last_matches']
    for player_id, group in groupby(data, key=lambda r: r[1]):
        included = n = 0
        total = minutes_metric = 0.0
        name = team = ''
        for pk, _, name, team, _, is_starter, minutes_col, _, value_raw, minutes_raw in group:
            minutes = number(minutes_raw) if minutes_raw is not None else number(minutes_col)
            minutes = minutes or 0
            if minutes < uq['min_minutes'] or not is_starter and minutes <= 0:
                continue
            included += 1
            x = manual_values.get(pk) if pk in manual_values else number(value_raw)
            if x is None and pk not in manual_values and minutes > 0 and minutes_raw is not None and metric in PLAYER_ZERO_KEYS:
                x = 0.0                                                                # linha com estatísticas + contagem ausente = 0
            if x is not None:
                n += 1
                total += x
                minutes_metric += minutes
            if last_matches is not None and included >= last_matches:
                break
        if included:
            out.append({'id': str(player_id), 'name': name, 'team': team or '', 'games': included, 'n': n, 'total': total, 'minutes': minutes_metric})
    return out


def _load_teams(uq, memo):
    entities = cmp._universe(uq, 'teams', memo)['entities']
    return entities


def _rows(kind, uq, metric, memo):
    n, last = cmp._stamp(uq, memo)
    mk = json.dumps({'kind': kind, 'metric': metric, **{k: str(v) for k, v in uq.items()}}, sort_keys=True)
    key = f'studio:rank:{VERSION}:{hashlib.sha1(mk.encode()).hexdigest()[:16]}:{n}:{last}'
    rows = cache.get(key)
    if rows is None:
        if not n:
            rows = []
        elif kind == 'players':
            rows = _load_players(uq, metric)
        else:
            entities = _load_teams(uq, memo)
            names = dict(c.Team.objects.filter(pk__in=list(entities)).values_list('pk', 'name'))
            names = {str(k): v for k, v in names.items()}
            rows = []
            for eid, e in entities.items():
                kd = e['keys'].get(metric)
                count, mean = (kd[0], kd[1]) if kd else (0, 0.0)
                rows.append({'id': eid, 'name': names.get(eid, ''), 'team': '', 'games': e['games'], 'n': count, 'total': count * mean, 'minutes': 0.0})
        cache.set(key, rows, cmp.CACHE_SECONDS)
    return rows, last


def _value(row, mode):
    if mode == 'total':
        return row['total']
    if mode == 'per90':
        return 90.0 * row['total'] / row['minutes']
    return row['total'] / row['n']


def ranking(params, memo=None):
    memo = {} if memo is None else memo
    kind, mode, metric = params['kind'], params['mode'], canonical_metric(params['metric'], params['kind'])
    uq = cmp.universe_params({**params, 'min_minutes': 0}, kind)
    rows, last = _rows(kind, uq, metric, memo)
    min_games = max(params.get('min_games') or 0, MIN_GAMES[kind])
    min_minutes = 0
    if kind == 'players':
        min_minutes = max(params.get('min_minutes_total') or 0, MIN_MINUTES_PER90 if mode == 'per90' else MIN_MINUTES)
    ranked, missing, small_group = [], 0, 0
    for r in rows:
        if r['n'] == 0:
            missing += 1
        elif r['n'] < min_games or r['minutes'] < min_minutes or (mode == 'per90' and r['minutes'] <= 0):
            small_group += 1
        else:
            ranked.append(r)
    sign = -1 if params['order'] == 'desc' else 1
    scored = sorted(((round(_value(r, mode), 9), r) for r in ranked), key=lambda t: (sign * t[0], t[1]['name'].casefold(), t[1]['id']))
    listing, previous, position = [], None, 0
    for i, (value, r) in enumerate(scored):
        if value != previous:
            position, previous = i + 1, value
        listing.append((position, value, r))
    cut = params['top']
    while cut < len(listing) and listing[cut][0] == listing[cut - 1][0]:      # empate na última posição também aparece
        cut += 1
    items = [{
        'rank': position, 'id': r['id'], 'name': r['name'], 'team': r['team'], 'value': round(value, 4),
        'average': round(r['total'] / r['n'], 4), 'total': round(r['total'], 4),
        'per90': round(90.0 * r['total'] / r['minutes'], 4) if kind == 'players' and r['minutes'] > 0 else None,
        'samples': r['n'], 'games': r['games'], 'coverage': round(r['n'] / r['games'], 3),
        'minutes': round(r['minutes']) if kind == 'players' else None, 'small_sample': r['n'] < SMALL_SAMPLE,
    } for position, value, r in listing[:cut]]
    return {'kind': kind, 'metric': metric, 'mode': mode, 'order': params['order'], 'top': params['top'], 'direction': cmp.direction(metric), 'absent_rule': absent_rule(metric, kind),
            'items': items, 'ranked': len(ranked), 'considered': len(rows), 'excluded': len(rows) - len(ranked),
            'excluded_missing': missing, 'excluded_sample': small_group,
            'minimums': {'games': min_games, 'minutes': min_minutes or None},
            'data_until': last, 'notes': NOTES}
