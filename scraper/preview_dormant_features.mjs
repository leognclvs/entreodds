/** Isolated frontend verification: no calls reach the backend or Neon. */
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1366, height: 900 } });
const errors = [], calls = [];
page.on('pageerror', error => errors.push(error.message));
await page.addInitScript(() => localStorage.setItem('eo_access_token', 'isolated-test'));
const profile = { user: 'audit-user', email: 'admin@entreodds.local', username: 'audit', name: 'Audit', bio: '', avatar: null, banner: null, country: 'Brasil', visibility: 'public', social_links: {}, is_bot: false, created_at: '2026-01-01T00:00:00Z' };
const product = { id: 'cash', name: 'Relatório de futebol', category: 'digital', status: 'ativo', real_price: '20.00', tackle_price: 30, stock: -1, access_grant_type: null, access_grant_bolao: null };
await page.route('**/*', route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.includes('/api/')) return route.abort();
  calls.push(url.pathname);
  if (url.pathname.endsWith('/accounts/me/') || url.pathname.includes('/accounts/profiles/')) return route.fulfill({ json: profile });
  if (url.pathname.endsWith('/my-subscription/')) return route.fulfill({ json: null });
  if (url.pathname.endsWith('/billing/plans/')) return route.fulfill({ json: { results: [{ id: 'premium', slug: 'premium', name: 'Premium', price_cents: 2000, features: ['advanced_statistics', 'create_bolao', 'exclusive_pools', 'strategy_simulator', 'bet_journal'].map((key, i) => ({ id: String(i), feature_key: key, enabled: true, limit_value: null })) }] } });
  if (url.pathname.endsWith('/billing/products/')) return route.fulfill({ json: { results: url.searchParams.has('status') ? [product, { ...product, id: 'pool', name: 'Produto de bolão', access_grant_type: 'bolao' }, { ...product, id: 'tokens', name: 'Somente Tackle', real_price: null }] : [product], next: null } });
  if (url.pathname.includes('/social/stats/')) return route.fulfill({ json: { total_predictions: 10, wins: 5, losses: 5, roi: 1, profit_units: 20, xp: 100, level: 2, reputation: 50, reputation_category: 'prata' } });
  if (url.pathname.includes('/liga/posicao-atual/')) return route.fulfill({ status: 404, json: { detail: 'Sem grupo.' } });
  if (url.pathname.endsWith('/sofascore/fixtures/guard-test/')) return route.fulfill({ json: { data: { match: { id: 'guard-test', home_team_name: 'Casa', away_team_name: 'Visitante', home_team: '1', away_team: '2', status: 'scheduled', date: '2040-01-01T20:00:00Z', competition_name: 'Campeonato' }, stats: null, lineups: [], events: [] }, stale: false } });
  if (url.pathname.endsWith('/predict/')) return route.fulfill({ json: { mode: 'prematch', home_team: 'Casa', away_team: 'Visitante', lambda_home: 1.5, lambda_away: 1, matches_used: { home: 5, away: 5 }, markets: [{ id: '1x2', name: 'Resultado Final', category: 'resultado', outcomes: [{ label: 'Casa', probability: .5, fair_odd: 2 }, { label: 'Empate', probability: .3, fair_odd: 3.33 }, { label: 'Visitante', probability: .2, fair_odd: 5 }] }] } });
  return route.fulfill({ json: { results: [], count: 0, next: null, data: [], config: {} } });
});
try {
  for (const path of ['/bolao/old', '/boloes/criar', '/admin/boloes']) {
    await page.goto(`http://127.0.0.1:5175${path}`);
    await page.getByText('Esta página não existe.', { exact: true }).waitFor();
  }
  await page.goto('http://127.0.0.1:5175/admin/loja');
  await page.getByRole('button', { name: 'Produtos', exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Economia', exact: true }).count(), 0);
  assert.equal(await page.locator('a[href="/admin/boloes"]').count(), 0);
  await page.getByRole('button', { name: 'Novo Produto', exact: true }).click();
  assert.equal(await page.getByText(/Preço em Tackle/).count(), 0);
  assert.equal(await page.locator('option[value="bolao"]').count(), 0);
  await page.goto('http://127.0.0.1:5175/configuracoes?tab=carteira');
  await page.getByRole('button', { name: 'Perfil', exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Carteira', exact: true }).count(), 0);
  await page.goto('http://127.0.0.1:5175/premium');
  await page.getByText('advanced statistics', { exact: false }).waitFor();
  for (const text of ['create bolao', 'exclusive pools', 'strategy simulator', 'bet journal']) assert.equal(await page.getByText(text, { exact: false }).count(), 0);
  await page.goto('http://127.0.0.1:5175/loja');
  await page.getByText('Relatório de futebol', { exact: true }).waitFor();
  assert.equal(await page.getByText(/Tackle/).count(), 0);
  assert.equal(await page.getByText('Produto de bolão', { exact: true }).count(), 0);
  await page.goto('http://127.0.0.1:5175/partidas/guard-test?aba=previsoes');
  await page.getByText('Resultado Final', { exact: true }).waitFor();
  await page.getByText('50.0%', { exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Palpitar', exact: true }).count(), 0);
  assert.equal(await page.getByText('Confiança', { exact: true }).count(), 0);
  await page.goto('http://127.0.0.1:5175/comunidade');
  await page.getByRole('button', { name: 'Ranking', exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Bolões', exact: true }).count(), 0);
  await page.goto('http://127.0.0.1:5175/perfil/audit');
  await page.getByRole('heading', { name: 'Audit', exact: true }).waitFor();
  assert.equal(await page.getByText('ROI', { exact: true }).count(), 0);
  assert.equal(await page.getByText('Lucro (un.)', { exact: true }).count(), 0);
  assert.equal(calls.filter(path => /\/calculators\/|\/boloes\/|\/my-wallet\//.test(path)).length, 0);
  assert.deepEqual(errors, []);
  console.log('OK: archived routes blocked, menus and financial UI hidden, safe Premium/shop retained, sports predictions available, no dormant API requests.');
} finally { await browser.close(); }
