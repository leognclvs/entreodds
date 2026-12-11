"""Comparação com a média da liga (média dos pares, σ amostral, z, percentil, IC95% da média). Veja docs/CALCULOS.md, seção 9.

Somente leitura: nada é gravado no banco. Carga em lote: `Match` do recorte (1 consulta) + `event-stats` (1 por 500 partidas) ou
`PlayerMatchStat` (1 consulta), mais 1 consulta de carimbo (nº de jogos e data do último). Resultado em cache por 10 minutos; a
chave inclui o nº de jogos encerrados do recorte e a data do último, então um jogo que termina invalida o cache sozinho.
"""
import hashlib
import json

from django.core.cache import cache
from django.db.models import Count, F, Max

from apps.catalog import models as c
from apps.catalog.metrics import number
from . import stats as st
from .zeros import absent_rule
from .analysis import competition_game_metrics, load_event_stats, player_game_values, query_matches, team_game_metrics

VERSION = '3'
CACHE_SECONDS = 600
MIN_GAMES = {'teams': 5, 'players': 5, 'competitions': 30}      # jogos com a métrica
MIN_PLAYER_MINUTES = 300
MIN_PEERS = {'teams': 8, 'players': 20, 'competitions': 5}      # tamanho mínimo do grupo de comparação
SMALL_SAMPLE = 10                                               # abaixo disso: aviso "amostra pequena"
XG_KEYS = {'expectedGoals', 'expectedGoalsOnTarget'}
XG_MIN_COVERAGE = 0.7
SCOPE_KEYS = ('competition', 'season', 'competition_type', 'venue', 'period', 'last_matches', 'min_minutes', 'position', 'date_from', 'date_to')
PEER_LABEL = {'teams': 'times da mesma competição', 'players': 'jogadores da mesma competição', 'competitions': 'campeonatos do recorte'}
NOTES = [
    'Percentil e z não ajustam pela força dos adversários enfrentados: quem pegou rivais mais fracos pode parecer melhor do que é.',
    'Comparação com a média por jogo de todos os perfis da competição, no mesmo recorte de filtros. Só entram os jogos já coletados.',
    'Diferenças pequenas (z entre −0,5 e +0,5) são ruído: os intervalos de confiança se sobrepõem.',
    'Em contagens (cartões, faltas, defesas, gols…), a chave ausente num jogo com estatísticas conta como 0; em xG, nota, posse e percentuais, ausente é "sem dado" e o jogo fica fora.',
]

# Sentido da métrica: só decide cor e seta; o número do percentil nunca é invertido.
HIGHER = {'goals_for', 'expectedGoals', 'expectedGoalsOnTarget', 'expectedAssists', 'totalShots', 'totalShotsOnGoal', 'shotsOnGoal', 'rating',
          'goals', 'goalAssist', 'keyPass', 'bigChanceCreated', 'bigChanceScored', 'passAccuracy', 'touchesInOppBox', 'goalsPrevented', 'wins',
          'duelWonPercent', 'groundDuelsPercentage', 'aerialDuelsPercentage', 'dribblesPercentage', 'wonTacklePercent'}
LOWER = {'goals_against', 'fouls', 'yellowCards', 'redCards', 'errorLeadToAShot', 'errorLeadToAGoal', 'errorsLeadToShot', 'errorsLeadToGoal', 'possessionLostCtrl',
         'dispossessed', 'challengeLost', 'goalsConceded', 'ownGoals', 'penaltyConceded', 'losses', 'duelLost', 'aerialLost', 'unsuccessfulTouch'}
# Neutras de propósito: posse e escanteios (estilo de jogo) e as contagens brutas que dependem do estilo (defesas, desarmes ganhos, interceptações,
# passes certos, passes ao terço final, duelos ganhos): só os percentuais e os gols evitados mantêm juízo de valor.


def direction(key):
    return 'higher' if key in HIGHER else 'lower' if key in LOWER else 'neutral'


MATCH_FIELDS = ('id', 'sofascore_id', 'home_team_id', 'away_team_id', 'competition_id', 'date', 'matchday', 'home_score', 'away_score',
                'source_coverage', 'stats_total', 'stats_first_half', 'stats_second_half',
                'home_shots', 'away_shots', 'home_shots_on_target', 'away_shots_on_target', 'home_xg', 'away_xg', 'home_corners', 'away_corners',
                'home_fouls', 'away_fouls', 'home_yellow_cards', 'away_yellow_cards', 'home_red_cards', 'away_red_cards')


def universe_params(params, kind):
    """Recorte dos pares: o do perfil, sem o adversário; para campeonatos, sem fixar uma competição."""
    q = {k: params.get(k) for k in SCOPE_KEYS}
    q.update(kind=kind, venue=q['venue'] or 'all', period=q['period'] or 'ALL', min_minutes=q['min_minutes'] or 0)
    if kind == 'competitions':
        q['competition'] = None
    return q


def _stamp(uq, memo):
    """(nº de jogos encerrados do recorte, data do último) em 1 consulta."""
    mk = 'stamp:' + json.dumps({k: str(v) for k, v in uq.items()}, sort_keys=True)
    if mk not in memo:
        agg = query_matches(uq).aggregate(n=Count('pk'), last=Max('date'))
        memo[mk] = (agg['n'], agg['last'].isoformat() if agg['last'] else None)
    return memo[mk]


def _accumulate(entities, eid, metrics, minutes=0):
    ent = entities.setdefault(eid, {'games': 0, 'minutes': 0, 'acc': {}})
    ent['games'] += 1
    ent['minutes'] += minutes
    for item in metrics:
        x = number(item['value'])
        if x is not None:
            ent['acc'].setdefault(item['key'], st.Welford()).add(x)


def _finish(entities):
    return {eid: {'games': e['games'], 'minutes': e['minutes'], 'keys': {k: [w.n, w.mean, w.m2] for k, w in e['acc'].items()}}
            for eid, e in entities.items()}


def _capped(lists, last_matches):
    return {k: (v[:last_matches] if last_matches is not None else v) for k, v in lists.items()}


def load_universe(uq, kind):
    """Média por jogo (n, média, M2) de cada métrica para cada perfil do recorte."""
    entities = {}
    if kind == 'players':
        rows = (c.PlayerMatchStat.objects.filter(match__in=query_matches(uq)).exclude(player__isnull=True)
                .annotate(match_date=F('match__date'), player_position=F('player__position')))
        if uq['venue'] != 'all':
            rows = rows.filter(team=uq['venue'])
        if uq.get('position'):
            rows = rows.filter(player_position=uq['position'])
        grouped = {}
        for row in rows.order_by('-match_date'):
            grouped.setdefault(row.player_id, []).append(row)
        for pid, player_rows in grouped.items():
            for _, metrics, minutes in player_game_values(player_rows, uq):
                _accumulate(entities, str(pid), metrics, minutes)
        return _finish(entities)
    games = list(query_matches(uq).select_related(None).only(*MATCH_FIELDS))
    games.sort(key=lambda g: (g.date, str(g.pk)), reverse=True)
    per = {}
    if kind == 'competitions':
        for g in games:
            per.setdefault(g.competition_id, []).append((g, None))
    else:
        for g in games:
            if uq['venue'] in ('all', 'home') and g.home_team_id:
                per.setdefault(g.home_team_id, []).append((g, 'home'))
            if uq['venue'] in ('all', 'away') and g.away_team_id:
                per.setdefault(g.away_team_id, []).append((g, 'away'))
    per = _capped(per, uq['last_matches'])
    stats_cache = load_event_stats({id(g): g for lst in per.values() for g, _ in lst}.values())
    for eid, lst in per.items():
        for g, side in lst:
            metrics = competition_game_metrics(g, stats_cache) if kind == 'competitions' else team_game_metrics(g, side, uq['period'], stats_cache)
            _accumulate(entities, str(eid), metrics)
    return _finish(entities)


def _universe(uq, kind, memo):
    mk = 'uni:' + json.dumps({k: str(v) for k, v in uq.items()}, sort_keys=True)
    if mk not in memo:
        n, last = _stamp(uq, memo)
        key = f'studio:peers:{VERSION}:{hashlib.sha1(mk.encode()).hexdigest()[:16]}:{n}:{last}'
        data = cache.get(key)
        if data is None:
            data = {'entities': load_universe(uq, kind) if n else {}}
            cache.set(key, data, CACHE_SECONDS)
        memo[mk] = data
    return memo[mk]


def _eligible(kind, ent, keydata):
    n = keydata[0]
    return n >= MIN_GAMES[kind] and (kind != 'players' or ent['minutes'] >= MIN_PLAYER_MINUTES)


def position(value, peers, key):
    """Posição (1 = melhor) entre os pares e se há empate. Onde menos é melhor, conta do menor valor; nas demais (inclusive neutras), do maior.
    Só apresentação: o percentil e o z não mudam. Valores comparados a 4 casas."""
    v, vals = round(value, 4), [round(x, 4) for x in peers]
    ahead = sum(1 for x in vals if (x < v if direction(key) == 'lower' else x > v))
    return ahead + 1, sum(1 for x in vals if x == v) > 1


def _r(value, digits=4):
    return None if value is None else round(value, digits)


def compare_profile(params, kind, obj, memo):
    """Bloco `comparison` de um perfil. `memo` evita repetir a carga quando dois perfis têm o mesmo recorte."""
    uq = universe_params(params, kind)
    _, last = _stamp(uq, memo)
    base = dict(available=False, reason=None, peer_label=PEER_LABEL[kind], min_peers=MIN_PEERS[kind], min_games=MIN_GAMES[kind], data_until=last, metrics={})
    if kind != 'competitions' and not params.get('competition'):
        return {**base, 'reason': 'Escolha um campeonato para comparar com a média da liga.'}
    if params.get('opponent'):
        return {**base, 'reason': 'Com o filtro de adversário não há média da liga para comparar.'}
    entities = _universe(uq, kind, memo)['entities']
    ent = entities.get(str(obj.pk))
    out = {}
    for key, keydata in (ent['keys'] if ent else {}).items():
        n, mean, m2 = keydata
        item = dict(samples=n, games=ent['games'], coverage=round(n / ent['games'], 3), small_sample=n < SMALL_SAMPLE, direction=direction(key), absent_rule=absent_rule(key, kind))
        if not _eligible(kind, ent, keydata):
            out[key] = {**item, 'status': 'amostra_insuficiente'}
            continue
        if key in XG_KEYS and n / ent['games'] < XG_MIN_COVERAGE:
            out[key] = {**item, 'status': 'cobertura_baixa'}
            continue
        peers = [e['keys'][key][1] for e in entities.values() if key in e['keys'] and _eligible(kind, e, e['keys'][key])]
        if len(peers) < MIN_PEERS[kind]:
            out[key] = {**item, 'status': 'grupo_pequeno', 'peers': len(peers)}
            continue
        mu, sd = st.mean(peers), st.sample_sd(peers)
        own_sd = st.Welford(n, mean, m2).sd()
        ci = st.ci95_mean(mean, own_sd, n)
        z = st.z_score(mean, mu, sd)
        pos, tie = position(mean, peers, key)
        out[key] = {**item, 'status': 'ok' if z is not None else 'sem_variacao', 'value': _r(mean), 'peers': len(peers), 'position': pos, 'tie': tie,
                    'peer_mean': _r(mu), 'peer_sd': _r(sd), 'z': _r(z), 'percentile': _r(st.percentile_mid_rank(mean, peers), 1),
                    'ci95': [_r(ci[0]), _r(ci[1])] if ci else None}
    return {**base, 'available': True, 'metrics': out}
