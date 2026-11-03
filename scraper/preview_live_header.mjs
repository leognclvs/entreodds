/** Local UI verification with mocked fixtures. Never writes sporting data. */
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync } from 'node:fs';
import { chromium } from 'playwright';

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 768 } });
const logos = { arsenal: readFileSync('../backend-eo/data/catalog-images/teams/arsenal.e5528ede.png'), chelsea: readFileSync('../backend-eo/data/catalog-images/teams/chelsea.ede8a2a7.png') };
let requests = 0;
let showGames = true;
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (url.hostname === 'preview.invalid') return route.fulfill({ contentType: 'image/png', body: logos[url.pathname.includes('arsenal') ? 'arsenal' : 'chelsea'] });
  if (url.pathname.includes('/api/')) {
    if (url.pathname.endsWith('/livescores/')) {
      requests++;
      const fixtures = [{ id: 'preview-only', home_team_name: 'Arsenal', away_team_name: 'Chelsea', home_team_logo: 'https://preview.invalid/arsenal.png', away_team_logo: 'https://preview.invalid/chelsea.png', home_score: requests > 1 ? 3 : 2, away_score: 1, status: 'live', live_time: '67′' }, { id: 'preview-added', home_team_name: 'Chelsea', away_team_name: 'Arsenal', home_team_logo: 'https://preview.invalid/chelsea.png', away_team_logo: 'https://preview.invalid/arsenal.png', home_score: 0, away_score: 0, status: 'live', live_time: '45+3′' }];
      return route.fulfill({ json: { data: showGames ? fixtures : [], fetched_at: new Date().toISOString(), stale: false } });
    }
    return route.fulfill({ json: { results: [], count: 0, next: null, previous: null } });
  }
  return route.abort();
});
try {
  await page.goto('http://127.0.0.1:5175/');
  const nav = page.getByRole('navigation', { name: 'Jogos ao vivo' });
  await nav.waitFor();
  assert.equal(await nav.locator('a').count(), 2);
  assert.equal(await nav.locator('a').first().getAttribute('href'), '/partidas/preview-only');
  const animation = await nav.locator('.live-clock-pulse').first().evaluate(el => getComputedStyle(el).animationName);
  assert.equal(animation, 'live-clock-pulse');
  mkdirSync('cache/live-header', { recursive: true });
  await page.screenshot({ path: 'cache/live-header/desktop.png' });
  await page.waitForFunction(() => document.querySelector('nav[aria-label="Jogos ao vivo"]')?.textContent.includes('3–1'), { timeout: 22000 });
  await page.evaluate(() => document.documentElement.classList.add('dark'));
  await page.waitForTimeout(400);
  await page.screenshot({ path: 'cache/live-header/dark.png' });
  await page.setViewportSize({ width: 375, height: 667 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  await page.screenshot({ path: 'cache/live-header/mobile.png' });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  assert.equal(await nav.locator('.live-clock-pulse').first().evaluate(el => getComputedStyle(el).animationName), 'none');
  showGames = false;
  await page.waitForFunction(() => !document.querySelector('nav[aria-label="Jogos ao vivo"]'), { timeout: 22000 });
  console.log('OK: desktop, dark, mobile, link, blinking, reduced motion, score polling, and empty state.');
} finally { await browser.close(); }
