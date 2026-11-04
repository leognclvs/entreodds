/** Browser-only live scenarios. No requests or fixtures are sent to Neon. */
import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.clock.install();
let state = 'home';
let details = 0;
function match() { return { id: 'preview-live', home_team: '21845', away_team: '21982', home_team_name: 'Chapecoense', away_team_name: 'Mirassol', home_score: state === 'away' ? 0 : 1, away_score: state === 'home' ? 0 : 1, status: 'live', live_time: '28′', competition_name: 'Brasileirão Série A', matchday: 34, date: '2026-11-03T22:30:00Z' }; }
function table() {
  const game = match();
  return ['home', 'away'].map(side => {
    const home = side === 'home';
    const own = home ? game.home_score : game.away_score;
    const opponent = home ? game.away_score : game.home_score;
    const win = own > opponent, draw = own === opponent;
    return { team_id: game[`${side}_team`], team_name: game[`${side}_team_name`], position: home ? 20 : 16, played: home ? 33 : 34, wins: (home ? 4 : 9) + win, draws: (home ? 9 : 10) + draw, losses: (home ? 19 : 14) + (!win && !draw), goals_for: (home ? 32 : 37) + own, goals_against: (home ? 66 : 47) + opponent, goal_diff: (home ? -34 : -10) + own - opponent, points: (home ? 21 : 37) + (win ? 3 : draw ? 1 : 0), live: { match_id: game.id, result: win ? 'win' : draw ? 'draw' : 'loss', home_team_name: game.home_team_name, away_team_name: game.away_team_name, home_score: game.home_score, away_score: game.away_score, clock: game.live_time } };
  });
}
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.includes('/api/')) return route.abort();
  const fetched_at = await page.evaluate(() => new Date().toISOString());
  const wrap = data => ({ json: { data, fetched_at, stale: false } });
  if (url.pathname.endsWith('/sofascore/leagues/')) return route.fulfill({ json: { results: [{ id: 'preview', slug: 'live-preview', name: 'Brasileirão Série A', tournament_id: 325, season_id: 87678, season_label: '2026', country: 'Brasil', competition_format: 'liga' }], next: null } });
  if (url.pathname.endsWith('/standings/')) return route.fulfill(wrap(table()));
  if (url.pathname.endsWith('/bracket/')) return route.fulfill(wrap(null));
  if (url.pathname.endsWith('/fixtures/')) return route.fulfill(wrap([match()]));
  if (url.pathname.endsWith('/livescores/')) return route.fulfill(wrap([match()]));
  if (url.pathname.endsWith('/fixtures/preview-live/')) { details++; return route.fulfill(wrap({ match: match(), stats: null, lineups: [], events: [] })); }
  if (url.pathname.endsWith('/predict/')) return route.fulfill({ json: { mode: 'live', home_team: 'Chapecoense', away_team: 'Mirassol', matches_used: { home: 5, away: 5 }, lambda_home: .5, lambda_away: .4, home_strength: {}, away_strength: {}, markets: [], live_context: { home_score: match().home_score, away_score: match().away_score, clock: '28′', remaining_minutes_estimated: 62 } } });
  return route.fulfill({ json: { results: [], count: 0, next: null, data: [] } });
});
const tick = async () => { await page.clock.runFor(5100); await page.waitForTimeout(100); };
try {
  await page.goto('http://127.0.0.1:5175/estatisticas/live-preview');
  const home = page.locator('table tbody tr').filter({ has: page.locator('a[href="/times/21845"]') });
  const away = page.locator('table tbody tr').filter({ has: page.locator('a[href="/times/21982"]') });
  await home.waitFor();
  assert.equal(await home.locator('td').nth(3).textContent(), '5');
  assert((await home.locator('td').nth(3).getAttribute('class')).includes('text-emerald-700'));
  assert((await away.locator('td').nth(5).getAttribute('class')).includes('text-red-600'));
  assert((await home.locator('td').nth(9).getAttribute('class')).includes('text-emerald-700'));
  assert((await away.locator('td').nth(9).getAttribute('class')).includes('text-red-600'));
  assert.equal(await home.locator('td').nth(9).textContent(), '24');
  assert.equal(await home.locator('a[href="/partidas/preview-live"]').count(), 1);
  assert((await home.locator('a[href="/partidas/preview-live"]').textContent()).startsWith('1–0'));
  assert((await away.locator('a[href="/partidas/preview-live"]').textContent()).startsWith('0–1'));
  mkdirSync('cache/live-standings', { recursive: true });
  await page.screenshot({ path: 'cache/live-standings/win.png' });
  state = 'draw';
  await tick();
  assert.equal(await home.locator('td').nth(4).textContent(), '10');
  assert((await home.locator('td').nth(4).getAttribute('class')).includes('text-blue-700'));
  assert.equal(await home.locator('td').nth(9).textContent(), '22');
  await page.screenshot({ path: 'cache/live-standings/draw.png' });
  state = 'away';
  await tick();
  assert.equal(await home.locator('td').nth(5).textContent(), '20');
  assert((await home.locator('td').nth(9).getAttribute('class')).includes('text-red-600'));
  assert.equal(await away.locator('td').nth(9).textContent(), '40');
  assert((await home.locator('a[href="/partidas/preview-live"]').textContent()).startsWith('0–1'));
  assert((await away.locator('a[href="/partidas/preview-live"]').textContent()).startsWith('1–0'));
  await page.evaluate(() => document.documentElement.classList.add('dark'));
  await page.waitForTimeout(350);
  await page.screenshot({ path: 'cache/live-standings/dark.png' });
  await page.setViewportSize({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.getByRole('button', { name: 'Partidas', exact: true }).click();
  const fixture = page.locator('a[href="/partidas/preview-live"]').filter({ hasText: 'Chapecoense' });
  await fixture.waitFor();
  assert((await fixture.textContent()).includes('0 - 1'));
  assert((await fixture.textContent()).includes('28′'));
  await fixture.click();
  await page.getByText('0 - 1', { exact: true }).waitFor();
  await page.getByText('Previsão ao vivo · 28′ · 0–1', { exact: true }).waitFor();
  state = 'draw';
  await tick();
  await page.getByText('1 - 1', { exact: true }).waitFor();
  await page.getByText('Previsão ao vivo · 28′ · 1–1', { exact: true }).waitFor();
  assert(details >= 2);
  assert.deepEqual(errors, []);
  console.log('OK: live badges, win/loss/draw colors and totals, five-second table/list/detail updates, live prediction, mobile and dark theme.');
} finally { await browser.close(); }
