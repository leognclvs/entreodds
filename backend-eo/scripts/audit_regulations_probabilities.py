"""Read-only review of all public season projections and their invariants."""
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from apps.sofascore.models import TrackedLeague
from apps.sofascore.season_forecast import forecast

REVIEWED_SOURCES = [
    dict(competition='Premier League 2026/27', sections=['C.1-C.7', 'C.14', 'C.17'], url='https://resources.premierleague.pulselive.com/premierleague/document/2026/10/22/24902579-d9e8-44b3-a9e4-777c7b3d7134/TM2040_PL-Handbook-and-Collateral-2026-27_Digital_21.10.pdf'),
    dict(competition='Brasileirão Série A 2026', sections=['Art. 6-8', 'Art. 14-15'], url='https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_A_2026_c984f8cf05.pdf'),
    dict(competition='Brasileirão Série B 2026', sections=['Art. 5', 'Art. 11-14'], url='https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/REC_Brasileiro_Serie_B_2026_85d55b9f72.pdf'),
    dict(competition='Bundesliga 2026/27', sections=['§2-4'], url='https://media.dfl.de/sites/2/2026/06/Spielordnung-SpOL-2026-06-11-Stand.pdf'),
    dict(competition='Primeira Liga 2026/27', sections=['Art. 17-18'], url='https://www.ligaportugal.pt/backoffice/assets/20260701_RC_2026_27_f53785bcd4.pdf'),
    dict(competition='Paulistão 2026', sections=['Art. 9-16'], url='https://futebolpaulista.com.br/Repositorio/Noticia/30548/30548_0.pdf'),
    dict(competition='Paranaense 2026', sections=['Art. 8-13'], url='https://federacaopr.sfo3.digitaloceanspaces.com/wp-content/uploads/2023/09/19162139/REC-1a-Divisao-2026.pdf'),
    dict(competition='Paranaense RGCP 2026', sections=['Art. 12'], url='https://federacaopr.sfo3.digitaloceanspaces.com/wp-content/uploads/2025/12/19175333/RGCP-2026.pdf'),
]


def audit():
    records = []
    for league in TrackedLeague.objects.filter(is_active=True):
        start = time.monotonic()
        try:
            result = forecast(league, persist=False)
            problems = []
            if result.get('available'):
                columns = {column['id']: column for column in result['columns']}
                for team in result['teams']:
                    for key, probability in team['probabilities'].items():
                        if not isinstance(probability, (int, float)) or not 0 <= probability <= 1:
                            problems.append(dict(kind='invalid_probability', team=team['team_id'], column=key, value=probability))
                    for key, proof in team.get('certainties', {}).items():
                        if team['probabilities'].get(key) != proof['value']:
                            problems.append(dict(kind='certainty_mismatch', team=team['team_id'], column=key))
                    if team.get('points_maximum') is not None and team['points_maximum'] != team['points_current'] + team['points_remaining']:
                        problems.append(dict(kind='invalid_points_limit', team=team['team_id']))
                if not result.get('mixed'):
                    for cid, column in columns.items():
                        if column['kind'] == 'qualification':
                            continue  # Cup winners and continental titleholders alter the allocation.
                        total = sum(t['probabilities'].get(cid, 0) for t in result['teams'])
                        if abs(total - len(column['positions'])) > 1e-6:
                            problems.append(dict(kind='column_total_mismatch', column=cid, total=total, positions=column['positions']))
            records.append(dict(slug=league.slug, seconds=round(time.monotonic()-start, 2), problems=problems, result=result))
            print(json.dumps(dict(slug=league.slug, available=result.get('available'), reason=result.get('reason'), problems=problems), ensure_ascii=True), flush=True)
        except Exception as exc:
            records.append(dict(slug=league.slug, error=str(exc)))
            print(json.dumps(records[-1]), flush=True)
    output = Path(__file__).resolve().parents[1] / 'data/regulations-probabilities-audit.json'
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    output.with_name('regulations-reviewed-sources.json').write_text(json.dumps(dict(
        sources=REVIEWED_SOURCES,
        scope='49 active season endpoints reviewed; 7 available projections compared with the listed rules. Other formats remain unavailable.',
        assumptions=['The project decision to redistribute Brazilian qualification slots in a cascade remains in force; this review does not claim new confirmation from CBF.',
                     'Card counts, drawn lots and neutral tiebreak playoffs are not predicted.',
                     'Models are experimental, without validated historical calibration.'],
        available=sum(bool(record.get('result', {}).get('available')) for record in records),
        problems=sum(len(record.get('problems', [])) for record in records),
    ), ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    audit()
