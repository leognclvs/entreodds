/** Isolated UI verification. All sporting responses are mocked in this browser. */
import assert from 'node:assert/strict';
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
let details = 0;
let predictions = 0;
let finished = false;
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.hostname === '127.0.0.1' && url.port === '5175') return route.continue();
  if (!url.pathname.includes('/api/')) return route.abort();
  if (url.pathname.endsWith('/fixtures/preview-only/')) {
    details++;
    const score = details > 1 ? 2 : 1;
    return route.fulfill({ json: { fetched_at: new Date().toISOString(), stale: false, resources: {}, data: {
      match: { id: 'preview-only', status: finished ? 'finished' : 'live', home_team_name: 'Home', away_team_name: 'Away', home_score: score, away_score: 0, competition_name: 'Preview league', matchday: 1, date: '2026-11-02T22:00:00Z', live_time: '70′' },
      stats: {},
      statistics_periods: [{ period: 'ALL', groups: [{ name: 'Ataque', items: [{ key: 'totalShots', label: 'Finalizações de teste', home: details > 1 ? 17 : 12, away: 5, home_value: details > 1 ? 17 : 12, away_value: 5 }] }] }],
      lineups: [{ id: 'stable-player', player: 'preview-player', player_name: 'Preview Player', team: 'home', team_name: 'Home', is_starter: true, jersey_number: 9, goals: score, rating: details > 1 ? 8.8 : 7.2, metrics: [{ key: 'rating', label: 'Nota nesta partida', value: details > 1 ? 8.8 : 7.2 }] }],
      events: details > 1 ? [{ id: 'goal', team: 'home', minute: 70, type: 'goal', player_name: 'Preview Player', description: 'Gol de teste recebido ao vivo' }] : [],
    } } });
  }
  if (url.pathname.endsWith('/fixtures/preview-only/predict/')) {
    predictions++;
    return route.fulfill({ json: { mode: finished ? 'finished' : 'live', home_team: 'Home', away_team: 'Away', lambda_home: .3, lambda_away: .2, matches_used: { home: 5, away: 5 }, home_strength: {}, away_strength: {}, markets: [], live_context: { clock: '70′', home_score: details > 1 ? 2 : 1, away_score: 0, remaining_minutes_estimated: 20, stale: false } } });
  }
  if (url.pathname.endsWith('/livescores/')) return route.fulfill({ json: { data: [], stale: false } });
  return route.fulfill({ json: { results: [], count: 0, next: null, previous: null } });
});
try {
  await page.goto('http://127.0.0.1:5175/partidas/preview-only?aba=escalacoes');
  await page.getByRole('button', { name: 'Estatísticas de Preview Player nesta partida' }).click();
  await page.getByRole('dialog').waitFor();
  await page.waitForFunction(() => document.querySelector('dialog')?.textContent.includes('8,8'), null, { timeout: 22000 });
  assert(details >= 2);
  assert(await page.getByRole('dialog').isVisible(), 'Open player card survives polling');
  await page.getByRole('button', { name: 'Fechar estatísticas do jogador' }).click();
  await page.getByRole('button', { name: 'Eventos', exact: true }).click();
  await page.getByText('Gol de teste recebido ao vivo').waitFor();
  await page.getByRole('button', { name: 'Estatísticas', exact: true }).click();
  await page.getByText('Finalizações de teste').waitFor();
  await page.getByText('17', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Previsões', exact: true }).click();
  await page.getByText('Previsão ao vivo · 70′ · 2–0').waitFor();
  assert(predictions >= 2);
  mkdirSync('cache/live-match', { recursive: true });
  await page.screenshot({ path: 'cache/live-match/predictions.png' });
  finished = true;
  await page.getByText('Partida encerrada · 2–0').waitFor({ timeout: 22000 });
  assert.equal(await page.getByText('Gols adicionais esperados', { exact: true }).count(), 0);
  console.log('OK: polling updates score, statistics, events, open player card and forecast; final whistle removes live forecast.');
} finally { await browser.close(); }
