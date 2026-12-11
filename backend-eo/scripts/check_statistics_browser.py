"""Render all active statistics pages on the local development server."""
import asyncio
import json
from pathlib import Path
from urllib.request import urlopen

from playwright.async_api import async_playwright


async def main():
    leagues = []
    url = 'http://127.0.0.1:8000/api/sofascore/leagues/'
    while url:
        with urlopen(url) as response:
            result = json.load(response)
        leagues.extend(result['results'])
        url = result['next']
    output = Path(__file__).resolve().parents[1] / 'data'
    records = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        queue = asyncio.Queue()
        for league in leagues:
            queue.put_nowait(league)

        async def worker():
            page = await browser.new_page(viewport=dict(width=1440, height=1000))
            while not queue.empty():
                league = queue.get_nowait()
                errors = []
                def error_listener(exc):
                    errors.append(str(exc))
                page.on('pageerror', error_listener)
                try:
                    await page.goto(f"http://127.0.0.1:5173/estatisticas/{league['slug']}")
                    await page.get_by_role('heading', name=league['name'], exact=True).wait_for(timeout=30000)
                    await page.wait_for_load_state('networkidle', timeout=30000)
                    snapshot = await page.evaluate('''() => ({
                        broken_images: Array.from(document.images).filter(i => i.complete && i.naturalWidth === 0).map(i => i.src),
                        horizontal_overflow: document.documentElement.scrollWidth > innerWidth,
                        alerts: Array.from(document.querySelectorAll('[role=alert]')).map(e => e.textContent),
                        links: document.querySelectorAll('a[href^="/times/"],a[href^="/partidas/"],a[href^="/jogadores/"]').length,
                        collection: Array.from(document.querySelectorAll('p')).filter(e => e.textContent.includes('Dados coletados em')).map(e => e.textContent)
                    })''')
                    if league['tournament_id'] in (17, 325, 7, 373):
                        await page.screenshot(path=str(output / f"statistics-{league['slug']}.png"), full_page=True)
                    records.append(dict(slug=league['slug'], errors=errors, **snapshot))
                except Exception as exc:
                    records.append(dict(slug=league['slug'], errors=errors + [str(exc)]))
                page.remove_listener('pageerror', error_listener)
                print(league['slug'], 'OK' if not records[-1]['errors'] else 'ERROR', flush=True)
            await page.close()

        await asyncio.gather(worker(), worker(), worker())
        page = await browser.new_page(viewport=dict(width=390, height=844), is_mobile=True)
        await page.goto('http://127.0.0.1:5173/estatisticas/premier-league-2627')
        await page.wait_for_load_state('networkidle')
        await page.get_by_role('button', name='Artilheiros', exact=True).click()
        await page.wait_for_timeout(500)
        mobile = await page.evaluate('''() => ({horizontal_overflow:document.documentElement.scrollWidth > innerWidth, scorer_links:document.querySelectorAll('a[href^="/jogadores/"]').length})''')
        await page.screenshot(path=str(output / 'statistics-mobile.png'), full_page=True)
        await browser.close()
    result = dict(pages=records, mobile=mobile)
    (output / 'statistics-browser.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(pages=len(records), errors=sum(bool(r['errors']) for r in records), mobile=mobile)))


if __name__ == '__main__':
    asyncio.run(main())
