/** Isolated UI check; all API responses are mocked and never reach Neon. */
import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
await page.clock.install();
let probability = .65;
let requests = 0;
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const rows = ['Chapecoense', 'Mirassol'].map((name, i) => ({ team_id: String(100+i), team_name: name, position: i+1, played: 1, wins: 0, draws: 1, losses: 0, goals_for: 1, goals_against: 1, goal_diff: 0, points: 1 }));
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.includes('/api/')) return route.abort();
  if (url.pathname.endsWith('/sofascore/leagues/')) return route.fulfill({ json: { results: [{ id: 'preview', slug: 'live-probabilities', name: 'Brasileirão Série A', tournament_id: 325, season_id: 87678, season_label: '2026', country: 'Brasil', competition_format: 'liga' }], next: null } });
  if (url.pathname.endsWith('/standings/')) return route.fulfill({ json: { data: rows, stale: false } });
  if (url.pathname.endsWith('/bracket/')) return route.fulfill({ json: { data: null, stale: false } });
  if (url.pathname.endsWith('/season-probabilities/')) {
    requests++;
    return route.fulfill({ json: { available: true, live_matches: 1, simulations: 3000, remaining_matches: 1,
      columns: [{ id: 'champion', label: 'Campeão', positions: [1] }],
      teams: rows.map((r, i) => ({ team_id: r.team_id, games_remaining: 1, points_remaining: 3, points_maximum: 4, probabilities: { champion: i ? 1-probability : probability } })) } });
  }
  return route.fulfill({ json: { data: [], results: [], count: 0, next: null } });
});
try {
  await page.goto('http://127.0.0.1:5175/estatisticas/live-probabilities');
  await page.getByRole('button', { name: 'Probabilidades', exact: true }).click();
  const home = page.locator('table tbody tr').filter({ hasText: 'Chapecoense' });
  await home.getByText('65%', { exact: true }).waitFor();
  await page.getByText(/Probabilidades ao vivo/).waitFor();
  probability = .85;
  await page.clock.runFor(5100);
  await home.getByText('85%', { exact: true }).waitFor();
  probability = .15;
  await page.clock.runFor(5100);
  await home.getByText('15%', { exact: true }).waitFor();
  assert(requests >= 3, 'Probabilities refresh automatically every five seconds');
  await page.evaluate(() => document.documentElement.classList.add('dark'));
  await page.setViewportSize({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  mkdirSync('cache/live-standings', { recursive: true });
  await page.screenshot({ path: 'cache/live-standings/season-probabilities.png' });
  assert.deepEqual(errors, []);
  console.log('OK: season probabilities update every five seconds without reloading; live indicator, mobile and dark theme.');
} finally { await browser.close(); }
