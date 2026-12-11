import 'dotenv/config';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { SOURCE_LEAGUES, readJson, saveJson, stamp, sleep, openSource, fetchSourceJson, collectFixtureMarkets, validateManifest } from './historical.js';

const project = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const output = path.join(project, '.collector/historical-odds');
const args = process.argv.slice(2);
const scopeArg = args.indexOf('--scope');
const scopeFile = scopeArg >= 0 ? path.resolve(args[scopeArg + 1])
  : path.join(project, '.collector/oddspedia-research/catalog-scope-audit.json');
const scope = await readJson(scopeFile);
const leagues = scope.competitions.filter(c => c.seasons.length >= 4)
  .sort((a, b) => (a.sofascore_id === 35 ? -1 : b.sofascore_id === 35 ? 1 : a.sofascore_id - b.sofascore_id));
const endpoint = process.env.ODDSPEDIA_CDP_ENDPOINT || 'http://127.0.0.1:9222';
await fs.mkdir(output, { recursive: true });
const lockFile = path.join(output, 'collector.lock');
let lock;
try { lock = await fs.open(lockFile, 'wx'); }
catch { throw new Error(`Collector lock exists: ${lockFile}. Check the recorded PID before restarting.`); }
await lock.writeFile(JSON.stringify({ pid: process.pid, started_at: stamp() }));
let browser, page, accessStatus = null, stopping = false;
const progress = { state: 'starting', started_at: stamp(), pid: process.pid,
  scope_file: scopeFile, competitions: leagues.map(c => c.name),
  training_state: 'not_started', cleanup_state: 'not_started', production_writes: false };
const progressFile = path.join(output, 'progress.json');
async function update(values = {}) {
  Object.assign(progress, values, { updated_at: stamp() });
  await saveJson(progressFile, progress);
}
function verifyAccess() { if (accessStatus) throw new Error(`ACCESS_PAUSED ${accessStatus}`); }
const utcDate = value => new Date(value.replace(/\+00$/, 'Z'));
process.on('SIGINT', () => { stopping = true; });
process.on('SIGTERM', () => { stopping = true; });

async function discover(competition, directory, sourcePath) {
  const fixtureFile = path.join(directory, 'fixtures.json');
  try {
    const cached = await readJson(fixtureFile);
    if (cached.discovery_complete && cached.scope_seasons.join() === competition.seasons.map(s => s.name).join()) return cached.matches;
  } catch (e) { if (e.code !== 'ENOENT') throw e; }
  const [category, league] = sourcePath.split('/');
  const info = await fetchSourceJson(page, 'getLeagueInfo', { sport: 'football', category, league,
    timezone: 'America/Sao_Paulo', language: 'en' });
  if (!Array.isArray(info?.data?.all_seasons)) throw new Error('INVALID_LEAGUE_DISCOVERY');
  const matches = new Map();
  for (const requested of competition.seasons) {
    const season = info.data.all_seasons.find(s => s.season_name === requested.name);
    if (!season) throw new Error(`SOURCE_SEASON_MISSING ${competition.name} ${requested.name}`);
    const from = new Date(`${season.start_date}T00:00:00Z`);
    const until = new Date(Math.min(Date.now(), new Date(`${season.end_date}T23:59:59Z`).getTime()));
    for (let begin = from; begin <= until; begin = new Date(begin.getTime() + 7 * 86400000)) {
      if (stopping) throw new Error('STOP_REQUESTED');
      verifyAccess();
      const end = new Date(Math.min(until.getTime(), begin.getTime() + 7 * 86400000 - 1000));
      let pageNumber = 1;
      const visited = new Set();
      while (pageNumber) {
        if (visited.has(String(pageNumber))) throw new Error('REPEATED_PAGINATION');
        visited.add(String(pageNumber));
        const cache = path.join(directory, 'discovery', `${season.season_id}-${begin.toISOString().slice(0, 10)}-${pageNumber}.json.gz`);
        let body;
        try { body = await readJson(cache); } catch (e) { if (e.code !== 'ENOENT') throw e; }
        if (!body) {
          body = await fetchSourceJson(page, 'getMatchList', { excludeSpecialStatus: '0', sortBy: 'default',
            perPageDefault: '150', startDate: begin.toISOString().replace('.000Z', 'Z'), endDate: end.toISOString().replace(/\.\d{3}Z$/, 'Z'),
            status: 'all', sport: 'football', popularLeaguesOnly: '0', category, league,
            seasonId: season.season_id, round: '', page: pageNumber, perPage: '150', language: 'en' });
          await saveJson(cache, body);
          await sleep(250);
        }
        if (!Array.isArray(body?.data?.matchList)) throw new Error('INVALID_FIXTURE_PAGE');
        for (const fixture of body.data.matchList) {
          if (Number(fixture.league_id) !== Number(info.data.league_id) || Number(fixture.matchstatus) !== 8) continue;
          if (utcDate(fixture.md) > new Date()) continue;
          matches.set(String(fixture.id), { ...fixture, season_label: requested.name,
            oddspedia_season_id: season.season_id, catalog_season_id: requested.id });
        }
        pageNumber = body.data.next_page || null;
      }
      await update({ phase: 'discovery', current_season: requested.name, discovery_until: end.toISOString(), discovered: matches.size });
    }
  }
  const list = [...matches.values()].sort((a, b) => utcDate(a.md) - utcDate(b.md));
  await saveJson(fixtureFile, { discovery_complete: true, captured_at: stamp(),
    scope_seasons: competition.seasons.map(s => s.name), matches: list });
  return list;
}

try {
  browser = await chromium.connectOverCDP(endpoint);
  page = await browser.contexts()[0].newPage();
  page.on('response', response => {
    if (response.url().startsWith('https://oddspedia.com/api/') && [403, 429].includes(response.status())) accessStatus = response.status();
  });
  for (const competition of leagues) {
    if (stopping) throw new Error('STOP_REQUESTED');
    const sourcePath = SOURCE_LEAGUES[competition.sofascore_id];
    if (!sourcePath) throw new Error(`SOURCE_MAPPING_REQUIRED ${competition.name}`);
    const directory = path.join(output, String(competition.sofascore_id));
    await update({ state: 'running', competition: competition.name, competition_id: competition.id, phase: 'discovery' });
    await openSource(page, `https://oddspedia.com/football/${sourcePath}`);
    const fixtures = await discover(competition, directory, sourcePath);
    let processed = 0;
    await update({ phase: 'markets', total_matches: fixtures.length, processed_matches: 0 });
    for (const fixture of fixtures) {
      if (stopping) throw new Error('STOP_REQUESTED');
      verifyAccess();
      const destination = path.join(directory, 'matches', String(fixture.id));
      let completed;
      try { completed = await readJson(path.join(destination, 'manifest.json')); } catch (e) { if (e.code !== 'ENOENT') throw e; }
      if (!completed || !await validateManifest(destination, completed)) {
        await update({ current_match: `${fixture.ht} × ${fixture.at}`, current_source_id: fixture.id, current_season: fixture.season_label });
        let lastUpdate = 0;
        await collectFixtureMarkets(page, fixture, destination, async detail => {
          verifyAccess();
          if (stopping) throw new Error('STOP_REQUESTED');
          if (Date.now() - lastUpdate > 5000) {
            lastUpdate = Date.now();
            await update({ current_detail: detail });
            console.log(JSON.stringify({ time: stamp(), competition: competition.name, processed, total: fixtures.length, ...detail }));
          }
        });
      }
      processed++;
      await update({ processed_matches: processed });
    }
    await saveJson(path.join(directory, 'collection-summary.json'), { state: 'collected_pending_training', competition,
      matches_collected: processed, completed_at: stamp(), training_completed: false, raw_odds_removed: false });
  }
  await update({ state: 'collected_pending_training', phase: 'awaiting_model_validation' });
} catch (error) {
  if (accessStatus && !/ACCESS_PAUSED/.test(error.message)) error.message = `ACCESS_PAUSED ${accessStatus}: ${error.message}`;
  await update({ state: /ACCESS_PAUSED/.test(error.message) ? 'waiting_for_browser_verification'
    : /STOP_REQUESTED/.test(error.message) ? 'stopped' : 'failed', error: error.message });
  console.error(error.message);
  process.exitCode = 1;
} finally {
  if (page) await page.close().catch(() => {});
  if (browser) await browser.close().catch(() => {});
  await lock.close();
  await fs.unlink(lockFile);
}
