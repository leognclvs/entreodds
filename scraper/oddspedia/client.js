import logger from '../core/logger.js';

// Port de 2. Projetos/oddspedia/scrap.py pro scraper Node do EntreOdds — ver plano da feature
// pro histórico completo da investigação (por que fetch() de dentro da página em vez de
// page.goto/context.request, por que connect_over_cdp em vez de launch, etc).

const BASE_API_URL = 'https://oddspedia.com/api/v1';
export const PERIOD_FULL_MATCH = 'Fim do Jogo';
const CLOUDFLARE_TITLE_PATTERN = /just a moment|um momento|attention required|checking your browser/i;

export function randomDelay(minMs, maxMs) {
  const ms = Math.floor(minMs + Math.random() * (maxMs - minMs));
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// Busca uma URL da API via fetch() executado DENTRO do contexto JS da página (nunca page.goto,
// nunca context.request) — só esse caminho passa pelo Cloudflare desta instância do Oddspedia
// (confirmado: page.goto numa URL de API dá 403; o mesmo fetch, disparado de dentro da página
// carregada, dá 200 com os dados completos — indistinguível de uma chamada que o próprio app
// faz). Cookies vão automaticamente via credentials:'include', igual a qualquer fetch
// same-origin disparado pelo app.
export async function fetchJsonFromPage(page, url) {
  let result;
  try {
    result = await page.evaluate(async (u) => {
      try {
        // cache:'no-store' é essencial — sem isso o Chrome serve uma resposta antiga do cache
        // HTTP local pra URLs repetidas na mesma aba/sessão. Confirmado ao vivo: getMatchOdds
        // cacheado devolvia offer_id de uma oferta já desativada (a casa trocou de linha), e
        // getOddsMovements pra esse offer_id antigo sempre vinha vazio — não porque a odd não
        // tivesse histórico, mas porque a oferta em si já não existia mais.
        const r = await fetch(u, { credentials: 'include', cache: 'no-store' });
        const text = await r.text();
        return { status: r.status, text };
      } catch (e) {
        return { status: 0, text: String(e) };
      }
    }, url);
  } catch (err) {
    logger.debug(`Falha executando fetch() na página para ${url}: ${err.message}`);
    return null;
  }
  if (result.status !== 200) {
    logger.debug(`HTTP ${result.status} para ${url}`);
    return null;
  }
  try {
    return JSON.parse(result.text);
  } catch (err) {
    logger.debug(`Erro decodificando JSON de ${url}: ${err.message}`);
    return null;
  }
}

// Aceita `matchKey` (número no fim da URL) OU `matchId` (o interno, mesmo namespace usado por
// getOddsMovements) — a própria página do Oddspedia usa `matchId` quando a URL tem `?m=` (partida
// desambiguada, turno1/turno2 compartilhando slug: confirmado ao vivo, ver client.js#discoverMatchId).
// Passar `matchKey` nesse caso busca os mercados da partida ERRADA (a que a slug aponta por
// padrão, normalmente a mais recente) — os offer_id retornados não existem pra este matchId, e
// getOddsMovements vem sempre vazio. `collectMatchOffers` sempre prefere o matchId descoberto.
export function buildMatchOddsUrl({ matchId, matchKey }, groupId) {
  const idParam = matchId != null ? `matchId=${matchId}` : `matchKey=${matchKey}`;
  return `${BASE_API_URL}/getMatchOdds?wettsteuer=0&geoCode=BR&bookmakerGeoCode=BR&bookmakerGeoState=&${idParam}&oddGroupId=${groupId}&inplay=0&language=br`;
}

export function buildMovementsUrl(matchId, otId, offerId) {
  return `${BASE_API_URL}/getOddsMovements?ot=${otId}&matchId=${matchId}&inplay=0&wettsteuer=0&geoCode=BR&geoState=&offerId=${offerId}&language=br`;
}

export function buildLeagueStandingsUrl(leagueId, seasonId) {
  return `${BASE_API_URL}/getLeagueStandings?leagueId=${leagueId}&season=${seasonId}&language=br`;
}

// A página do campeonato dispara sozinha, ao carregar, uma chamada getLeagueStandings — só
// espia essa requisição (mesma técnica de discoverMatchId) e extrai leagueId/season da própria
// URL, sem precisar de nenhum endpoint de busca separado (que não existe/não achei nenhum).
export async function discoverLeagueAndSeasonIds(page, timeoutS = 8) {
  let ids = null;
  const onRequest = (request) => {
    if (ids) return;
    const m = request.url().match(/getLeagueStandings\?leagueId=(\d+)&season=(\d+)/);
    if (m) ids = { leagueId: Number(m[1]), seasonId: Number(m[2]) };
  };
  page.on('request', onRequest);
  try {
    const deadline = Date.now() + timeoutS * 1000;
    while (Date.now() < deadline && !ids) {
      // eslint-disable-next-line no-await-in-loop
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
  } finally {
    page.off('request', onRequest);
  }
  return ids;
}

// getLeagueStandings agrupa os times por grupo (ex.: fase única, ou grupos A/B em copas) — cada
// grupo tem um array `total` com uma linha por time. Achata tudo numa lista única, sem duplicar
// times que apareçam em mais de um grupo (raro, mas possível em formatos de mata-mata).
export function flattenStandingsTeams(standingsBody) {
  const groups = standingsBody?.standings ?? {};
  const byId = new Map();
  for (const group of Object.values(groups)) {
    for (const row of group?.total ?? []) {
      if (row?.team_id == null) continue;
      byId.set(row.team_id, {
        id: row.team_id,
        name: row.team_name,
        abbr: row.team_abbr,
        slug: row.team_slug,
      });
    }
  }
  return [...byId.values()];
}

// O número no fim da URL da partida (ex.: ".../vitoria-athletico-pr-3425" → "3425") — diferente
// do matchId interno usado por getOddsMovements (ver discoverMatchId). Ignora query
// string/fragmento (ex.: "...-3502?m=9817870", visto ao vivo — URL colada manualmente pelo admin
// depois de navegar no próprio Oddspedia, que anexa esse parâmetro) antes de procurar o número.
export function extractMatchKey(url) {
  const clean = url.split('?')[0].split('#')[0].replace(/\/$/, '');
  const match = clean.match(/-(\d+)$/);
  if (!match) throw new Error(`Não consegui extrair o matchKey (número no fim) da URL: ${url}`);
  return match[1];
}

export function findMarket(body, groupId) {
  const list = body?.data?.prematch ?? [];
  return list.find((m) => m && typeof m === 'object' && m.id === groupId) ?? null;
}

// Uma resposta de getMatchOdds (não importa qual oddGroupId foi pedido) já lista o id/name de
// TODOS os mercados existentes pra partida em data.prematch[] — só o mercado pedido vem com
// periods/odds preenchidos, os outros vêm como metadado vazio. Descobre todos os mercados sem
// fixar uma lista.
export function discoverAllMarketIds(seedBody) {
  const list = seedBody?.data?.prematch ?? [];
  return list
    .filter((m) => m && typeof m === 'object' && m.id != null)
    .map((m) => ({ id: m.id, name: m.name ?? '' }));
}

// A aba Odds normalmente dispara sozinha, automaticamente, uma chamada agregada de
// getOddsMovements assim que abre — só espia essa requisição (via page.on('request'), sem
// interferir) e extrai o matchId do parâmetro da própria URL. Chame logo depois de
// clickOddsTab, antes de qualquer fetch próprio. Se não aparecer sozinha em ~2s, clica no
// primeiro botão "Comparar todas" visível como reforço (único clique, não mais).
export async function discoverMatchId(page, timeoutS = 10) {
  let matchId = null;
  const onRequest = (request) => {
    if (matchId !== null) return;
    const m = request.url().match(/[?&]matchId=(\d+)/);
    if (m) matchId = Number(m[1]);
  };
  page.on('request', onRequest);

  try {
    const deadline = Date.now() + timeoutS * 1000;
    let clickedFallback = false;
    while (Date.now() < deadline && matchId === null) {
      if (!clickedFallback && Date.now() > deadline - timeoutS * 1000 + 2000) {
        clickedFallback = true;
        try {
          const compare = page.getByRole('button', { name: /comparar|compare/i });
          if ((await compare.count()) > 0) {
            await compare.first().click({ timeout: 3000 });
            logger.debug('matchId não apareceu sozinho — clicando em "Comparar todas" como reforço.');
          }
        } catch {
          // best-effort, segue tentando até o timeout
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 300));
    }
  } finally {
    page.off('request', onRequest);
  }
  return matchId;
}

// Localizado por role=button + texto exato — bate só com a aba de dentro da página (o link
// "ODDS" do menu superior é role=link, nunca é pego por este seletor).
export async function clickOddsTab(page) {
  const tab = page.getByRole('button', { name: 'Odds', exact: true });
  try {
    if ((await tab.count()) === 0) return false;
    await tab.first().click({ timeout: 5000 });
    await randomDelay(1000, 2000);
    return true;
  } catch (err) {
    logger.debug(`Aba "Odds" não clicável: ${err.message}`);
    return false;
  }
}

export async function looksLikeCloudflareChallenge(page, response) {
  let title = '';
  try {
    title = await page.title();
  } catch {
    // segue com title vazio
  }
  if (CLOUDFLARE_TITLE_PATTERN.test(title || '')) return true;
  const server = (response?.headers?.()?.server || '').toLowerCase();
  return server === 'cloudflare';
}

// Espera o admin resolver manualmente o desafio na janela visível do Chrome. `onWaiting` é
// chamado a cada verificação — usado pelo job pra reportar "aguardando verificação manual" no
// progresso em vez de deixar o admin sem retorno nenhum por até 2 minutos.
export async function waitOutCloudflareChallenge(page, timeoutS = 120, onWaiting) {
  const deadline = Date.now() + timeoutS * 1000;
  while (Date.now() < deadline) {
    let title = '';
    try {
      title = await page.title();
    } catch {
      // segue tentando
    }
    if (!CLOUDFLARE_TITLE_PATTERN.test(title || '')) return true;
    if (onWaiting) onWaiting();
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  return false;
}

function offerFromOdd(market, otId, periodName, lineName, odd, targetBookmakers) {
  if (!odd || typeof odd !== 'object') return null;
  const bookieName = odd.bookie_name || '';
  const lower = bookieName.toLowerCase();
  if (!targetBookmakers.some((b) => lower.includes(b))) return null;
  return {
    market_id: market.id,
    market_name: market.name,
    oddsnames: market.oddsnames,
    ot_id: otId,
    period_name: periodName,
    line: lineName,
    bookmaker: bookieName,
    bookmaker_slug: odd.bookie_slug,
    offer_id: odd.offer_id,
    odds: { o1: odd.o1, o2: odd.o2, o3: odd.o3 },
  };
}

const SEED_ODD_GROUP_ID = 1; // "Match Winner" — toda partida de futebol tem, serve só pra descoberta
const RETRYABLE_HTTP_STATUS = new Set([403, 429, 500, 502, 503, 504]);

export class RetryableError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export class CloudflareChallengeError extends Error {}

// Port de collect_match (scrap.py): abre a partida, trata Cloudflare se aparecer, abre a aba
// Odds, descobre o matchId interno, descobre TODOS os mercados via getMatchOdds e busca o
// histórico de cada offer dos bookmakers-alvo. Devolve a lista bruta de {offer, movements} —
// quem grava (scraper/oddspedia/sync.js) resolve mercado/seleção e faz o upsert.
export async function collectMatchOffers(page, oddspediaUrl, targetBookmakers, { onWaitingForChallenge } = {}) {
  const response = await page.goto(oddspediaUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });

  if (response && response.status() === 403 && (await looksLikeCloudflareChallenge(page, response))) {
    if (onWaitingForChallenge) onWaitingForChallenge();
    const solved = await waitOutCloudflareChallenge(page, 120, onWaitingForChallenge);
    if (!solved) {
      throw new CloudflareChallengeError('Tempo esgotado esperando a verificação do Cloudflare ser resolvida.');
    }
    await page.waitForLoadState('domcontentloaded', { timeout: 30000 });
  } else if (response && RETRYABLE_HTTP_STATUS.has(response.status())) {
    throw new RetryableError(`HTTP ${response.status()} ao abrir ${oddspediaUrl}`, response.status());
  }

  await randomDelay(1500, 3000);
  await clickOddsTab(page);

  const matchId = await discoverMatchId(page);
  if (matchId == null) {
    logger.warn(`Não consegui descobrir o matchId interno de ${oddspediaUrl} — histórico de movimento ficará vazio.`);
  }
  const matchKey = extractMatchKey(oddspediaUrl);
  const matchIdentifier = matchId != null ? { matchId } : { matchKey };

  const seedBody = await fetchJsonFromPage(page, buildMatchOddsUrl(matchIdentifier, SEED_ODD_GROUP_ID));
  if (!seedBody) {
    logger.warn(`Não consegui buscar a lista de mercados de ${oddspediaUrl} — abortando esta partida.`);
    return [];
  }
  const marketIds = discoverAllMarketIds(seedBody);

  const offersWithMovements = [];
  for (const { id: groupId } of marketIds) {
    let body = seedBody;
    if (groupId !== SEED_ODD_GROUP_ID) {
      await randomDelay(300, 700);
      body = await fetchJsonFromPage(page, buildMatchOddsUrl(matchIdentifier, groupId));
    }
    if (!body) continue;
    const market = findMarket(body, groupId);
    if (!market) continue;

    const offers = extractOffers(market, targetBookmakers);
    for (const offer of offers) {
      let movements = null;
      if (matchId != null && offer.offer_id != null && offer.ot_id != null) {
        await randomDelay(300, 700);
        movements = await fetchJsonFromPage(page, buildMovementsUrl(matchId, offer.ot_id, offer.offer_id));
      }
      offersWithMovements.push({ offer, movements });
    }
  }
  return offersWithMovements;
}

// Existem dois formatos de period.odds:
// - mercados sem linha (Resultado Final, Ambas Marcam, Chance Dupla...): lista simples de
//   ofertas (uma por casa de apostas).
// - mercados COM linha/threshold (Total de Gols, Total de Cantos, Handicap...): um objeto
//   {"main":[...],"alternative":[...]}, cada item sendo UMA LINHA (ex.: "9.5") com sua própria
//   coleção de ofertas em "odds" — só que ali "odds" é um dict indexado por id da casa, não uma
//   lista, e cada casa só aparece nas linhas em que oferece aquele total.
// Coleta todos os períodos que o mercado tiver (Fim do Jogo + 1º/2º Tempo quando existirem) — v1
// coletava só Fim do Jogo; resolveMarketName (marketCatalog.js) já sabe distinguir por período
// (sufixa o nome do mercado quando period_name != PERIOD_FULL_MATCH), então cada período vira um
// mercado próprio no catálogo em vez de colidir com o de jogo inteiro. `onlyFullMatch` continua
// disponível pra quem quiser voltar ao escopo antigo.
export function extractOffers(market, targetBookmakers, { onlyFullMatch = false } = {}) {
  const offers = [];
  for (const period of market.periods ?? []) {
    const periodName = period.name;
    if (onlyFullMatch && periodName !== PERIOD_FULL_MATCH) continue;
    const otId = period.ot_id;
    const oddsField = period.odds ?? [];

    if (!Array.isArray(oddsField) && oddsField && typeof oddsField === 'object') {
      const lines = [...(oddsField.main ?? []), ...(oddsField.alternative ?? [])];
      for (const line of lines) {
        if (!line || typeof line !== 'object') continue;
        for (const odd of Object.values(line.odds ?? {})) {
          const offer = offerFromOdd(market, otId, periodName, line.name, odd, targetBookmakers);
          if (offer) offers.push(offer);
        }
      }
    } else if (Array.isArray(oddsField)) {
      for (const odd of oddsField) {
        const offer = offerFromOdd(market, otId, periodName, null, odd, targetBookmakers);
        if (offer) offers.push(offer);
      }
    }
  }
  return offers;
}
