/** Only navigate public Premier League UI and observe its own JSON responses. */
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync } from 'node:fs';

const interactive = process.argv.includes('--interactive');
mkdirSync('cache/passive/browser-profile', { recursive: true });
const browser = await chromium.launchPersistentContext('cache/passive/browser-profile', { headless: !interactive, viewport: { width: 1365, height: 1000 }, locale: 'en' });
const page = browser.pages()[0] || await browser.newPage();
const output = new Map();
const pending = new Set();
page.on('response', response => {
  const found = /\/api\/v1(\/unique-tournament\/17\/season\/96668\/[^?#]*)/.exec(response.url());
  if (!found || response.status() !== 200) return;
  const task = response.json().then(data => output.set(found[1], data)).catch(() => {});
  pending.add(task); task.finally(() => pending.delete(task));
});
try {
  const response = await page.goto('https://www.sofascore.com/football/tournament/england/premier-league/17', { waitUntil: 'domcontentloaded', timeout: 45000 });
  console.log('Public league HTTP', response.status());
  if ([403, 429].includes(response.status())) throw new Error('Blocked; stopping.');
  await page.waitForTimeout(5000);
  console.log('Page title:', await page.title());
  if (interactive && !await page.locator('#__NEXT_DATA__').count()) {
    console.log('Aguardando a verificação humana no navegador aberto (até 15 minutos).');
    await page.locator('#__NEXT_DATA__').waitFor({ state: 'attached', timeout: 900000 });
  }
  if (!await page.locator('#__NEXT_DATA__').count()) {
    mkdirSync('cache/passive', { recursive: true });
    await page.screenshot({ path: 'cache/passive/premier-unavailable.png', fullPage: false });
    throw new Error('Public page did not deliver the expected document; stopping.');
  }
  const props = await page.locator('#__NEXT_DATA__').textContent().then(t => JSON.parse(t).props.pageProps);
  if (props.uniqueTournament?.id !== 17 || props.info?.season?.id !== 96668) throw new Error('Unauthorized season.');
  console.log('Buttons:', await page.getByRole('button').allTextContents());
  console.log('Selects:', await page.locator('select').count());
  console.log('Comboboxes:', await page.getByRole('combobox').allTextContents());
  for (let round = 1; round <= 38; round++) {
    if (output.has(`/unique-tournament/17/season/96668/events/round/${round}`)) continue;
    const select = page.getByRole('combobox').filter({ hasText: /^Round \d+$/ }).first();
    await select.click();
    const option = page.getByRole('option', { name: `Round ${round}`, exact: true });
    const target = await option.count() ? option : page.getByText(`Round ${round}`, { exact: true }).last();
    await target.click({ timeout: 5000 });
    await page.waitForTimeout(800);
    console.log('Round', round, 'captured', output.has(`/unique-tournament/17/season/96668/events/round/${round}`));
  }
  await Promise.allSettled([...pending]);
  mkdirSync('cache/passive', { recursive: true });
  writeFileSync('cache/passive/premier-rounds.json', JSON.stringify([...output].map(([key, data]) => ({ path: key, data })), null, 2));
  await page.screenshot({ path: 'cache/passive/premier-rounds.png', fullPage: true });
  console.log('Captured:', [...output.keys()]);
} finally {
  mkdirSync('cache/passive', { recursive: true });
  writeFileSync('cache/passive/premier-rounds.json', JSON.stringify([...output].map(([key, data]) => ({ path: key, data })), null, 2));
  await browser.close();
}
