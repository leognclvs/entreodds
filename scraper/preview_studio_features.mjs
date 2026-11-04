/** Browser checks with isolated API fixtures: never reaches Neon or the production backend. */
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
const browser = await chromium.launch({headless: true});
const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
const errors = [], requests = [];
page.on('pageerror', e => errors.push(e.message));
await page.addInitScript(() => localStorage.setItem('eo_access_token', 'isolated-test'));
let premium = true, staff = true, publicLeague = false;
let studies = [], watches = [], rounds = [];
const profile = {user: 'studio-user', email: 'admin@entreodds.local', username: 'studio', name: 'Studio', bio: '', visibility: 'public', is_bot: false};
const features = ['studio_compare', 'studio_filters', 'studio_scenarios', 'studio_saved', 'studio_reports', 'studio_charts', 'studio_alerts', 'premium_editorial'];
const config = {kind: 'teams', entities: ['home'], venue: 'all', period: 'ALL', metric: 'goals_for', last_matches: 20, min_minutes: 0, rolling_window: 5};
const game = {id: 'game', home_team_name: 'Mandante', away_team_name: 'Visitante', date: '2026-11-20T20:00:00Z'};
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.startsWith('/api/')) return route.abort();
  const path = url.pathname, method = route.request().method();
  requests.push(path);
  const body = method === 'POST' || method === 'PUT' ? route.request().postDataJSON() : {};
  const json = data => route.fulfill({json: data});
  if (path.endsWith('/accounts/me/')) return json(profile);
  if (path.endsWith('/my-subscription/')) return json(null);
  if (path.endsWith('/studio/capabilities/')) return json({features: Object.fromEntries(features.map(k => [k, premium])), staff, league_enabled: publicLeague});
  if (path.endsWith('/studio/options/')) return json({entities: [{id: 'home', name: 'Mandante'}, {id: 'away', name: 'Visitante'}], competitions: [{id: 'competition', name: 'Campeonato'}], seasons: [{id: 'season', name: '2026'}], leagues: [{slug: 'league', name: 'Campeonato 2026'}], fixtures: [game]});
  if (path.endsWith('/studio/analysis/')) return json({profiles: [{id: 'home', name: 'Mandante', matches: 3, metrics: [{key: 'goals_for', label: 'Gols marcados', average: 2, total: 6, samples: 3}], series: [1, 2, 3].map((value, i) => ({date: `2026-11-0${i+1}T20:00:00Z`, value, moving_average: 1+i/2}))}], methodology: 'Métricas ausentes não entram como zero.'});
  if (path.endsWith('/studio/studies/')) {if (method === 'POST') studies.push({id: 'study', ...body}); return json(method === 'GET' ? {results: studies} : studies.at(-1));}
  if (path.includes('/studio/studies/')) {studies = []; return route.fulfill({status: 204});}
  if (path.endsWith('/studio/watches/')) {if (method === 'POST') watches.push({id: 'watch', ...body}); return json(method === 'GET' ? {results: watches} : watches.at(-1));}
  if (path.endsWith('/studio/notices/')) return json({results: [{id: 'notice', title: 'Partida encerrada', body: 'Mandante × Visitante', target: '/partidas/123', read_at: null}]});
  if (path.endsWith('/studio/report/')) return route.fulfill({body: url.searchParams.get('export') === 'html' ? '<!doctype html><title>Relatório</title><p>Estudo próprio</p>' : 'Perfil,Média\nMandante,2', contentType: url.searchParams.get('export') === 'html' ? 'text/html' : 'text/csv'});
  if (path.endsWith('/studio/scenario/')) {assert.deepEqual(body.scores.game, [2, 0]); return json({available: true, columns: [{id: 'champion', label: 'Campeão'}], teams: [{team_id: 'home', probabilities: {champion: .75}}], table: [{team_id: 'home', team_name: 'Mandante', position: 1, points: 3, played: 1}]});}
  if (path.endsWith('/studio/rounds/')) {
    if (method === 'POST') rounds.push({id: 'round', title: body.title, month: 202611, published: body.published, status: 'ativa', fixtures: [{id: 'fixture', catalog_id: 'game', match_id: '123', home: 'Mandante', away: 'Visitante', date: game.date, locked: false, entry: null}]});
    return json(method === 'GET' ? rounds : rounds.at(-1));
  }
  if (path.endsWith('/standings/')) return json({weekly: [], monthly: [], badges: [], groups: [], history: [], division: null});
  if (path.endsWith('/predictions/')) return json([]);
  if (path.endsWith('/studio/entries/')) {rounds[0].fixtures[0].entry = {...body, points: null}; return json({id: 'entry', points: null});}
  return json({results: [], count: 0, data: [], next: null, config: {}});
});
try {
  await page.goto('http://127.0.0.1:5175/estudio');
  await page.getByRole('button', {name: 'Mandante', exact: true}).click();
  await page.getByRole('button', {name: 'Comparar desempenho'}).click();
  await page.getByText('Gols marcados', {exact: true}).waitFor();
  assert.equal(await page.getByRole('img', {name: /Série temporal/}).count(), 1);
  await page.getByRole('textbox', {name: 'Nome do painel'}).fill('Meu estudo');
  await page.getByRole('button', {name: 'Salvar painel'}).click();
  await page.getByRole('status').filter({hasText: 'Painel salvo'}).waitFor();
  const download = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Baixar CSV'}).click();
  assert.equal((await download).suggestedFilename(), 'estudo-entreodds.csv');
  await page.getByRole('button', {name: 'Painéis', exact: true}).click();
  await page.getByRole('heading', {name: 'Meu estudo'}).waitFor();
  await page.getByRole('button', {name: 'Abrir', exact: true}).click();
  await page.getByRole('button', {name: 'Cenários', exact: true}).click();
  await page.getByLabel('Campeonato do cenário').selectOption('league');
  await page.getByRole('spinbutton', {name: 'Mandante: gols simulados'}).fill('2');
  await page.getByRole('spinbutton', {name: 'Visitante: gols simulados'}).fill('0');
  await page.getByRole('button', {name: 'Calcular cenário'}).click();
  await page.getByText('75%', {exact: true}).waitFor();
  await page.getByRole('button', {name: 'Alertas', exact: true}).click();
  await page.getByRole('button', {name: /Acompanhar Mandante/}).click();
  await page.getByRole('status').filter({hasText: 'Acompanhamento criado'}).waitFor();
  await page.goto('http://127.0.0.1:5175/admin/liga');
  await page.getByRole('heading', {name: 'Preparar rodada'}).waitFor();
  await page.getByLabel('Título da rodada').fill('Rodada semanal');
  await page.getByLabel('Mês da Liga').fill('2026-11');
  await page.getByLabel('Campeonato dos jogos').selectOption('league');
  await page.getByLabel(/Mandante × Visitante/).check();
  await page.getByLabel('Publicar rodada', {exact: true}).check();
  await page.getByRole('button', {name: 'Criar rodada'}).click();
  await page.getByRole('spinbutton', {name: 'Palpite Mandante'}).fill('2');
  await page.getByRole('spinbutton', {name: 'Palpite Visitante'}).fill('1');
  await page.getByRole('button', {name: 'Salvar', exact: true}).click();
  await page.getByText('Aguardando resultado final').waitFor();
  premium = false; staff = false;
  await page.goto('http://127.0.0.1:5175/estudio');
  await page.getByRole('heading', {name: 'Seu estúdio de futebol'}).waitFor();
  await page.goto('http://127.0.0.1:5175/comunidade');
  await page.getByRole('button', {name: 'Liga', exact: true}).click();
  await page.getByText(/A nova Liga está em preparação/).waitFor();
  assert.equal(requests.filter(p => /\/calculators\/|\/boloes\/|\/my-wallet\//.test(p)).length, 0);
  assert.deepEqual(errors, []);
  console.log('Estúdio e Liga: comparação, séries, painéis, relatório, cenários, alertas, admin, prazo e acesso verificados.');
} finally {await browser.close();}
