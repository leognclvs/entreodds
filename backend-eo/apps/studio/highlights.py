"""Sequências de um time e cartões de destaque da competição (docs/CALCULOS.md, seção 9.4 e 9.11).

Somente leitura: nada é gravado. As sequências usam só o placar (gols e resultado) dos jogos encerrados do recorte, nunca estatísticas de evento.
Os cartões partem de UMA consulta leve de placares (+ a carga em lote que o Ranking já usa para xG, cartões, faltas, gols, assistências e nota).
"""
import hashlib
import json
from collections import defaultdict
from fractions import Fraction

from django.core.cache import cache
from rest_framework import serializers

from apps.catalog import models as c
from apps.catalog.profiles import selected_matches
from . import comparison as cmp
from .analysis import query_matches
from .ranking import ranking
from .seasons import SeasonPeriodField, filter_season

VERSION = '1'
MIN_TEAM_GAMES = 5                    # mesmo mínimo da tabela 9.0 (time no recorte)
MIN_HOME_AWAY_GAMES = 5               # aproveitamento em casa/fora: 5 jogos naquele mando
XG_MIN_COVERAGE = cmp.XG_MIN_COVERAGE

# Sequência: (chave, rótulo, condição sobre (gols marcados, gols sofridos)). Só placar.
SEQUENCES = (
    ('unbeaten', 'Invencibilidade', lambda gf, ga: gf >= ga),
    ('wins', 'Vitórias seguidas', lambda gf, ga: gf > ga),
    ('winless', 'Sem vencer', lambda gf, ga: gf <= ga),
    ('losses', 'Derrotas seguidas', lambda gf, ga: gf < ga),
    ('clean_sheets', 'Sem sofrer gol', lambda gf, ga: ga == 0),
    ('scoring', 'Marcando', lambda gf, ga: gf >= 1),
    ('over_2_5', 'Mais de 2,5 gols', lambda gf, ga: gf + ga >= 3),
)


def _iso(game):
    return game.date.isoformat() if game.date else None


def team_sequences(team_id, games):
    """Sequências atual e melhor do recorte de UM time. `games`: Match encerrados do recorte (qualquer ordem).
    Ordem por data, desempate pela rodada; jogo sem placar (adiado, cancelado, não encerrado) não entra e não quebra a sequência."""
    series = []
    for g in games:
        if g.home_score is None or g.away_score is None or g.status != 'finished':
            continue
        home = g.home_team_id == team_id
        if not home and g.away_team_id != team_id:
            continue
        series.append((g, g.home_score if home else g.away_score, g.away_score if home else g.home_score))
    series.sort(key=lambda t: (t[0].date, t[0].matchday or 0, str(t[0].pk)))
    items = []
    for key, label, cond in SEQUENCES:
        best = (0, None, None)                      # (comprimento, 1º jogo, último jogo); empate: o bloco mais recente
        run, run_start = 0, None
        for g, gf, ga in series:
            if cond(gf, ga):
                run, run_start = run + 1, (run_start or g)
                if run >= best[0]:
                    best = (run, run_start, g)
            else:
                run, run_start = 0, None
        current = (run, run_start, series[-1][0]) if run else (0, None, None)
        items.append({'key': key, 'label': label,
                      'current': {'length': current[0], 'start': _iso(current[1]) if current[1] else None, 'end': _iso(current[2]) if current[2] else None},
                      'best': {'length': best[0], 'start': _iso(best[1]) if best[1] else None, 'end': _iso(best[2]) if best[2] else None}})
    return {'games': len(series), 'data_until': _iso(series[-1][0]) if series else None, 'items': items}


class HighlightInput(serializers.Serializer):
    competition = serializers.UUIDField()
    season = SeasonPeriodField(required=False, allow_null=True)
    last_matches = serializers.IntegerField(min_value=1, max_value=100, default=None, allow_null=True)

    def validate(self, attrs):
        if attrs.get('season') and not filter_season(selected_matches().filter(competition_id=attrs['competition']), attrs['season']).exists():
            raise serializers.ValidationError({'season': 'Escolha uma temporada deste campeonato.'})
        return attrs


def _table(uq):
    """Uma linha por time: jogos, gols, jogos sem sofrer gol e pontos em casa/fora, a partir do placar (1 consulta leve)."""
    rows = list(query_matches(uq).values_list('pk', 'home_team_id', 'away_team_id', 'home_score', 'away_score', 'date'))
    rows = [r for r in rows if r[3] is not None and r[4] is not None]
    per = defaultdict(list)
    for pk, home, away, hs, as_, date in rows:
        if home:
            per[home].append((date, str(pk), 'home', hs, as_))
        if away:
            per[away].append((date, str(pk), 'away', as_, hs))
    table = {}
    for team, games in per.items():
        games.sort(reverse=True)
        if uq['last_matches'] is not None:
            games = games[:uq['last_matches']]
        t = {'games': len(games), 'gf': 0, 'ga': 0, 'clean': 0, 'home': [0, 0], 'away': [0, 0]}       # [jogos, pontos] por mando
        for _, _, side, gf, ga in games:
            t['gf'] += gf
            t['ga'] += ga
            t['clean'] += ga == 0
            t[side][0] += 1
            t[side][1] += 3 if gf > ga else 1 if gf == ga else 0
        table[str(team)] = t
    return table, (max(r[5] for r in rows).isoformat() if rows else None)


def _team_card(table, names, kind_key, title, unit, fmt, value_of, best, eligible, note=None, neutral=False):
    """Cartão de time: o(s) dono(s) do melhor valor entre os elegíveis (mínimos de 9.0). Empate mostra todos os empatados."""
    rows = [(tid, t) for tid, t in table.items() if eligible(t)]
    if not rows:
        return {'key': kind_key, 'title': title, 'available': False, 'reason': f'Nenhum time com {MIN_TEAM_GAMES} jogos no recorte.'}
    values = {tid: value_of(t) for tid, t in rows}
    top = best(values.values())
    owners = [{'id': tid, 'name': names.get(tid, ''), 'team': '', 'games': t['games'], 'samples': t['games']} for tid, t in rows if values[tid] == top]
    owners.sort(key=lambda o: o['name'].casefold())
    return {'key': kind_key, 'title': title, 'available': True, 'kind': 'team', 'neutral': neutral, 'unit': unit, 'format': fmt, 'value': float(top), 'owners': owners, 'note': note}


def _ranked_card(result, key, title, unit, fmt, kind, *, neutral=False, order='desc', coverage_min=None, note=None, empty_reason=None):
    """Cartão a partir de uma resposta do Ranking: todos os que têm o melhor valor (empate mostra todos)."""
    items = [i for i in result['items'] if coverage_min is None or i['coverage'] >= coverage_min]
    if not items:
        return {'key': key, 'title': title, 'available': False, 'reason': empty_reason or 'Nenhum perfil com amostra mínima neste recorte.'}
    top = max(i['value'] for i in items) if order == 'desc' else min(i['value'] for i in items)
    owners = [{'id': i['id'], 'name': i['name'], 'team': i['team'], 'games': i['games'], 'samples': i['samples']} for i in items if i['value'] == top]
    return {'key': key, 'title': title, 'available': True, 'kind': kind, 'neutral': neutral, 'unit': unit, 'format': fmt, 'value': top, 'owners': owners, 'note': note}


def competition_highlights(params, memo=None):
    memo = {} if memo is None else memo
    uq = cmp.universe_params({**params, 'venue': 'all', 'period': 'ALL', 'min_minutes': 0, 'position': None}, 'teams')
    n, last = cmp._stamp(uq, memo)
    mk = json.dumps({k: str(v) for k, v in uq.items()}, sort_keys=True)
    key = f'studio:high:{VERSION}:{hashlib.sha1(mk.encode()).hexdigest()[:16]}:{n}:{last}'
    cached = cache.get(key)
    if cached is not None:
        return cached
    base = {'competition': str(params['competition']), 'season': params.get('season'), 'last_matches': params['last_matches'], 'venue': 'all',
            'min_games': None, 'min_minutes_total': None, 'top': 50, 'order': 'desc', 'mode': 'average'}
    if not n:
        result = {'games': 0, 'teams': 0, 'data_until': None, 'cards': [], 'notes': NOTES}
        cache.set(key, result, cmp.CACHE_SECONDS)
        return result
    table, until = _table(uq)
    names = dict((str(k), v) for k, v in c.Team.objects.filter(pk__in=list(table)).values_list('pk', 'name'))
    enough = lambda t: t['games'] >= MIN_TEAM_GAMES
    exact = lambda t, k: Fraction(t[k], t['games'])
    cards = [
        _team_card(table, names, 'best_attack', 'Melhor ataque', 'gols por jogo', 'decimal', lambda t: exact(t, 'gf'), max, enough),
        _team_card(table, names, 'best_defense', 'Melhor defesa', 'gols sofridos por jogo', 'decimal', lambda t: exact(t, 'ga'), min, enough),
        _team_card(table, names, 'clean_sheets', 'Mais jogos sem sofrer gol', 'jogos', 'int', lambda t: t['clean'], max, enough),
        _team_card(table, names, 'home_points', 'Melhor aproveitamento em casa', 'dos pontos', 'percent',
                   lambda t: Fraction(t['home'][1], 3 * t['home'][0]), max, lambda t: t['home'][0] >= MIN_HOME_AWAY_GAMES,
                   note=f'Pontos ÷ (3 × jogos em casa); mínimo de {MIN_HOME_AWAY_GAMES} jogos em casa.'),
        _team_card(table, names, 'away_points', 'Melhor aproveitamento fora', 'dos pontos', 'percent',
                   lambda t: Fraction(t['away'][1], 3 * t['away'][0]), max, lambda t: t['away'][0] >= MIN_HOME_AWAY_GAMES,
                   note=f'Pontos ÷ (3 × jogos fora); mínimo de {MIN_HOME_AWAY_GAMES} jogos fora.'),
    ]
    for card in cards:                                    # percentual: 0–1 vira 0–100 só na exibição
        if card['available'] and card['format'] == 'percent':
            card['value'] = round(card['value'] * 100, 2)
        elif card['available'] and card['format'] == 'decimal':
            card['value'] = round(card['value'], 4)
    team = lambda metric: ranking({**base, 'kind': 'teams', 'metric': metric}, memo)
    player = lambda metric, mode: ranking({**base, 'kind': 'players', 'metric': metric, 'mode': mode}, memo)
    cards += [
        _ranked_card(team('expectedGoals'), 'best_xg', 'Maior xG por jogo', 'xG por jogo', 'decimal', 'team', coverage_min=XG_MIN_COVERAGE,
                     note='Só entre times com xG em pelo menos 70% dos jogos.', empty_reason='Nenhum time com xG em pelo menos 70% dos jogos.'),
        _ranked_card(player('goals', 'total'), 'top_scorer', 'Artilheiro', 'gols', 'int', 'player'),
        _ranked_card(player('goalAssist', 'total'), 'top_assists', 'Líder de assistências', 'assistências', 'int', 'player',
                     note='Assistência ausente fica sem dado (não dá para validar como zero); só entra quem tem o dado.'),
        _ranked_card(player('rating', 'average'), 'best_rating', 'Melhor nota média', 'nota média', 'decimal', 'player', note='Mínimo de 5 jogos e 300 minutos.'),
        _ranked_card(team('yellowCards'), 'most_yellow', 'Mais cartões amarelos', 'por jogo', 'decimal', 'team', neutral=True),
        _ranked_card(team('redCards'), 'most_red', 'Mais cartões vermelhos', 'por jogo', 'decimal', 'team', neutral=True),
        _ranked_card(team('fouls'), 'most_fouls', 'Mais faltas cometidas', 'por jogo', 'decimal', 'team', neutral=True),
    ]
    result = {'games': n, 'teams': len(table), 'data_until': until, 'cards': cards, 'notes': NOTES}
    cache.set(key, result, cmp.CACHE_SECONDS)
    return result


NOTES = [
    'Só jogos encerrados e já coletados; adiado, cancelado e em andamento não contam. Sequências e cartões de gols usam só o placar.',
    'Mínimos: 5 jogos por time (5 em casa ou fora no aproveitamento); jogador com 5 jogos e 300 minutos. Empate no cartão mostra todos os empatados.',
    'Cartões e faltas usam a regra de contagem ausente = 0 em jogo com estatísticas. Métricas neutras (cartões, faltas) não levam o rótulo "melhor".',
]
