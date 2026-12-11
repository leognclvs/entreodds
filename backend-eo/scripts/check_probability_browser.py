"""Check all supported season probability screens on the local application."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    output = Path(__file__).resolve().parents[1] / 'data'
    results = []
    slugs = ['premier-league-2627', 'serie-a', 'bundesliga-2627', 'brasileirao-serie-b-2026', 'paranaense-2026', 'paulista-a1-2026', 'primeira-liga-2627']
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport=dict(width=1440, height=1000))
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        for slug in slugs:
            page.goto(f'http://127.0.0.1:5173/estatisticas/{slug}')
            button = page.get_by_role('button', name='Probabilidades', exact=True)
            button.wait_for(timeout=30000)
            with page.expect_response(lambda response: f'/leagues/{slug}/season-probabilities/' in response.url, timeout=60000) as pending:
                button.click()
            response = pending.value
            data = response.json()
            page.wait_for_timeout(300)
            result = dict(slug=slug, status=response.status, available=data.get('available'), remaining=data.get('remaining_matches'),
                          table_visible=page.get_by_role('columnheader', name='Campeão', exact=True).first.is_visible(),
                          page_errors=list(errors), overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth'))
            results.append(result)
            if slug in ('brasileirao-serie-b-2026', 'paranaense-2026'):
                page.screenshot(path=str(output / f'probabilities-{slug}.png'), full_page=True)
            print(json.dumps(result), flush=True)
        # Inject an extreme Monte Carlo sample without a proof. The future tie
        # must remain >99.9%, even if all 3,000 draws selected the same winner.
        def sampled_extreme(route):
            response = route.fetch()
            data = response.json()
            data['tie_results'] = {}
            data['rounds'] = [dict(id='F', name='Final', ties=['future'])]
            data['ties'] = {'future': [dict(first='Clube A', second='Clube B', probability=1, advance_first=1)]}
            data['simulations'] = 3000
            for team in data['teams']:
                team['certainties'] = {}
            route.fulfill(response=response, json=data)
        page.route('**/leagues/paranaense-2026/season-probabilities/', sampled_extreme)
        page.goto('http://127.0.0.1:5173/estatisticas/paranaense-2026')
        page.get_by_role('button', name='Probabilidades', exact=True).click()
        label = page.get_by_text('>99,9% Clube A avança', exact=True)
        label.wait_for(timeout=60000)
        results.append(dict(regression='sampled_extreme_is_not_certainty', passed=label.is_visible()))
        browser.close()
    (output / 'probabilities-browser-review.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
