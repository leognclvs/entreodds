"""Read-only, bounded checks of public Olympic sources. Does not load Django.

No authentication, challenge handling, retries, provider activation or database writes.
Raw responses stay in .collector; the small evidence report can be reviewed in docs.
Dependencies: requests; pypdf for the PDF text-layer checks.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import time
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [
    ('odf-paris', 'documentation', 'paris-2024', 'https://odf.olympictech.org/2024-Paris/paris_2024_OG.htm', 'Paris 2024'),
    ('odf-milano', 'documentation', 'milano-cortina-2026', 'https://odf.olympictech.org/2026-MiCo/mico_2026_OG.htm', 'Milano Cortina 2026'),
    ('athletics-100m', 'results', 'paris-2024', 'https://worldathletics.org/results/olympic-games/2024/the-xxxiii-olympic-games-7153115/men/100-metres/final/result', 'LYLES'),
    ('aquatics-index', 'results-index', 'paris-2024', 'https://www.worldaquatics.com/competitions/2943/olympic/info', 'Swimming Results Report'),
    ('swimming-report', 'results-pdf', 'paris-2024', 'https://resources.fina.org/fina/document/2024/10/03/fbd120cc-9c34-4a55-ac29-ad778d159b0e/Paris-2024-Swimming-Results-Report.pdf', 'Swimming'),
    ('volleyball-event', 'results', 'paris-2024', 'https://en.volleyballworld.com/volleyball/competitions/volleyball-olympic-games-paris-2024', 'Italy'),
    ('gymnastics-index', 'results-index', 'paris-2024', 'https://www.gymnastics.sport/site/events/detail.php?id=17041&type=sport', 'Results'),
    ('isu-index', 'results-index', 'milano-cortina-2026', 'https://www.isuresults.com/results/season2526/owg2026/', 'Men Single Skating'),
    ('isu-men', 'results', 'milano-cortina-2026', 'https://www.isuresults.com/results/season2526/owg2026/CAT001RS.htm', 'Points'),
    ('isu-team', 'results', 'milano-cortina-2026', 'https://www.isuresults.com/results/season2526/owg2026/TEC001RS.htm', 'Team'),
    ('iihf-schedule', 'results', 'milano-cortina-2026', 'https://www.iihf.com/en/events/2026/olympic-m/schedule', 'SVK'),
    ('fis-alpine', 'results', 'milano-cortina-2026', 'https://www.fis-ski.com/DB/general/results.html?raceid=127540&sectorcode=AL', 'SHIFFRIN'),
    ('curling-event', 'results-index', 'milano-cortina-2026', 'https://worldcurling.org/events/olympics/', '2026'),
    ('curling-results', 'results', 'milano-cortina-2026', 'https://livescores.worldcurling.org/og/aspnet/current?EventID=0', '2026'),
    ('coni-medals', 'medal-table', 'milano-cortina-2026', 'https://www.coni.it/en/italia-team/medals-milano-cortina-2026.html', 'Norway'),
    ('ioc-results-paris', 'results-index', 'paris-2024', 'https://www.olympics.com/en/olympic-games/paris-2024/results', 'Paris'),
    ('ioc-results-milano', 'results-index', 'milano-cortina-2026', 'https://www.olympics.com/en/olympic-games/milano-cortina-2026/results', 'Milano'),
    ('olympedia-paris', 'historical-index', 'paris-2024', 'https://www.olympedia.org/editions/63/result', 'Paris 2024'),
    ('olympedia-milano', 'historical-index', 'milano-cortina-2026', 'https://www.olympedia.org/editions/72/result', '2026'),
    ('pa-coverage', 'vendor-documentation', 'paris-2024', 'https://olympics.pressassociation.io/docs/coverage', '2024'),
    ('pa-faq', 'vendor-documentation', 'multiple', 'https://olympics.pressassociation.io/docs/general-faqs', 'brackets'),
    ('sportradar-coverage', 'vendor-documentation', 'multiple', 'https://developer.sportradar.com/more-sports/reference/olympic-medals-overview', 'Curling'),
    ('gymnastics-report', 'results-pdf', 'paris-2024', 'https://www.gymnastics.sport/asset.php?id=fidb_16652', 'Gymnastics'),
    ('athletics-tokyo', 'results', 'tokyo-2020', 'https://worldathletics.org/results/olympic-games/2021/the-xxxii-olympic-games-7132391/men/100-metres/final/result', 'JACOBS'),
    ('isu-beijing', 'results', 'beijing-2022', 'https://www.isuresults.com/events/owg2022_Men.htm', 'CHEN'),
    ('gracenote-offer', 'vendor-documentation', 'multiple', 'https://www.nielsen.com/solutions/content-metadata/global-sports-events/', 'Olympic'),
    ('pa-winter-offer', 'vendor-documentation', 'milano-cortina-2026', 'https://pressassociation.com/what-we-do/data/sports-data', 'Milano'),
    ('odf-terms', 'documentation-terms', 'multiple', 'https://odf.olympictech.org/index.htm', 'ODF'),
]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.rows, self.links = [], [], []
        self.row = self.cell = self.link = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('script', 'style'):
            self.skip += 1
        if tag == 'tr':
            self.finish_row()
            self.row = []
        if tag in ('td', 'th'):
            self.finish_cell()
            self.cell = []
        if tag == 'a' and attrs.get('href'):
            self.link = [attrs['href'], []]

    def handle_data(self, value):
        if self.skip:
            return
        text = ' '.join(value.split())
        if not text:
            return
        self.text.append(text)
        if self.cell is not None:
            self.cell.append(text)
        if self.link is not None:
            self.link[1].append(text)

    def finish_cell(self):
        if self.cell is not None:
            if self.row is not None:
                self.row.append(' '.join(self.cell))
            self.cell = None

    def finish_row(self):
        self.finish_cell()
        if self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        if tag in ('td', 'th'):
            self.finish_cell()
        if tag == 'tr':
            self.finish_row()
        if tag == 'a' and self.link is not None:
            self.links.append({'href': self.link[0], 'text': ' '.join(self.link[1])})
            self.link = None


def inspect(source, cache):
    key, resource_type, edition, url, marker = source
    record = dict(id=key, resource_type=resource_type, edition=edition, url=url,
                  checked_at=datetime.now(timezone.utc).isoformat(), live_verified=False)
    started = time.monotonic()
    try:
        with requests.get(url, timeout=(10, 25), stream=True,
                          headers={'User-Agent': 'EntreOdds-source-audit/1.0 (one-off public source research)'}) as response:
            record.update(status=response.status_code, final_url=response.url,
                          content_type=response.headers.get('content-type', ''))
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 12 * 1024 * 1024:
                    raise ValueError('Response exceeds the 12 MiB research limit')
                chunks.append(chunk)
            body = b''.join(chunks)
            record.update(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
            suffix = '.pdf' if body.startswith(b'%PDF') else '.html'
            (cache / f'{key}{suffix}').write_bytes(body)
            if response.status_code == 200 and suffix == '.pdf':
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(body))
                text = ' '.join(page.extract_text() or '' for page in reader.pages[:4])
                record.update(pdf_pages=len(reader.pages), text_layer=bool(text.strip()), marker_found=marker.casefold() in text.casefold())
            elif response.status_code == 200:
                page = Page()
                page.feed(body.decode(response.encoding or 'utf-8', errors='replace'))
                text = ' '.join(page.text)
                record.update(marker_found=marker.casefold() in text.casefold(), html_table_rows=len(page.rows))
                if resource_type == 'documentation':
                    record['dictionary_rows'] = [row for row in page.rows if any('Dictionary' in cell for cell in row)]
                if resource_type == 'results':
                    record['sample_table_rows'] = [row for row in page.rows if len(row) >= 4 and row[0].strip().isdigit()][:3]
                if resource_type.endswith('index'):
                    record['result_links'] = [dict(text=link['text'], url=urljoin(response.url, link['href']))
                                              for link in page.links if any(w in link['text'].lower() for w in ('result', 'score', 'standing'))][:12]
    except Exception as exc:
        record['error'] = f'{type(exc).__name__}: {exc}'
    record['elapsed_seconds'] = round(time.monotonic() - started, 2)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='*', help='Source IDs for a smaller follow-up')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/olimpiadas/auditoria-fontes-2026-11-04.json')
    args = parser.parse_args()
    cache = ROOT / '.collector/olympics-source-audit'
    cache.mkdir(parents=True, exist_ok=True)
    records = []
    for source in SOURCES:
        if args.only and source[0] not in args.only:
            continue
        record = inspect(source, cache)
        records.append(record)
        print(f"{record['id']}: HTTP {record.get('status', '?')}; marker={record.get('marker_found')}; error={record.get('error', '')}", flush=True)
        time.sleep(1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Follow-ups retain the other evidence records instead of replacing the full audit.
    previous = json.loads(args.output.read_text(encoding='utf-8'))['sources'] if args.output.exists() else []
    merged = {record['id']: record for record in previous}
    merged.update({record['id']: record for record in records})
    args.output.write_text(json.dumps({'scope': 'One public sample per source; not a live-feed, completeness or licence certification.',
                                      'sources': list(merged.values())}, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
