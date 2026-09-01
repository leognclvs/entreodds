import logger from '../core/logger.js';
import { extractMatchKey, randomDelay } from './client.js';
import { findMatchByTeamNames, findMatchByTeamAliases } from './sync.js';

// Aceita opcionalmente `?m=<id>` no fim — partidas do primeiro turno cujo slug/número já foi
// reaproveitado pelo returno (segundo turno) vêm decoradas com esse parâmetro de desambiguação
// direto no link da listagem (ver client.js#extractMatchKey e a investigação do matchId real).
// Rejeitar essas URLs aqui (regex antigo não aceitava query string nenhuma) descartava a partida
// certa da descoberta inteira assim que o returno era jogado — silencioso, sem warning nenhum.
const MATCH_URL_PATTERN = /^https:\/\/oddspedia\.com\/br\/futebol\/[a-z0-9-]+-\d+\/?(?:\?m=\d+)?$/;

// A página do campeonato tem um seletor "Jornada"/"Semana" (radio) + um dropdown de rodada — por
// padrão mostra só a rodada atual (~10 partidas).
//
// [Revisado 01/09/2026, investigação ao vivo com o usuário] A troca de rodada MUDOU de mecanismo
// desde a versão original deste módulo: não é mais um botão "anterior/próxima"
// (".ml-pagination__btn--prev/--next") que acumulava conteúdo — hoje é o dropdown
// (".old-dropdown__toggle" abre uma lista de ".old-dropdown__list-item", um por rodada, ex.:
// "Round 2") que SUBSTITUI o conteúdo (não acumula) ao clicar um item. A versão original tinha
// rejeitado esse mesmo dropdown como "decorativo" (clicar um item não trocava a lista de
// partidas de verdade) — confirmado ao vivo que ele funciona corretamente agora, e que o botão
// anterior/próxima que foi usado no lugar dele passou a só trocar o RÓTULO exibido, sem trocar a
// lista de partidas (regressão real do próprio Oddspedia, não bug deste código — documentado
// aqui porque é o tipo de coisa que pode voltar a mudar: se as funções abaixo voltarem a devolver
// sempre a MESMA rodada independente do rótulo pedido, é sinal de que o mecanismo mudou de novo).
//
// Não existe API própria usável de fora do navegador: `getMatchList` existe e devolve o formato
// certo (confirmado ao vivo, resposta real capturada durante a mesma investigação — tem até os
// nomes/slugs dos times e `league_round_name` por partida), mas só funciona dentro da sessão do
// próprio navegador com o desafio do Cloudflare já resolvido; chamada de fora (mesmo com os
// parâmetros certos) não funciona. Por isso a descoberta continua 100% por interação real na
// página, nunca por fetch direto à API — nem mesmo via `page.evaluate(() => fetch(...))`.
const DROPDOWN_SCOPE = '.match-list-league-subnav__list';
const ROUND_TOGGLE_SELECTOR = `${DROPDOWN_SCOPE} .old-dropdown__toggle`;
const ROUND_ITEM_SELECTOR = `${DROPDOWN_SCOPE} .old-dropdown__list-item`;

// O toggle "Jornada"/"Semana" EXISTE de verdade nessa página (`span.old-radio__label`) — achado
// tarde: uma busca anterior procurou no dropdown errado (o de ANO) e concluiu, errado, que esse
// toggle só existia em páginas de partida. "Semana" agrupa por semana corrida (quantidade de
// partidas variável, algumas semanas com 2 rodadas coladas) — "Jornada" agrupa por rodada real
// (sempre 10 partidas, 20 times). Clicar no <span> nem sempre reflete no rótulo (visto ao vivo:
// virava "SEMANA" mesmo depois do clique, provavelmente por um timing de hidratação do
// componente) — por isso confirma lendo o rótulo depois do clique e tenta de novo se não pegou.
// O rótulo da rodada no dropdown vem em "RODADA N" (locale pt-BR, `/br/` sempre na URL — o que a
// investigação original testou) OU "ROUND N" (visto ao vivo depois: mesma URL `/br/`, mesmo
// toggle "Jornada"/"Semana" em português, mas o texto DENTRO do dropdown de rodada em inglês —
// inconsistência real do próprio Oddspedia, não algo que dependa de configuração nossa). Aceita
// os dois, e qualquer outro que comece com um "R" seguido de dígito eventualmente cobre variações
// futuras sem travar a detecção inteira por causa de um texto.
const ROUND_LABEL_PATTERN = /^(RODADA|ROUND)\b/i;

async function ensureJornadaMode(page) {
  try {
    const label = page.locator('span.old-radio__label', { hasText: 'Jornada' }).first();
    if ((await label.count()) === 0) return false;
    for (let attempt = 1; attempt <= 3; attempt += 1) {
      // eslint-disable-next-line no-await-in-loop
      await label.click({ timeout: 3000 });
      // eslint-disable-next-line no-await-in-loop
      await randomDelay(500, 900);
      // eslint-disable-next-line no-await-in-loop
      const current = await currentRoundLabel(page);
      if (ROUND_LABEL_PATTERN.test(current)) return true;
      logger.debug(`[Oddspedia] modo "Jornada" não confirmado (rótulo ainda "${current}", tentativa ${attempt}/3).`);
    }
    return false;
  } catch (err) {
    logger.debug(`Não consegui selecionar o modo "Jornada" (seguindo com o que já estiver selecionado): ${err.message}`);
    return false;
  }
}

async function currentRoundLabel(page) {
  return page
    .locator(ROUND_TOGGLE_SELECTOR)
    .first()
    .innerText()
    .then((t) => t.trim())
    .catch(() => '');
}

// A página tem OUTROS widgets fora da lista de partidas (ex.: ".league-betting-stats-tab",
// um bloco de texto SEO "estatísticas da liga") que reaparecem com os MESMOS links de partida
// sempre, independente da rodada selecionada — confirmado ao vivo: sem excluir isso, esses
// links "fixos" contaminavam toda leitura, mascarando a troca real de rodada. Só aceita
// `a.match-url` que não esteja dentro de um desses widgets.
async function collectMatchLinksOnPage(page) {
  return page.evaluate((pattern) => {
    const re = new RegExp(pattern);
    const anchors = [...document.querySelectorAll('a.match-url')].filter(
      (a) => !a.closest('.league-betting-stats-tab') && !a.closest('.text-content__main'),
    );
    return [...new Set(anchors.map((a) => a.href).filter((h) => re.test(h)))];
  }, MATCH_URL_PATTERN.source);
}

// Abre o dropdown de rodada (idempotente: se algum item já estiver visível, não clica de novo —
// evitaria fechar o que acabou de abrir).
async function openRoundDropdown(page) {
  const jaAberto = await page.locator(ROUND_ITEM_SELECTOR).first().isVisible().catch(() => false);
  if (jaAberto) return;
  await page.locator(ROUND_TOGGLE_SELECTOR).first().click({ timeout: 5000 });
  await randomDelay(300, 700);
}

// Todos os rótulos de rodada disponíveis no dropdown, na ordem em que aparecem na lista (visto
// ao vivo: mais recente primeiro, ex.: "Round 8, Round 7, ..., Round 1") — usado só por
// discoverAllSeasonMatchUrls, pra iterar sem precisar adivinhar quantas rodadas a temporada tem.
async function listAvailableRoundLabels(page) {
  await openRoundDropdown(page);
  const items = page.locator(ROUND_ITEM_SELECTOR);
  const count = await items.count();
  const labels = [];
  for (let i = 0; i < count; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    const text = (await items.nth(i).innerText().catch(() => '')).trim();
    if (text) labels.push(text);
  }
  return labels;
}

// Abre o dropdown e clica no item cujo texto bate com `targetRoundLabel` (comparação
// case-insensitive, texto exatamente como aparece no site — "Round 24" ou "Rodada 24" conforme a
// sessão, ver ROUND_LABEL_PATTERN). Devolve `false` sem lançar se não achar (rodada inexistente,
// ou rótulo digitado diferente do que o site mostra) — quem chama decide o que fazer.
async function selectRoundFromDropdown(page, targetRoundLabel) {
  const target = targetRoundLabel.trim().toUpperCase();
  await openRoundDropdown(page);
  const items = page.locator(ROUND_ITEM_SELECTOR);
  const count = await items.count();
  for (let i = 0; i < count; i += 1) {
    const item = items.nth(i);
    // eslint-disable-next-line no-await-in-loop
    const text = (await item.innerText().catch(() => '')).trim().toUpperCase();
    if (text === target) {
      // eslint-disable-next-line no-await-in-loop
      await item.click({ timeout: 3000 });
      return true;
    }
  }
  return false;
}

// Ao contrário do botão antigo, o dropdown SUBSTITUI o conteúdo (não acumula) — espera duas
// leituras seguidas devolverem o MESMO conjunto não-vazio antes de aceitar como estável (o
// conteúdo às vezes ainda está renderizando quando a primeira leitura acontece logo após o
// clique).
async function waitForMatchListToSettle(page, { maxAttempts = 10 } = {}) {
  let last = await collectMatchLinksOnPage(page);
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    // eslint-disable-next-line no-await-in-loop
    await randomDelay(attempt === 0 ? 500 : 900, attempt === 0 ? 900 : 1600);
    // eslint-disable-next-line no-await-in-loop
    const current = await collectMatchLinksOnPage(page);
    if (current.length > 0 && current.length === last.length && current.every((l) => last.includes(l))) {
      return current;
    }
    last = current;
  }
  return last;
}

// Percorre TODAS as rodadas listadas no dropdown, uma de cada vez, juntando os links de partida
// de cada uma (o conteúdo substitui a cada seleção, então cada rodada contribui só com o que é
// dela — sem precisar calcular diferença contra a leitura anterior).
export async function discoverAllSeasonMatchUrls(page, competitionUrl, onRoundProgress) {
  await page.goto(competitionUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await randomDelay(1500, 3000);
  await ensureJornadaMode(page);

  const labels = await listAvailableRoundLabels(page);
  if (labels.length === 0) {
    logger.warn(`Não encontrei o menu de rodadas em ${competitionUrl} — devolvendo só o que já está na tela.`);
    return collectMatchLinksOnPage(page);
  }
  logger.debug(`[Oddspedia] ${labels.length} rodada(s) disponível(is) no menu: ${labels.join(', ')}.`);

  const all = new Set();
  for (let i = 0; i < labels.length; i += 1) {
    const label = labels[i];
    // eslint-disable-next-line no-await-in-loop
    const selecionou = await selectRoundFromDropdown(page, label);
    if (!selecionou) {
      logger.warn(`[Oddspedia] não consegui selecionar "${label}" no menu — pulando.`);
      continue;
    }
    // eslint-disable-next-line no-await-in-loop
    const links = await waitForMatchListToSettle(page);
    links.forEach((l) => all.add(l));
    logger.debug(`[Oddspedia] ${label}: ${links.length} partida(s) (${all.size} no total até agora).`);
    if (onRoundProgress) onRoundProgress(i + 1, labels.length);
    if (i < labels.length - 1) {
      // eslint-disable-next-line no-await-in-loop
      await randomDelay(1200, 2200);
    }
  }
  return [...all];
}

// Busca só UMA rodada específica (ex.: "Round 24"), em vez da temporada inteira — bem mais
// rápido (não precisa passar por todas as outras) e é o jeito recomendado pra uso contínuo:
// depois da carga inicial da temporada, só a rodada mais nova precisa ser buscada a cada semana.
// `targetRoundLabel` vazio/nulo devolve a rodada atual (a que já aparece ao abrir a
// página, sem nenhum clique) — o caminho mais rápido e seguro de todos. Rodadas anteriores à
// atual são alcançadas clicando "anterior" até achar o rótulo pedido, mesma técnica (e mesmas
// esperas/novas tentativas) de discoverAllSeasonMatchUrls, só que parando assim que encontra o
// alvo em vez de continuar até o início da temporada.
export async function discoverRoundMatchUrls(page, competitionUrl, targetRoundLabel) {
  await page.goto(competitionUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await randomDelay(1500, 3000);
  await ensureJornadaMode(page);

  const label = await currentRoundLabel(page);
  const target = targetRoundLabel?.trim().toUpperCase();
  if (!target || label.toUpperCase() === target) {
    const links = await collectMatchLinksOnPage(page);
    logger.debug(`[Oddspedia] rodada atual (${label}): ${links.length} partida(s).`);
    return links;
  }

  const selecionou = await selectRoundFromDropdown(page, targetRoundLabel);
  if (!selecionou) {
    logger.warn(`[Oddspedia] não achei "${targetRoundLabel}" no menu de rodadas em ${competitionUrl}.`);
    return [];
  }
  const links = await waitForMatchListToSettle(page);
  logger.debug(`[Oddspedia] achou "${targetRoundLabel}": ${links.length} partida(s).`);
  return links;
}

// O <title> da página de partida vem no formato "TimeA x TimeB Placar ao Vivo, ..." pra partidas
// futuras/ao vivo, ou "TimeA x TimeB Resultados, ..." pra já finalizadas (confirmado via inspeção
// real de ambos os casos durante a investigação desta feature) — abre a página só pra ler o
// título, sem precisar da aba Odds nem de nenhum fetch de API ainda (isso é decisão de
// descoberta, não de coleta).
const MATCH_TITLE_PATTERN = /^(.+?)\s+x\s+(.+?)\s+(?:Placar|Ao Vivo|Resultados|$)/i;
// Visto ao vivo (usuário observou e confirmou): numa varredura longa de ~159 navegações
// sequenciais, uma página ocasionalmente fica com o título travado em "Loading ..." (a
// navegação de fato terminou — domcontentloaded disparou — mas o app cliente nunca hidrata o
// título real, precisando de reload manual pra sair desse estado). Detecta esse caso
// especificamente e tenta de novo com um goto fresco, em vez de aceitar o título quebrado.
const STUCK_LOADING_TITLE_PATTERN = /^Loading\b/i;

export async function extractTeamNamesFromMatchPage(page, matchUrl, { maxAttempts = 3 } = {}) {
  let lastTitle = '';
  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    // eslint-disable-next-line no-await-in-loop
    await page.goto(matchUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    // eslint-disable-next-line no-await-in-loop
    await randomDelay(attempt === 1 ? 800 : 2000, attempt === 1 ? 1500 : 3200);
    // eslint-disable-next-line no-await-in-loop
    lastTitle = await page.title();
    if (STUCK_LOADING_TITLE_PATTERN.test(lastTitle.trim())) {
      logger.debug(`[Oddspedia] título travado em "${lastTitle}" (tentativa ${attempt}/${maxAttempts}) em ${matchUrl} — tentando de novo.`);
      continue;
    }
    const match = lastTitle.match(MATCH_TITLE_PATTERN);
    if (match) {
      return { homeTeam: match[1].trim(), awayTeam: match[2].trim() };
    }
    logger.warn(`Não consegui extrair os times do título "${lastTitle}" (${matchUrl}).`);
    return null;
  }
  logger.warn(`Página travada em "${lastTitle}" mesmo após ${maxAttempts} tentativa(s) em ${matchUrl}.`);
  return null;
}

// Fase 1 (rápida): junta os links de partida — a temporada inteira (discoverAllSeasonMatchUrls)
// ou só uma rodada específica (discoverRoundMatchUrls) quando `roundLabel` é informado (ex.:
// "Rodada 24" — igual aparece no seletor do Oddspedia; vazio/nulo busca a rodada atual).
// Fase 2 (mais lenta, 1 navegação por partida): pra cada link, extrai o par de times pelo
// título e tenta casar contra uma partida já cadastrada no EntreOdds pra esse campeonato — via
// vínculo de time confirmado pelo admin quando existir (findMatchByTeamAliases, mais confiável),
// com fallback pro casamento estrito por texto (findMatchByTeamNames, nunca fuzzy) quando um dos
// dois times ainda não tem vínculo salvo. Não grava nada — devolve a lista pro admin revisar
// antes de confirmar a coleta. `onProgress({ phase, done, total })` reporta as duas fases
// separadamente, já que a fase 1 é rápida (dezenas de rodadas) e a fase 2 é lenta (uma
// navegação real por partida — pode ser uma temporada inteira, centenas de partidas).
export async function linkCompetitionMatches(page, competitionName, competitionUrl, onProgress, roundLabel) {
  // `roundLabel === undefined` (5º argumento omitido) = temporada inteira; qualquer valor
  // presente (inclusive string vazia, que discoverRoundMatchUrls trata como "rodada atual") =
  // só aquela rodada.
  const urls = roundLabel === undefined
    ? await discoverAllSeasonMatchUrls(page, competitionUrl, (done, total) => {
        if (onProgress) onProgress({ phase: 'rounds', done, total });
      })
    : await discoverRoundMatchUrls(page, competitionUrl, roundLabel);
  const results = [];
  for (let i = 0; i < urls.length; i++) {
    const url = urls[i];
    // Uma navegação individual falhando (timeout, erro de rede pontual) não pode derrubar a
    // descoberta inteira — visto em produção: numa temporada de ~180 partidas, uma falha na
    // partida 154 perdia TODO o progresso já feito (job inteiro virava "failed", results=null).
    // Registra essa partida como sem correspondência (o admin sempre pode vincular manualmente
    // depois) e segue pra próxima.
    let names = null;
    try {
      names = await extractTeamNamesFromMatchPage(page, url);
    } catch (err) {
      logger.warn(`[Oddspedia] Falha ao abrir ${url}: ${err.message}`);
    }
    let matchedEntreOddsMatch = null;
    if (names) {
      matchedEntreOddsMatch = await findMatchByTeamAliases(competitionName, names.homeTeam, names.awayTeam);
      if (!matchedEntreOddsMatch) {
        matchedEntreOddsMatch = await findMatchByTeamNames(competitionName, names.homeTeam, names.awayTeam);
      }
    }
    results.push({
      oddspediaUrl: url,
      oddspediaMatchKey: extractMatchKey(url),
      homeTeamGuess: names?.homeTeam ?? null,
      awayTeamGuess: names?.awayTeam ?? null,
      matchedMatchId: matchedEntreOddsMatch?.id ?? null,
      matchedHomeTeamName: matchedEntreOddsMatch?.home_team_name ?? null,
      matchedAwayTeamName: matchedEntreOddsMatch?.away_team_name ?? null,
    });
    if (onProgress) onProgress({ phase: 'matches', done: i + 1, total: urls.length });
    if (i < urls.length - 1) await randomDelay(600, 1200);
  }
  return results;
}
