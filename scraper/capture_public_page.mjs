/** Passive DevTools capture. Navigate public pages and click UI only.
 * Never fetch/request/goto an API URL or inject network calls into the page.
 */
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const url = process.argv[2] || 'https://www.sofascore.com/football/match/chelsea-manchester-united/mcYb';
const output = process.argv[3] || 'cache/passive/chelsea-manchester-united.json';
if (!/^https:\/\/www\.sofascore\.com\/(?:pt\/)?football\/match\/[\w/-]+(?:#[^\s]*)?$/.test(url)) throw new Error('Use a public football match page.');
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ locale: 'pt-BR', viewport: { width: 1365, height: 900 } });
const responses = new Map();
const pending = new Set();
page.on('response', response => {
  if (response.status() !== 200 || !response.headers()['content-type']?.includes('json')) return;
  const match = /\/api\/v1(\/[^?#]*)/.exec(response.url());
  if (!match) return;
  const job = response.json().then(data => responses.set(match[1], data)).catch(() => {});
  pending.add(job);
  job.finally(() => pending.delete(job));
});
try {
  const navigation = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  console.log('Public page HTTP', navigation?.status());
  if ([403, 429].includes(navigation?.status())) throw new Error('Page blocked; stopping without bypass.');
  await page.waitForTimeout(4000);
  if (/Just a moment|Verify you are human/i.test(await page.title())) throw new Error('Browser verification required; stopping.');
  const props = await page.locator('#__NEXT_DATA__').textContent().then(text => JSON.parse(text).props.pageProps);
  const wanted = Number(/#id:(\d+)/.exec(url)?.[1] || props.event?.id);
  const event = responses.get(`/event/${wanted}`)?.event || props.event;
  if (event?.id !== wanted) throw new Error('Requested match not loaded by the public UI.');
  if (event?.tournament?.uniqueTournament?.id !== 17 || event?.season?.id !== 96668) throw new Error('Page outside Premier League 2026/27.');
  responses.set(`/event/${event.id}`, { event });
  if (props.incidents) responses.set(`/event/${event.id}/incidents`, { incidents: props.incidents });
  for (const name of [/^(Rejeitar tudo|Reject all|Reject All)$/, /^(Estatísticas|Statistics)$/, /^(Formações|Lineups)$/]) {
    const target = page.getByText(name).first();
    if (await target.isVisible().catch(() => false)) {
      await target.click({ timeout: 5000 }).catch(() => {});
      await page.waitForTimeout(2500);
    }
  }
  await Promise.allSettled([...pending]);
  const entries = [...responses].filter(([key]) => key === `/event/${event.id}` || key.startsWith(`/event/${event.id}/`));
  mkdirSync(path.dirname(output), { recursive: true });
  writeFileSync(output, JSON.stringify(entries.map(([key, data]) => ({ path: key, data })), null, 2));
  await page.screenshot({ path: output.replace(/\.json$/, '.png'), fullPage: false });
  console.log(JSON.stringify({ event: event.id, captured: entries.map(([key]) => key), output }));
} finally {
  await browser.close();
}
