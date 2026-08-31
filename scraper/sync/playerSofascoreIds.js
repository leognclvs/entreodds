// Preenche `sofascore_id` para jogadores já cadastrados que ainda não têm um — sem isso,
// scraper/sync/playerPhotos.js#needsPhoto nunca consegue baixar a foto deles (precisa do
// sofascore_id pra montar a URL da foto), e a ÚNICA outra forma de um jogador existente ganhar
// um sofascore_id é aparecer de novo na escalação de uma partida recém-coletada
// (matchSync.js#resolveOrCreatePlayers) — o que pode nunca acontecer pra um jogador cujo time
// não tem partida agendada tão cedo. Esta função ataca isso de forma muito mais direta: busca o
// elenco completo do time na Sofascore (1 requisição cobre TODOS os jogadores daquele time de
// uma vez) via `teams.sofascore_id`, já preenchido pra praticamente todo time cadastrado.
import { chromium } from 'playwright';
import discoveryConfig from '../discovery/config.js';
import { sleep } from '../discovery/utils.js';
import { namesMatch } from './importers.js';
import { getTeams, getPlayers, updatePlayer } from './teamsPlayers.js';
import logger from '../core/logger.js';

async function openSquadSession() {
  const browser = await chromium.launch({
    headless: discoveryConfig.browser.headless,
    args: ['--disable-blink-features=AutomationControlled', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({
    userAgent: discoveryConfig.browser.userAgent,
    locale: 'en-US',
    timezoneId: 'America/Sao_Paulo',
    extraHTTPHeaders: { 'Accept-Language': 'en-US,en;q=0.9' },
  });
  const page = await context.newPage();
  return { browser, page };
}

async function fetchSquad(page, teamSofascoreId) {
  const url = `https://api.sofascore.com/api/v1/team/${teamSofascoreId}/players`;
  const response = await page.goto(url, { timeout: 15000 });
  if (!response || !response.ok()) return [];
  const json = await response.json().catch(() => null);
  if (!json) return [];
  return (json.players ?? []).map((entry) => entry.player).filter((p) => p && p.id && p.name);
}

// Agrupa jogadores pendentes (sem sofascore_id) por time, visita cada time uma única vez.
export async function backfillSofascoreIds({ limit = 300 } = {}) {
  const [teams, allPlayers] = await Promise.all([getTeams(), getPlayers()]);

  const pendingByTeam = new Map();
  for (const player of allPlayers) {
    if (player.sofascore_id || !player.team_id) continue;
    if (!pendingByTeam.has(player.team_id)) pendingByTeam.set(player.team_id, []);
    pendingByTeam.get(player.team_id).push(player);
  }

  const result = { teamsProcessed: 0, playersMatched: 0, playersUnmatched: 0, errors: [] };
  if (pendingByTeam.size === 0) return result;

  const teamsToVisit = teams
    .filter((t) => t.sofascore_id && pendingByTeam.has(t.id))
    .slice(0, limit);
  if (teamsToVisit.length === 0) return result;

  logger.info(`[SOFASCORE-IDS] Buscando elenco de ${teamsToVisit.length} time(s) com jogadores pendentes.`);
  const { browser, page } = await openSquadSession();
  try {
    for (const team of teamsToVisit) {
      result.teamsProcessed += 1;
      const pendingPlayers = pendingByTeam.get(team.id) ?? [];
      try {
        // eslint-disable-next-line no-await-in-loop
        const squad = await fetchSquad(page, team.sofascore_id);
        for (const player of pendingPlayers) {
          const match = squad.find((sp) => namesMatch(player.name, sp.name));
          if (!match) {
            result.playersUnmatched += 1;
            continue;
          }
          try {
            // eslint-disable-next-line no-await-in-loop
            await updatePlayer(player.id, { sofascore_id: match.id });
            result.playersMatched += 1;
          } catch (err) {
            result.errors.push(`${player.name}: ${err.message}`);
          }
        }
      } catch (err) {
        result.errors.push(`${team.name}: ${err.message}`);
        logger.warn(`[SOFASCORE-IDS] Falha ao buscar elenco de ${team.name}: ${err.message}`);
      }
      // eslint-disable-next-line no-await-in-loop
      await sleep(500 + Math.floor(Math.random() * 500));
    }
  } finally {
    await browser.close();
  }

  logger.info(
    `[SOFASCORE-IDS] Concluído: ${result.playersMatched} jogador(es) vinculado(s), ` +
      `${result.playersUnmatched} sem correspondência, ${result.errors.length} erro(s), de ${result.teamsProcessed} time(s).`,
  );
  return result;
}
