/** Isolated browser checks: all API traffic is mocked; no production writes. */
import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
page.setDefaultTimeout(10000);
const errors = [], analyses = [];
page.on('pageerror', error => errors.push(error.message));
await page.addInitScript(() => localStorage.setItem('eo_access_token', 'isolated-test'));
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.startsWith('/api/')) return route.abort();
  const json = data => route.fulfill({ json: data });
  if (url.pathname.endsWith('/accounts/me/')) return json({ user: 'preview', username: 'preview', name: 'Preview' });
  if (url.pathname.endsWith('/my-subscription/')) return json(null);
  if (url.pathname.endsWith('/studio/capabilities/')) return json({ features: { studio_compare: true, studio_filters: true }, staff: false });
  if (url.pathname.endsWith('/studio/options/')) {
    const competition = url.searchParams.get('competition');
    const type = url.searchParams.get('competition_type');
    const season = url.searchParams.get('season');
    const q = url.searchParams.get('q') ?? '';
    const competitions = type === 'copa' ? [{ id: 'cup', name: 'Copa teste' }] : [{ id: 'league', name: 'Liga teste' }, { id: 'cup', name: 'Copa teste' }];
    const teams = competition === 'cup' ? [{ id: 'foreign', name: 'Time estrangeiro' }] : Array.from({ length: 8 }, (_, i) => ({ id: `team-${i}`, name: `Time teste ${i + 1}` }));
    const entities = url.searchParams.get('kind') === 'competitions' ? competitions : url.searchParams.get('kind') === 'players' ? [{ id: 'player', name: 'Jogador teste' }] : teams;
    return json({ entities: entities.filter(e => e.name.toLowerCase().includes(q.toLowerCase())),
      competitions, selected_season: season, selected_competition: competition,
      seasons: ['2032/2033', '2026/2027', '2026', '2025/2026'].map(id => ({ id, name: id })), leagues: [], fixtures: [] });
  }
  if (url.pathname.endsWith('/studio/analysis/')) {
    const body = route.request().postDataJSON();
    analyses.push(body);
    return json({ profiles: body.entities.map(id => ({ id, name: id, context: body.entity_scopes?.[id]?.label, matches: 38,
      metrics: [{ key: 'goals_for', label: 'Gols marcados', average: 2, total: 76 }], series: [] })), methodology: 'Recorte aplicado.' });
  }
  return json({ results: [], data: [], count: 0, next: null });
});
try {
  await page.goto('http://127.0.0.1:5175/studio');
  const type = page.getByLabel('Tipo de campeonato', { exact: true });
  const competition = page.getByLabel('Campeonato', { exact: true });
  const season = page.getByLabel('Temporada', { exact: true });
  await type.waitFor();
  await page.waitForFunction(() => !document.querySelector('select[aria-label="Temporada"]').disabled);
  assert.deepEqual(await season.locator('option').allTextContents(), ['Todas as temporadas', '2032/2033', '2026/2027', '2026', '2025/2026']);
  await season.selectOption('2026');
  await competition.selectOption('league');
  await season.selectOption('2026/2027');
  await page.waitForFunction(() => !document.querySelector('select[aria-label="Temporada"]').disabled);
  assert.equal(await competition.inputValue(), 'league');
  await season.selectOption('2026');
  await page.getByRole('button', { name: 'Selecionar todos do recorte' }).click();
  assert.equal(await page.getByRole('button', { name: /Remover Time teste/ }).count(), 8);
  await page.getByRole('button', { name: 'Temporada inteira', exact: true }).click();
  await type.selectOption('copa');
  assert.equal(await competition.inputValue(), '');
  await page.waitForFunction(() => !document.querySelector('select[aria-label="Temporada"]').disabled);
  assert.equal(await season.inputValue(), '2026');
  await competition.selectOption('cup');
  await page.getByRole('button', { name: 'Time estrangeiro', exact: true }).click();
  assert.equal(await page.getByRole('button', { name: 'Time teste 1', exact: true }).count(), 0);
  await page.getByRole('button', { name: 'Comparar desempenho' }).click();
  await page.getByText('Recorte aplicado.').waitFor();
  assert.equal(analyses.at(-1).entities.length, 9);
  assert.equal(analyses.at(-1).last_matches, null);
  assert.equal(analyses.at(-1).competition_type, 'copa');
  assert.equal(analyses.at(-1).competition, 'cup');
  assert.equal(analyses.at(-1).entity_scopes['team-0'].competition, 'league');
  assert.equal(analyses.at(-1).entity_scopes['foreign'].competition, 'cup');
  await page.getByRole('button', { name: 'Total no recorte', exact: true }).click();
  assert.equal(await page.getByRole('cell', { name: '76', exact: true }).count(), 9);
  mkdirSync('cache/studio-filters', { recursive: true });
  await page.screenshot({ path: 'cache/studio-filters/comparison.png', fullPage: true });
  await page.getByRole('button', { name: 'Limpar filtros' }).click();
  assert.equal(await type.inputValue(), '');
  assert.equal(await competition.inputValue(), '');
  await page.waitForFunction(() => !document.querySelector('select[aria-label="Temporada"]').disabled);
  assert.equal(await season.inputValue(), '');
  assert.equal(await page.getByRole('button', { name: /Remover Time teste/ }).count(), 8);
  await page.getByRole('button', { name: 'Jogadores', exact: true }).click();
  await page.getByRole('button', { name: 'Jogador teste', exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: /Remover Time teste/ }).count(), 0);
  await page.getByRole('button', { name: 'Campeonatos', exact: true }).click();
  await season.selectOption('2026/2027');
  await page.getByRole('button', { name: 'Selecionar todos do recorte' }).click();
  await page.getByRole('button', { name: 'Temporada inteira', exact: true }).click();
  await page.getByRole('button', { name: 'Comparar desempenho' }).click();
  await page.getByText('Recorte aplicado.').waitFor();
  assert.equal(analyses.at(-1).kind, 'competitions');
  assert.equal(analyses.at(-1).entities.length, 2);
  assert.equal(analyses.at(-1).entity_scopes.league.season, '2026/2027');
  await page.getByRole('button', { name: 'Times', exact: true }).click();
  await page.screenshot({ path: 'cache/studio-filters/desktop.png', fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.screenshot({ path: 'cache/studio-filters/mobile.png', fullPage: true });
  assert.deepEqual(errors, []);
  console.log('OK: shared seasons, scoped teams, unlimited selection, whole seasons, cross-competition scopes, totals, league comparison, reset and mobile.');
} catch (error) {
  console.log('Browser errors:', errors);
  console.log('Page:', (await page.locator('body').innerText()).slice(0, 1800));
  throw error;
} finally { await browser.close(); }
