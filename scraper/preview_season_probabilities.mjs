/** Browser-only fixtures; no sporting data is written to any database. */
import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
let unavailable = false;
let forecastCalls = 0;
const teams = ['Novorizontino', 'Juventude', 'Vila Nova', 'Criciúma'];
const standings = teams.map((name, i) => ({ team_id: String(i+1), team_name: name, position: i+1, played: 36, wins: 19-i, draws: 10, losses: 7+i, goals_for: 64-i*5, goals_against: 31+i, goal_diff: 33-i*6, points: 67-i*2 }));
const columns = [{ id: 'champion', label: 'Campeão', positions: [1] }, { id: 'promotion', label: 'Acesso direto', positions: [1,2] }, { id: 'playoff', label: 'Playoffs de acesso', positions: [3,4,5,6] }, { id: 'drop', label: 'Rebaixamento direto', positions: [17,18,19,20] }];
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.includes('/api/')) return route.abort();
  if (url.pathname.endsWith('/sofascore/leagues/')) return route.fulfill({ json: { results: [{ id: 'preview', name: 'Brasileirão Série B', country: 'Brasil', slug: 'preview-league', tournament_id: 390, season_id: 89840, season_label: '2026', competition_format: 'liga' }], next: null } });
  if (url.pathname.endsWith('/standings/')) return route.fulfill({ json: { data: standings, fetched_at: new Date().toISOString(), stale: false } });
  if (url.pathname.endsWith('/season-probabilities/')) {
    forecastCalls++;
    return route.fulfill({ json: unavailable ? { available: false, reason: 'Histórico incompleto de teste.' } : { available: true, columns, teams: standings.map((s, i) => ({ team_id: s.team_id, probabilities: { champion: [.5,.3,.15,.05][i], promotion: [1,.7,.3,.2][i], playoff: .4, drop: i === 3 ? 1 : 0 }, certainties: i === 0 ? { promotion: { value: 1, best_position: 1, worst_position: 2, reason: 'Posição final entre 1º e 2º.' }, drop: { value: 0, best_position: 1, worst_position: 2, reason: 'Posição final entre 1º e 2º.' } } : {} })), simulations: 3000, remaining_matches: 20, fetched_at: new Date().toISOString(), notes: ['Playoffs indicam a chance de disputar a repescagem; não a chance de vencê-la.'] } });
  }
  if (/\/(fixtures|top-scorers|topscorers)\/$/.test(url.pathname)) return route.fulfill({ json: { data: [] } });
  if (url.pathname.endsWith('/bracket/')) return route.fulfill({ json: { data: null } });
  return route.fulfill({ json: { results: [], count: 0, next: null, data: [] } });
});
try {
  await page.goto('http://127.0.0.1:5175/estatisticas/preview-league');
  await page.getByRole('columnheader', { name: 'Pts', exact: true }).waitFor();
  assert.equal(forecastCalls, 0, 'Simulation is requested only when needed');
  await page.getByRole('button', { name: 'Probabilidades', exact: true }).click();
  await page.getByRole('columnheader', { name: 'Campeão', exact: true }).waitFor();
  assert.equal(await page.getByRole('columnheader', { name: 'Pts', exact: true }).count(), 0);
  await page.getByText('50%', { exact: true }).waitFor();
  assert.equal(await page.getByText('0%', { exact: true }).count(), 1);
  assert.equal(await page.getByText('100%', { exact: true }).count(), 1);
  assert.equal(await page.getByText('>99,9%', { exact: true }).count(), 1);
  assert.equal(await page.getByText('<0,1%', { exact: true }).count(), 2);
  assert((await page.getByText('100%', { exact: true }).getAttribute('title')).includes('Matematicamente comprovado'));
  assert.equal(await page.getByRole('columnheader', { name: 'Playoffs de acesso', exact: true }).count(), 1);
  assert.equal(await page.locator('table a[href="/times/1"]').textContent(), 'NNovorizontino');
  mkdirSync('cache/season-probabilities', { recursive: true });
  await page.screenshot({ path: 'cache/season-probabilities/desktop.png' });
  await page.evaluate(() => document.documentElement.classList.add('dark'));
  await page.waitForTimeout(350);
  await page.screenshot({ path: 'cache/season-probabilities/dark.png' });
  await page.setViewportSize({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.screenshot({ path: 'cache/season-probabilities/mobile.png' });
  await page.getByRole('button', { name: 'Pontos e resultados', exact: true }).click();
  await page.getByRole('columnheader', { name: 'Pts', exact: true }).waitFor();
  unavailable = true;
  await page.reload();
  await page.getByRole('button', { name: 'Probabilidades', exact: true }).click();
  await page.getByText('Histórico incompleto de teste.').waitFor();
  console.log('OK: toggle, dynamic zones, percentages, team link, dark/mobile layout, and unavailable state.');
} finally { await browser.close(); }
