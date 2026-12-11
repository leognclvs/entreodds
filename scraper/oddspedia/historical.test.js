import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { compact, offersFromMarket, readJson, saveJson, fetchSourceJson, openSource, validateManifest } from './historical.js';

test('keeps all outcomes and every bookmaker in ordinary and alternative lines', () => {
  const market = { id: 8, name: 'Correct Score', oddsnames: ['A', 'B', 'C', 'D'],
    periods: [{ ot_id: 800, name: 'Full Time', odds: [
      { bid: 1, offer_id: 10, o1: '2', o2: '3', o3: '4', o4: '5' },
      { bid: 2, offer_id: 11, o1: '3', o2: '4', o3: '5', o4: '6' },
    ] }, { ot_id: 801, name: '1st Half', odds: {
      main: [{ name: '2.5', odds: { 1: { bid: 1, offer_id: 12, o1: '2', o2: '2' } } }],
      alternative: [{ name: '3.5', odds: { 2: { bid: 2, offer_id: 13, o1: '3', o2: '1.5' } } }],
    } }] };
  const offers = offersFromMarket(market);
  assert.equal(offers.length, 4);
  assert.equal(offers[0].outcomes.o4, '5');
  assert.deepEqual(offers.map(o => o.offer_id), [10, 11, 12, 13]);
  assert.equal(offers[3].line, '3.5');
  assert.equal(offers[3].period_id, 801);
});

test('absent player markets are distinct from blocked access and server failures', async () => {
  const page = status => ({ evaluate: async () => ({ status, text: '' }) });
  assert.deepEqual(await fetchSourceJson(page(404), 'getPropsAvailableMarkets', {}, { allowNotFound: true }),
    { source_not_found: true, http_status: 404 });
  await assert.rejects(fetchSourceJson(page(403), 'getPropsAvailableMarkets', {}, { allowNotFound: true }), /ACCESS_PAUSED/);
  await assert.rejects(fetchSourceJson(page(429), 'getPropsAvailableMarkets', {}, { allowNotFound: true }), /ACCESS_PAUSED/);
  await assert.rejects(fetchSourceJson(page(500), 'getPropsAvailableMarkets', {}, { allowNotFound: true }), /HTTP 500/);
  await assert.rejects(fetchSourceJson(page(404), 'getPropsAvailableMarkets', {}), /HTTP 404/);
});

test('shared fixture slugs cannot silently collect another occurrence of the game', async () => {
  const page = { goto: async () => ({ status: () => 200, ok: () => true }),
    title: async () => 'Match', waitForFunction: async () => {}, evaluate: async () => 999 };
  await assert.rejects(openSource(page, 'https://oddspedia.com/football/example-1?m=123', 123), /IDENTITY_MISMATCH/);
});

test('completed manifests cannot hide a changed checkpoint on restart', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'eo-odds-receipt-'));
  const file = path.join(dir, 'market-1.json.gz');
  try {
    const sha256 = await saveJson(file, { match_id: 123, quotes: [2, 3] });
    const manifest = { version: 2, event_id: 123, all_advertised_markets_collected: true,
      player_bookmaker_comparison_complete: true, receipts: [{ file: 'market-1.json.gz', sha256 }] };
    assert.equal(await validateManifest(dir, manifest), true);
    await saveJson(file, { match_id: 123, quotes: [9, 9] });
    await assert.rejects(validateManifest(dir, manifest), /HASH_MISMATCH/);
  } finally {
    await fs.unlink(file).catch(() => {});
    await fs.rmdir(dir);
  }
});

test('compaction removes advertising, preserving quote identity and source settlement', () => {
  const result = compact({ odds: [{ offer_id: 3, odds_value: '1.7', odds_outcome: 1,
    handicap_name: '3.5', winning_odd: 'o1/2,void/2', bookie_bonus: {}, odds_link: 'https://example.com', bookie_color: '#fff' }] });
  assert.deepEqual(result, { odds: [{ offer_id: 3, odds_value: '1.7', odds_outcome: 1,
    handicap_name: '3.5', winning_odd: 'o1/2,void/2' }] });
});

test('compressed checkpoints round trip atomically and expose corruption', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'eo-odds-check-'));
  const file = path.join(dir, 'checkpoint.json.gz');
  try {
    const hash = await saveJson(file, { offer_id: 123, odds: ['2', '3', '4'] });
    assert.match(hash, /^[0-9a-f]{64}$/);
    assert.deepEqual(await readJson(file), { offer_id: 123, odds: ['2', '3', '4'] });
    await fs.writeFile(file, 'broken');
    await assert.rejects(readJson(file));
  } finally {
    await fs.unlink(file).catch(() => {});
    await fs.rmdir(dir);
  }
});
