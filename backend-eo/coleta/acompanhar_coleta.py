"""Relatórios locais a cada 30 min; apenas SELECT no banco, sem pedidos à fonte.

python coleta/acompanhar_coleta.py [--acompanhar-pid PID]
Com PID, gera um retrato inicial, repete enquanto o processo existir e fecha
com um retrato final. Não envia mensagens ao chat nem reinicia a coleta.
"""
import argparse
import csv
import html
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')


def snapshot():
    from django.db import connection, transaction
    from django.db.models import Count, Q
    from django.utils import timezone
    from apps.catalog.models import Match, MatchEvent, PlayerMatchStat
    from apps.sofascore.models import ApiCache, TrackedLeague

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        generated = timezone.now().astimezone(ZoneInfo('America/Sao_Paulo')).isoformat()
        keys = ('competition__sofascore_id', 'season__sofascore_id')
        games = {tuple(row[k] for k in keys): row for row in Match.objects.order_by().values(*keys).annotate(
            partidas=Count('pk'), encerradas=Count('pk', filter=Q(status='finished')))}

        def counts(model):
            fields = tuple('match__' + k for k in keys)
            return {tuple(row[k] for k in fields): row['n']
                    for row in model.objects.order_by().values(*fields).annotate(n=Count('pk'))}

        events, players = counts(MatchEvent), counts(PlayerMatchStat)
        read_ids = set()
        for key in ApiCache.objects.filter(cache_key__startswith='postmatch-json:').values_list('cache_key', flat=True):
            tail = key.split(':')[-1]
            if tail.isdigit():
                read_ids.add(int(tail))
        details = {}
        for tournament, season, event in Match.objects.order_by().values_list(*keys, 'sofascore_id'):
            if event in read_ids:
                pair = (tournament, season)
                details[pair] = details.get(pair, 0) + 1
        rows = []
        for league in TrackedLeague.objects.order_by('sort_order', 'name', 'season_label'):
            pair = (league.tournament_id, league.season_id)
            row = games.get(pair, {})
            rows.append(dict(liga=league.name, temporada=league.season_label, slug=league.slug,
                             partidas=row.get('partidas', 0), encerradas=row.get('encerradas', 0),
                             detalhes_pos_jogo=details.get(pair, 0), eventos=events.get(pair, 0),
                             estatisticas_jogador=players.get(pair, 0)))
    return {'gerado_em': generated, 'somente_leitura': True, 'ligas': rows,
            'totais': {k: sum(r[k] for r in rows) for k in (
                'partidas', 'encerradas', 'detalhes_pos_jogo', 'eventos', 'estatisticas_jogador')}}


def save(report):
    folder = ROOT / 'coleta' / 'acompanhamento'
    folder.mkdir(exist_ok=True)
    stamp = report['gerado_em'].replace(':', '').replace('+', '_')
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    (folder / f'retrato_{stamp}.json').write_text(payload, encoding='utf-8')
    columns = tuple(report['ligas'][0]) if report['ligas'] else ('liga',)
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=columns, delimiter=';')
    writer.writeheader()
    writer.writerows(report['ligas'])
    escaped = html.escape
    def year(label):
        return 2000 + int(label[:2]) if '/' in label else int(label)

    years = sorted({year(row['temporada']) for row in report['ligas']})
    grouped = {}
    for row in report['ligas']:
        cells = grouped.setdefault(row['liga'], {})
        bucket = cells.setdefault(year(row['temporada']), {'partidas': 0, 'detalhes_pos_jogo': 0})
        for key in bucket:
            bucket[key] += row[key]
    labels = ['Liga'] + [f'{y} / {str(y)[2:]}/{str(y+1)[2:]}' for y in years]
    table = '<tr>' + ''.join(f'<th>{escaped(x)}</th>' for x in labels) + '</tr>'
    for league, cells in grouped.items():
        table += f'<tr><td>{escaped(league)}</td>'
        for y in years:
            cell = cells.get(y)
            value = f'{cell["partidas"]} / {cell["detalhes_pos_jogo"]}' if cell else '—'
            table += f'<td>{value}</td>'
        table += '</tr>'
    document = ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta http-equiv="refresh" content="60">'
                '<title>Acompanhamento da coleta</title><style>body{font:15px system-ui;margin:24px}table{border-collapse:collapse}'
                'td,th{padding:7px 12px;border:1px solid #ccc;text-align:right}td:first-child,th:first-child{text-align:left}'
                'th{background:#eee;position:sticky;top:0}</style><h1>Acompanhamento da coleta</h1>'
                f'<p>Retrato: {escaped(report["gerado_em"])} (Brasília). Atualização dos dados a cada 30 min enquanto a coleta estiver ativa.</p>'
                '<p>Células: partidas cadastradas / partidas com leitura pós-jogo. — = temporada não cadastrada; 0 / 0 = cadastrada sem dados. '
                'Detalhes pós-jogo = partidas com leitura registrada; a fonte pode não fornecer todos os recursos. '
                'Partidas incluem calendário futuro. Consulta somente de leitura; nenhum pedido ao Sofascore.</p>'
                f'<p>Totais: {escaped(json.dumps(report["totais"], ensure_ascii=False))}</p><table>{table}</table></html>')
    for name, content, encoding in [('resumo_atual.json', payload, 'utf-8'),
                                     ('resumo_atual.csv', stream.getvalue(), 'utf-8-sig'),
                                     ('resumo_atual.html', document, 'utf-8')]:
        target = folder / name
        temporary = folder / (name + '.tmp')
        temporary.write_text(content, encoding=encoding)
        temporary.replace(target)
    print(json.dumps({'gerado_em': report['gerado_em'], 'totais': report['totais']}, ensure_ascii=False), flush=True)


def process_alive(pid):
    return subprocess.run(['powershell', '-NoProfile', '-Command',
                           f'if (Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}'],
                          capture_output=True).returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acompanhar-pid', type=int)
    args = parser.parse_args()
    import django
    django.setup()
    from django.db import connections
    while True:
        try:
            save(snapshot())
        except Exception as exc:
            print(f'Falha no retrato: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
            if not args.acompanhar_pid:
                raise
        finally:
            connections.close_all()
        if not args.acompanhar_pid or not process_alive(args.acompanhar_pid):
            return
        deadline = time.monotonic() + 1800
        while time.monotonic() < deadline and process_alive(args.acompanhar_pid):
            time.sleep(min(30, max(0, deadline - time.monotonic())))


if __name__ == '__main__':
    main()
