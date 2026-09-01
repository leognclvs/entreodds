import logger from '../core/logger.js';
import { extractMatchKey, randomDelay } from './client.js';
import { findMatchByTeamNames, findMatchByTeamAliases } from './sync.js';

// Aceita opcionalmente `?m=<id>` no fim — partidas do primeiro turno cujo slug/número já foi
// reaproveitado pelo returno (segundo turno) vêm decoradas com esse parâmetro de desambiguação
// direto no link da listagem (ver client.js#extractMatchKey e a investigação do matchId real).
// Rejeitar essas URLs aqui (regex antigo não aceitava query string nenhuma) descartava a partida
// certa da descoberta inteira assim que o returno era jogado — silencioso, sem warning nenhum.
const MATCH_URL_PATTERN = /^https:\/\/oddspedia\.com\/br\/futebol\/[a-z0-9-]+-\d+\/?(?:\?m=\d+)?$/;

// A página do campeonato tem um seletor "Jornada"/"Semana" (radio) + navegação de rodada — por
// padrão mostra só a rodada atual (~10 partidas). Não existe nenhuma API de "todas as partidas
// da temporada" (testado sistematicamente: getMatches/getFixtures/getSchedule/getResults/
// getLeagueEvents/getRoundMatches e variações, todas 404, exceto getMatchList que existe mas
// devolve 400 sem eu conseguir descobrir os parâmetros certos).
//
// IMPORTANTE — dropdown de rodadas (".old-dropdown__list-item") é decorativo, não usar: mesmo
// clicando um item específico (com scroll real, confirmando que o texto do seletor mudou pro
// esperado), a lista de partidas embaixo NUNCA atualizava de verdade — ficava sempre mostrando a
// rodada atual, disfarçada sob o rótulo certo (confirmado comparando contra o banco: o "Rodada 1"
// selecionado pelo dropdown devolvia os mesmos times da Rodada 23 real). Os botões de navegação
// ANTERIOR/PRÓXIMA (".ml-pagination__btn--prev/--next") são os únicos que de fato disparam uma
// atualização real de conteúdo — e cada clique ACUMULA (soma) o conteúdo da rodada nova ao que já
// estava na tela, em vez de substituir, então nem precisa "resetar" nada entre cliques.
const DROPDOWN_SCOPE = '.match-list-league-subnav__list';
const PREV_BUTTON = '.ml-pagination__btn--prev';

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
    .locator(`${DROPDOWN_SCOPE} .old-dropdown__toggle`)
    .first()
    .innerText()
    .then((t) => t.trim())
    .catch(() => '');
}

// A página tem OUTROS widgets fora da lista de partidas (ex.: ".league-betting-stats-tab",
// um bloco de texto SEO "estatísticas da liga") que reaparecem com os MESMOS links de partida
// sempre, independente da rodada selecionada — confirmado ao vivo: sem excluir isso, esses
// links "fixos" contaminavam toda leitura, mascarando a troca real de rodada (parecia que
// clicar em rodadas diferentes sempre devolvia o mesmo conjunto). Só aceita `a.match-url` que
// não esteja dentro de um desses widgets.
async function collectMatchLinksOnPage(page) {
  return page.evaluate((pattern) => {
    const re = new RegExp(pattern);
    const anchors = [...document.querySelectorAll('a.match-url')].filter(
      (a) => !a.closest('.league-betting-stats-tab') && !a.closest('.text-content__main'),
    );
    return [...new Set(anchors.map((a) => a.href).filter((h) => re.test(h)))];
  }, MATCH_URL_PATTERN.source);
}

// Parte da rodada atual (o padrão ao carregar a página) e clica "anterior" repetidamente,
// acumulando os links de partida a cada passo (o próprio site já acumula o conteúdo na tela em
// vez de substituir — confirmado ao vivo). Pára quando o rótulo da rodada para de mudar (chegou
// no início da temporada) ou depois de `maxSteps` cliques, o que vier primeiro — 38 rodadas é o
// máximo real do Brasileirão, então uma margem de segurança cobre qualquer campeonato com menos
// ou mais rodadas sem precisar saber o total de antemão.
export async function discoverAllSeasonMatchUrls(page, competitionUrl, onRoundProgress, { maxSteps = 45 } = {}) {
  await page.goto(competitionUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await randomDelay(1500, 3000);
  await ensureJornadaMode(page);

  const prevBtn = page.locator(PREV_BUTTON).first();
  if ((await prevBtn.count()) === 0) {
    logger.warn(`Não encontrei o botão de rodada anterior em ${competitionUrl} — devolvendo só o que já está na tela.`);
    return collectMatchLinksOnPage(page);
  }

  const all = new Set(await collectMatchLinksOnPage(page));
  let lastLabel = await currentRoundLabel(page);
  logger.debug(`[Oddspedia] rodada inicial (${lastLabel}): ${all.size} partida(s).`);

  // A página ACUMULA o conteúdo de cada rodada visitada em vez de substituir (times, odds,
  // widgets inteiros ficam todos no DOM ao mesmo tempo) — confirmado ao vivo (usuário): depois de
  // ~20 rodadas acumuladas a aba trava de verdade e precisa recarregar manualmente pra
  // continuar. O botão "desabilitado"/rótulo "parou de mudar" que a gente lia nesse ponto era só
  // a página travada, não o início real da temporada. Recarrega periodicamente pra aliviar o DOM
  // acumulado, depois reclica rápido (sem esperar cada rodada de novo, essas já estão no Set)
  // até voltar pra onde parou.
  const RELOAD_EVERY_STEPS = 8;

  for (let step = 1; step <= maxSteps; step += 1) {
    if (step > 1 && (step - 1) % RELOAD_EVERY_STEPS === 0) {
      logger.debug(`[Oddspedia] recarregando a página pra evitar travamento por acúmulo (parada em "${lastLabel}", ${all.size} partida(s) até agora).`);
      // eslint-disable-next-line no-await-in-loop
      await page.reload({ waitUntil: 'domcontentloaded', timeout: 30000 });
      // eslint-disable-next-line no-await-in-loop
      await randomDelay(1500, 2500);
      // eslint-disable-next-line no-await-in-loop
      await ensureJornadaMode(page);
      let resyncLabel = await currentRoundLabel(page);
      let resyncSteps = 0;
      while (resyncLabel !== lastLabel && resyncSteps < maxSteps) {
        // eslint-disable-next-line no-await-in-loop
        const resyncDisabled = await prevBtn.evaluate((el) => el.classList.contains('disabled')).catch(() => false);
        if (resyncDisabled) break;
        // eslint-disable-next-line no-await-in-loop
        await prevBtn.click({ timeout: 3000 }).catch(() => {});
        // eslint-disable-next-line no-await-in-loop
        await randomDelay(500, 900);
        // eslint-disable-next-line no-await-in-loop
        resyncLabel = await currentRoundLabel(page);
        resyncSteps += 1;
      }
      logger.debug(`[Oddspedia] de volta em "${resyncLabel}" depois de recarregar (${resyncSteps} clique(s) de resync).`);
    }

    // eslint-disable-next-line no-await-in-loop
    const disabled = await prevBtn.evaluate((el) => el.classList.contains('disabled')).catch(() => false);
    if (disabled) {
      logger.debug(`[Oddspedia] botão "anterior" desabilitado (parou em "${lastLabel}") — início real da temporada.`);
      break;
    }
    try {
      await prevBtn.click({ timeout: 3000 });
      // Confirmado ao vivo: um humano clicando manualmente pela mesma seta chega até o início
      // da temporada sem problema — só a versão automatizada, rápida (~3,5s por rodada), parava
      // de trazer conteúdo novo depois de ~18 passos seguidos. Ritmo bem mais espaçado (pausa
      // real de alguns segundos aqui, não só nas tentativas extras abaixo) pra não parecer um
      // volume de requisições possível só pra automação.
      await randomDelay(2500, 4000);
      const label = await currentRoundLabel(page);
      if (!label || label === lastLabel) {
        logger.debug(`[Oddspedia] rodada não mudou mais (parou em "${lastLabel}") — chegou no início da temporada.`);
        break;
      }
      lastLabel = label;

      // O rótulo muda mas o conteúdo renderiza aos poucos (visto ao vivo: numa rodada de 10
      // partidas, a primeira leitura às vezes só pega 2-3 links, o resto aparece nas leituras
      // seguintes). Parar assim que o total CRESCESSE uma vez (comportamento antigo) avançava pra
      // próxima rodada com a maioria das partidas daquela semana ainda faltando — confirmado ao
      // vivo comparando a média real (10 partidas/rodada, 20 times) contra o que a descoberta
      // capturava (~7,2/rodada). Agora só considera a rodada completa depois de uma leitura EXTRA
      // que não traga nada novo, confirmando que o crescimento parou de verdade — não no primeiro
      // sinal de crescimento.
      let lastSize = all.size;
      let grewAtLeastOnce = false;
      let stableAfterGrowth = false;
      let attempts = 0;
      const maxAttempts = 8;
      while (!stableAfterGrowth && attempts < maxAttempts) {
        attempts += 1;
        // eslint-disable-next-line no-await-in-loop
        await randomDelay(attempts === 1 ? 300 : 1200, attempts === 1 ? 700 : 2200);
        // eslint-disable-next-line no-await-in-loop
        const links = await collectMatchLinksOnPage(page);
        links.forEach((l) => all.add(l));
        if (all.size > lastSize) {
          grewAtLeastOnce = true;
          lastSize = all.size;
        } else if (grewAtLeastOnce) {
          stableAfterGrowth = true;
        }
      }
      logger.debug(
        `[Oddspedia] ${label}: ${all.size} partida(s) acumulada(s) até agora (${attempts} leitura(s) nesta rodada).`,
      );
    } catch (err) {
      logger.warn(`[Oddspedia] Falha navegando pra rodada anterior (passo ${step}) em ${competitionUrl}: ${err.message}`);
      break;
    }
    if (onRoundProgress) onRoundProgress(step, maxSteps);
  }
  return [...all];
}

// Busca só UMA rodada específica (ex.: "Rodada 24"), em vez da temporada inteira — bem mais
// rápido (não precisa passar por todas as rodadas anteriores) e é o jeito recomendado pra uso
// contínuo: depois da carga inicial da temporada, só a rodada mais nova precisa ser buscada a
// cada semana. `targetRoundLabel` vazio/nulo devolve a rodada atual (a que já aparece ao abrir a
// página, sem nenhum clique) — o caminho mais rápido e seguro de todos. Rodadas anteriores à
// atual são alcançadas clicando "anterior" até achar o rótulo pedido, mesma técnica (e mesmas
// esperas/novas tentativas) de discoverAllSeasonMatchUrls, só que parando assim que encontra o
// alvo em vez de continuar até o início da temporada.
export async function discoverRoundMatchUrls(page, competitionUrl, targetRoundLabel) {
  await page.goto(competitionUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await randomDelay(1500, 3000);
  await ensureJornadaMode(page);

  let label = await currentRoundLabel(page);
  let seenBefore = new Set(await collectMatchLinksOnPage(page));

  const target = targetRoundLabel?.trim().toUpperCase();
  if (!target || label.toUpperCase() === target) {
    logger.debug(`[Oddspedia] rodada atual (${label}): ${seenBefore.size} partida(s).`);
    return [...seenBefore];
  }

  const prevBtn = page.locator(PREV_BUTTON).first();
  if ((await prevBtn.count()) === 0) {
    logger.warn(`Não encontrei o botão de rodada anterior em ${competitionUrl}.`);
    return [];
  }

  const maxSteps = 45;
  for (let step = 1; step <= maxSteps; step += 1) {
    // eslint-disable-next-line no-await-in-loop
    const disabled = await prevBtn.evaluate((el) => el.classList.contains('disabled')).catch(() => false);
    if (disabled) {
      logger.warn(`[Oddspedia] chegou no início da temporada (parou em "${label}") sem achar "${targetRoundLabel}".`);
      return [];
    }
    // eslint-disable-next-line no-await-in-loop
    await prevBtn.click({ timeout: 3000 });
    // eslint-disable-next-line no-await-in-loop
    await randomDelay(2500, 4000);
    // eslint-disable-next-line no-await-in-loop
    const newLabel = await currentRoundLabel(page);
    if (!newLabel || newLabel === label) {
      logger.warn(`[Oddspedia] rótulo parou de mudar em "${label}" — não achei "${targetRoundLabel}".`);
      return [];
    }
    label = newLabel;

    // Mesma correção de discoverAllSeasonMatchUrls: só considera estável depois de uma leitura
    // extra sem crescimento, não no primeiro sinal de crescimento (ver comentário lá).
    // eslint-disable-next-line no-await-in-loop
    let allNow = new Set(await collectMatchLinksOnPage(page));
    let lastSize = allNow.size;
    let grewAtLeastOnce = allNow.size > seenBefore.size;
    let stableAfterGrowth = false;
    let attempts = 0;
    const maxAttempts = 8;
    while (!stableAfterGrowth && attempts < maxAttempts) {
      attempts += 1;
      // eslint-disable-next-line no-await-in-loop
      await randomDelay(attempts === 1 ? 300 : 1200, attempts === 1 ? 700 : 2200);
      // eslint-disable-next-line no-await-in-loop
      allNow = new Set(await collectMatchLinksOnPage(page));
      if (allNow.size > lastSize) {
        grewAtLeastOnce = true;
        lastSize = allNow.size;
      } else if (grewAtLeastOnce) {
        stableAfterGrowth = true;
      }
    }
    // Só as partidas NOVAS desde antes desse clique pertencem a essa rodada — o site acumula
    // conteúdo em vez de substituir (ver discoverAllSeasonMatchUrls), então precisa da diferença.
    const thisRoundLinks = [...allNow].filter((l) => !seenBefore.has(l));
    seenBefore = allNow;

    if (label.toUpperCase() === target) {
      logger.debug(`[Oddspedia] achou "${label}": ${thisRoundLinks.length} partida(s).`);
      return thisRoundLinks;
    }
  }
  logger.warn(`[Oddspedia] não achei "${targetRoundLabel}" depois de ${maxSteps} passo(s).`);
  return [];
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
