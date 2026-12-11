// Historical collection is deliberately separate from the live odds importer:
// raw data stays outside the application until identity, timing and training are validated.
import fs from 'node:fs/promises';
import path from 'node:path';
import { gzipSync, gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';

export const SOURCE_LEAGUES = {
  35: 'germany/bundesliga',
  44: 'germany/2-bundesliga',
  491: 'germany/3-liga',
};
export const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
export const stamp = () => new Date().toISOString();
export const digest = value => createHash('sha256').update(value).digest('hex');

export async function saveJson(file, value) {
  await fs.mkdir(path.dirname(file), { recursive: true });
  const bytes = Buffer.from(JSON.stringify(value));
  const tmp = `${file}.tmp`;
  await fs.writeFile(tmp, file.endsWith('.gz') ? gzipSync(bytes) : bytes);
  await fs.rename(tmp, file);
  return digest(bytes);
}

export async function readJson(file) {
  const bytes = await fs.readFile(file);
  return JSON.parse(file.endsWith('.gz') ? gunzipSync(bytes) : bytes);
}

export async function validateManifest(directory, manifest) {
  if (manifest.version !== 2) return false;
  if (!manifest.all_advertised_markets_collected || !manifest.player_bookmaker_comparison_complete) return false;
  for (const receipt of manifest.receipts || []) {
    if (path.basename(receipt.file) !== receipt.file) throw new Error('INVALID_RECEIPT_PATH');
    const data = await readJson(path.join(directory, receipt.file));
    if (digest(JSON.stringify(data)) !== receipt.sha256) throw new Error(`CHECKPOINT_HASH_MISMATCH ${receipt.file}`);
    if (String(data.match_id) !== String(manifest.event_id)) throw new Error(`CHECKPOINT_IDENTITY_MISMATCH ${receipt.file}`);
  }
  return Array.isArray(manifest.receipts) && manifest.receipts.length > 0;
}

export function compact(value) {
  if (Array.isArray(value)) return value.map(compact);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value)
    .filter(([key]) => !/link|color|bonus|image/i.test(key)).map(([key, v]) => [key, compact(v)]));
  return value;
}

// Dynamic outcomes: correct score / HT-FT and future markets must not be truncated to o1-o3.
export function offersFromMarket(market) {
  const offers = [];
  for (const period of market.periods ?? []) {
    const field = period.odds;
    const lines = Array.isArray(field) ? [{ name: null, odds: field }]
      : [...(field?.main ?? []), ...(field?.alternative ?? [])];
    for (const line of lines) for (const odd of Object.values(line.odds ?? {})) {
      if (!odd || odd.offer_id == null) continue;
      const outcomes = Object.fromEntries(Object.entries(odd).filter(([k]) => /^o\d+$/.test(k)));
      offers.push({ market_id: market.id, market_name: market.name, period_id: period.ot_id,
        period_name: period.name, line: line.name, bookmaker_id: odd.bid,
        bookmaker: odd.bookie_name, offer_id: odd.offer_id, outcomes,
        outcome_names: market.oddsnames, waytype: market.waytype });
    }
  }
  return offers;
}

// Call the same public API methods and geographic context the loaded website uses.
// No region overrides, cookie extraction, challenge solving or browser fingerprint changes.
export async function browserApi(page, service, method, params) {
  return page.evaluate(async ({ service, method, params }) => {
    const app = window.$nuxt;
    const api = app.$api[service];
    const geo = window.$nuxt.$store.getters['event/eventOddsGeoParams'] || {};
    const source = app.$axios.CancelToken.source();
    const timer = setTimeout(() => source.cancel('Historical collection request timeout'), 25000);
    try {
      const response = await api[method]({ ...params, ...geo }, source.token);
      if (response == null) throw new Error(`Empty API response: ${method}`);
      return response.status != null && response.config ? response.data : response;
    } catch (error) {
      throw new Error(`Source API ${method}: ${error.response?.status || ''} ${error.message}`);
    } finally {
      clearTimeout(timer);
    }
  }, { service, method, params });
}

export async function openSource(page, url, expectedId = null) {
  const response = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  if ([403, 429].includes(response?.status()) || /just a moment|attention required/i.test(await page.title()))
    throw new Error(`ACCESS_PAUSED ${response?.status()}: manual browser verification required`);
  if (!response?.ok()) throw new Error(`Navigation HTTP ${response?.status()}`);
  await page.waitForFunction(() => !!window.$nuxt?.$api?.event, {}, { timeout: 15000 });
  if (expectedId != null) {
    const id = await page.evaluate(() => window.__NUXT__?.state?.event?.event?.id);
    if (String(id) !== String(expectedId)) throw new Error(`IDENTITY_MISMATCH ${expectedId} != ${id}`);
  }
}

export async function fetchSourceJson(page, endpoint, params, { allowNotFound = false } = {}) {
  const result = await page.evaluate(async ({ endpoint, params }) => {
    const url = new URL(`/api/v1/${endpoint}`, location.origin);
    const defaults = { geoCode: window.$nuxt.$store.getters['geolocation/countryCode'] || '' };
    for (const [key, value] of Object.entries({ ...defaults, ...params })) url.searchParams.set(key, value);
    const response = await fetch(url, { credentials: 'include', cache: 'no-store', signal: AbortSignal.timeout(25000) });
    return { status: response.status, text: await response.text() };
  }, { endpoint, params });
  if ([403, 429].includes(result.status)) throw new Error(`ACCESS_PAUSED ${result.status}`);
  if (allowNotFound && result.status === 404) return { source_not_found: true, http_status: 404 };
  if (result.status !== 200) throw new Error(`${endpoint}: HTTP ${result.status}: ${result.text.slice(0, 400)}`);
  return JSON.parse(result.text);
}

export async function collectFixtureMarkets(page, fixture, destination, onProgress = () => {}) {
  const url = `https://oddspedia.com/football/${fixture.ht_slug_en}-${fixture.at_slug_en}-${fixture.match_key}?m=${fixture.id}`;
  await openSource(page, url, fixture.id);
  const event = await page.evaluate(() => {
    const s = window.__NUXT__.state.event;
    return { event: s.event, player_props: s.playerPropsByMarket,
      geo: window.$nuxt.$store.getters['event/eventOddsGeoParams'] };
  });
  if (Number(event.event.matchstatus) !== 8) throw new Error('NOT_FINISHED');
  if (String(event.event.season_id) !== String(fixture.oddspedia_season_id)) throw new Error('SEASON_MISMATCH');
  await saveJson(path.join(destination, 'identity.json'), compact({ url, captured_at: stamp(), ...event, player_props: undefined }));
  const params = { matchId: fixture.id, inplay: 0, wettsteuer: 0 };
  const seed = await browserApi(page, 'event', 'getOdds', { ...params, oddGroupId: 1 });
  if (!Array.isArray(seed?.data?.prematch)) throw new Error('INVALID_MARKET_DISCOVERY');
  const markets = seed.data.prematch;
  const manifest = { version: 2, source: 'Oddspedia', event_id: fixture.id, started_at: stamp(), receipts: [],
    geo: event.geo, quote_type: 'bookmaker_comparison_snapshot_not_verified_closing',
    markets: [], player_markets: [], all_advertised_markets_collected: false };
  for (const market of markets) {
    const file = path.join(destination, `market-${market.id}.json.gz`);
    let body;
    try { body = await readJson(file); } catch (e) { if (e.code !== 'ENOENT') throw e; }
    if (!body) {
      const response = market.id === 1 ? seed : await browserApi(page, 'event', 'getOdds', { ...params, oddGroupId: market.id });
      const found = response?.data?.prematch?.find(m => String(m.id) === String(market.id));
      if (!found?.periods) throw new Error(`MARKET_NOT_LOADED ${market.id}`);
      body = { captured_at: stamp(), match_id: fixture.id, market: compact(found) };
      await saveJson(file, body);
      await sleep(250);
    }
    const offers = offersFromMarket(body.market);
    if (String(body.match_id) !== String(fixture.id) || String(body.market.id) !== String(market.id)) throw new Error('CHECKPOINT_IDENTITY_MISMATCH');
    manifest.receipts.push({ file: path.basename(file), sha256: digest(JSON.stringify(body)) });
    manifest.markets.push({ id: market.id, name: market.name, offers: offers.length, file: path.basename(file) });
    await saveJson(path.join(destination, 'progress.json'), { ...manifest, current_market: market.name, updated_at: stamp() });
    await onProgress({ market: market.name, offers: offers.length });
  }
  const propsEnvelope = await fetchSourceJson(page, 'getPropsAvailableMarkets',
    { ...params, ...event.geo, language: 'en' }, { allowNotFound: true });
  const available = propsEnvelope.source_not_found ? [] : propsEnvelope.data;
  manifest.player_markets_source_status = propsEnvelope.http_status || 200;
  manifest.player_markets_source_unavailable = Boolean(propsEnvelope.source_not_found);
  if (!Array.isArray(available)) throw new Error('INVALID_PLAYER_MARKET_DISCOVERY');
  const propIds = new Map([...(event.player_props || []), ...available].map(m => [m.market_id, m]));
  for (const [id, market] of propIds) {
    const file = path.join(destination, `player-market-${id}.json.gz`);
    let body;
    try { body = await readJson(file); } catch (e) { if (e.code !== 'ENOENT') throw e; }
    if (!body) {
      const data = await browserApi(page, 'event', 'getPlayerPropsByMarket', { ...params, marketId: id });
      if (!Array.isArray(data?.players)) throw new Error(`INVALID_PLAYER_MARKET ${id}`);
      body = { captured_at: stamp(), match_id: fixture.id, quote_type: 'reference_best_by_outcome', market: compact(data) };
      await saveJson(file, body);
      await sleep(250);
    }
    let comparisons = 0;
    if (String(body.match_id) !== String(fixture.id) || String(body.market.market_id) !== String(id)) throw new Error('CHECKPOINT_IDENTITY_MISMATCH');
    manifest.receipts.push({ file: path.basename(file), sha256: digest(JSON.stringify(body)) });
    for (const player of body.market.players) {
      const comparisonFile = path.join(destination, `player-${id}-${player.player_id}.json.gz`);
      let comparison;
      try { comparison = await readJson(comparisonFile); } catch (e) { if (e.code !== 'ENOENT') throw e; }
      if (!comparison) {
        const data = await browserApi(page, 'event', 'getPlayerPropsOddsComparison',
          { ...params, marketId: id, playerId: player.player_id });
        if (!Array.isArray(data?.odds)) throw new Error(`INVALID_PLAYER_COMPARISON ${id}/${player.player_id}`);
        comparison = { captured_at: stamp(), match_id: fixture.id, market_id: id,
          player_id: player.player_id, player_name: player.player_name, team_id: player.team_id,
          team_name: player.team_name, comparison: compact(data) };
        await saveJson(comparisonFile, comparison);
        await sleep(250);
      }
      comparisons++;
      if (String(comparison.match_id) !== String(fixture.id) || String(comparison.player_id) !== String(player.player_id)) throw new Error('CHECKPOINT_IDENTITY_MISMATCH');
      manifest.receipts.push({ file: path.basename(comparisonFile), sha256: digest(JSON.stringify(comparison)) });
      await onProgress({ player_market: market.market_name, player: player.player_name, comparisons });
    }
    manifest.player_markets.push({ id, name: market.market_name, players: body.market.players.length,
      file: path.basename(file), bookmaker_comparison_collected: true, comparisons });
    await saveJson(path.join(destination, 'progress.json'), { ...manifest, updated_at: stamp() });
    await onProgress({ player_market: market.market_name, players: body.market.players.length });
  }
  manifest.all_advertised_markets_collected = true;
  manifest.player_bookmaker_comparison_complete = true;
  manifest.movement_history_complete = false;
  manifest.finished_at = stamp();
  await saveJson(path.join(destination, 'manifest.json'), manifest);
  return manifest;
}
