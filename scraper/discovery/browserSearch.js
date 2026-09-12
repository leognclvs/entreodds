// Busca de campeonatos 100% via navegação real (Playwright) na caixa de busca do cabeçalho do
// sofascore.com — em nenhum momento este módulo navega para /api/v1/search/* nem faz qualquer
// fetch()/chamada HTTP manual. A caixa de busca fica atrás de um gatilho ("Pesquisar no
// Sofascore" / atalho Ctrl+K) que precisa ser aberto antes de aparecer (ver openSearchPanel,
// mudança de layout confirmada em 2026-08 — antes ficava sempre visível, sem precisar de clique).
// Uma vez aberta, os resultados aparecem como links já renderizados:
//
//   <a href="/football/tournament/england/premier-league/17">...</a>
//
// tournamentId, slug, sport e country são extraídos DIRETAMENTE desse href — sem depender de
// __NEXT_DATA__, de nenhuma estrutura JS interna do site (que pode mudar sem aviso) nem de
// nenhuma resposta de API.
//
// Se a página do site internamente disparar alguma chamada de rede para sugerir resultados
// enquanto o usuário digita (comportamento normal de qualquer caixa de busca com autocomplete),
// isso é tráfego orgânico do PRÓPRIO site reagindo à nossa digitação real — não é este código
// chamando a API, é exatamente o que o navegador de um visitante real dispararia.
import config from './config.js';
import logger from './logger.js';
import { sleep } from './utils.js';
import { SearchBoxNotFoundError } from './errors.js';

const SEARCH_PLACEHOLDER_RE = /search matches/i;
const RESULT_HREF_RE = /^\/([a-z0-9-]+)\/tournament\/([a-z0-9-]+)\/([a-z0-9-]+)\/(\d+)$/;

// Frases conhecidas de páginas de desafio/bloqueio anti-bot (Cloudflare, PerimeterX, DataDome,
// Akamai, etc.) — usadas só para diagnóstico melhor no erro, nunca para tentar contornar nada.
// Se algum destes indícios aparecer no HTML no lugar da SPA normal, o problema não é a busca em
// si, é o IP do servidor sendo desafiado antes mesmo de a página carregar.
const BLOCK_HINTS = [
  'checking your browser',
  'cf-browser-verification',
  'attention required',
  'access denied',
  'unusual traffic',
  'just a moment',
  'ddos protection by',
  'are you a human',
  'verify you are human',
  'captcha',
];

// Conta requests de rede em andamento durante uma tentativa (independente da captura JSON via
// CDP em browserSession.js, que só guarda respostas JSON) — a única forma de distinguir "a
// página está processando/renderizando devagar" de "as requisições nem estão terminando" (ex.:
// conexão aceita mas nunca respondida, um jeito comum de limitar tráfego suspeito sem devolver
// um 403 explícito). Ver diagnosePageState, campo `requests`.
function trackRequests(page) {
  const counts = { started: 0, finished: 0, failed: 0 };
  const onRequest = () => { counts.started += 1; };
  const onFinished = () => { counts.finished += 1; };
  const onFailed = () => { counts.failed += 1; };
  page.on('request', onRequest);
  page.on('requestfinished', onFinished);
  page.on('requestfailed', onFailed);
  return {
    counts,
    pending: () => counts.started - counts.finished - counts.failed,
    stop() {
      page.off('request', onRequest);
      page.off('requestfinished', onFinished);
      page.off('requestfailed', onFailed);
    },
  };
}

// Coleta o que dá pra observar da página quando algo esperado (ex.: a caixa de busca) não
// aparece, para o erro final nunca ser só "timeout" sem nenhum contexto (ver errors.js,
// SearchBoxNotFoundError). Best-effort: qualquer falha aqui não deve mascarar o erro original.
// `requestTracker` (opcional) soma contagem de requests em andamento/concluídas/falhas — crucial
// para diferenciar "a SPA está renderizando devagar" (requests OK, DOM ainda incompleto) de
// "as requisições estão travadas" (poucas/nenhuma request terminou, mesmo depois de dezenas de
// segundos) — este segundo caso é o indício mais forte de limitação de rede pelo host/CDN, não
// de CPU insuficiente.
async function diagnosePageState(page, requestTracker) {
  const diag = {
    title: null,
    url: null,
    blockedHint: null,
    readyState: null,
    bodyChildCount: null,
    scriptCount: null,
    htmlSnippet: null,
    requests: requestTracker
      ? { ...requestTracker.counts, pending: requestTracker.pending() }
      : null,
  };
  try {
    diag.title = await page.title();
  } catch {
    // ignore
  }
  try {
    diag.url = page.url();
  } catch {
    // ignore
  }
  try {
    // Trecho bruto do HTML recebido — mais confiável que qualquer heurística (BLOCK_HINTS,
    // contagem de elementos) para descobrir o que o servidor realmente devolveu quando nada mais
    // bate: pode ser uma página de fato quase vazia (bloqueio silencioso sem banner de "checking
    // your browser"), um erro de servidor disfarçado de 200, ou a página real com algo só
    // inesperado nela.
    const domState = await page.evaluate(() => ({
      readyState: document.readyState,
      bodyChildCount: document.body ? document.body.children.length : 0,
      scriptCount: document.scripts.length,
      htmlSnippet: document.documentElement ? document.documentElement.outerHTML.slice(0, 2000) : null,
    }));
    Object.assign(diag, domState);
  } catch {
    // ignore
  }
  try {
    const bodyText = (await page.locator('body').innerText({ timeout: 2000 })).toLowerCase();
    diag.blockedHint = BLOCK_HINTS.find((hint) => bodyText.includes(hint)) ?? null;
  } catch {
    // ignore
  }
  return diag;
}

function randomBetween(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

async function randomWait(range) {
  await sleep(randomBetween(range.min, range.max));
}

// Move o mouse até um ponto aleatório dentro do elemento antes de interagir com ele — um clique
// que "teletransporta" o cursor é um dos sinais mais óbvios de automação.
async function humanMouseMoveTo(page, locator) {
  try {
    const box = await locator.boundingBox();
    if (!box) return;
    const x = box.x + box.width * (0.3 + Math.random() * 0.4);
    const y = box.y + box.height * (0.3 + Math.random() * 0.4);
    await page.mouse.move(x, y, { steps: randomBetween(8, 22) });
  } catch {
    // Best-effort — nunca deve derrubar a busca por causa de um movimento de mouse.
  }
}

// Digita caractere a caractere com uma pausa aleatória entre cada um, em vez do delay fixo que
// `locator.type()`/`pressSequentially()` aplicariam.
async function typeHumanLike(page, text) {
  for (const ch of text) {
    // eslint-disable-next-line no-await-in-loop
    await page.keyboard.type(ch);
    // eslint-disable-next-line no-await-in-loop
    await sleep(randomBetween(config.humanLike.typeDelayMs.min, config.humanLike.typeDelayMs.max));
  }
}

// Vários sites de consentimento de cookies diferentes (OneTrust é o mais comum) — tenta cada
// seletor plausível, sem erro se nenhum banner aparecer (ex.: já aceito nesta sessão/região).
async function acceptCookiesIfPresent(page) {
  const selectors = [
    '#onetrust-accept-btn-handler',
    'button:has-text("Accept all")',
    'button:has-text("Accept All")',
    'button:has-text("Aceitar tudo")',
    'button:has-text("Aceitar")',
    'button:has-text("Accept")',
  ];
  for (const selector of selectors) {
    try {
      const btn = page.locator(selector).first();
      if (await btn.isVisible({ timeout: 1200 })) {
        await humanMouseMoveTo(page, btn);
        await btn.click({ timeout: 2000 });
        logger.info('[DISCOVERY] Cookies aceitos.');
        await randomWait(config.humanLike.afterCookiesMs);
        return true;
      }
    } catch {
      // Seletor não encontrado/não clicável — tenta o próximo.
    }
  }
  return false;
}

// Overlay/modal genérico (promoção, prompt de app, pesquisa de satisfação etc.) além do banner
// de cookies — visto em produção interceptando o clique na caixa de busca mesmo com o elemento
// já localizado e "visível" (o Playwright resolve o locator normalmente, mas o clique falha
// porque um backdrop de modal cobre a tela por cima). Diferente do banner de cookies, não dá pra
// prever o conteúdo/seletor exato desses popups (mudam, são A/B testados, aparecem só às vezes
// depois de alguns segundos) — por isso a estratégia é genérica: Escape primeiro (fecha a
// maioria dos modais sem precisar saber o que é), e se ainda houver um backdrop visível
// bloqueando, tenta um botão de fechar genérico ou clica no canto do próprio backdrop (fora do
// conteúdo do modal), que costuma fechá-lo nesse padrão de UI.
async function dismissOverlaysIfPresent(page) {
  // `.isVisible()` (sem depender do atributo `hidden`) checa o estado renderizado de verdade —
  // não importa qual mecanismo o site usa pra mostrar/esconder (atributo, classe, display,
  // visibility), Playwright resolve isso sozinho a partir do layout computado.
  const backdrop = page.locator('.z_modalBackdrop').first();
  if (!(await backdrop.isVisible().catch(() => false))) return;

  // Só aperta Escape se JÁ confirmamos que existe um overlay indesejado (`.z_modalBackdrop`) —
  // antes apertava sempre, incondicionalmente, no início da função. Isso quebrou depois que a
  // busca do Sofascore virou um painel tipo Ctrl+K (ver openSearchPanel): Escape fecha esse
  // painel igual fecharia qualquer overlay de promoção, e como esta função roda a cada tentativa
  // de clique (clickResilient), fechava a própria busca que acabávamos de abrir antes do clique
  // no campo de texto conseguir acontecer — confirmado ao vivo (o clique só falhava quando
  // passava por aqui; isolado, sem essa chamada, funcionava de primeira).
  await page.keyboard.press('Escape').catch(() => {});
  await sleep(200);
  if (!(await backdrop.isVisible().catch(() => false))) return;

  // Tenta um botão de fechar plausível primeiro — cobre mais variações de rótulo/atributo que a
  // versão anterior (só aria-label="close"/"fechar"), já que o popup visto em produção
  // (promoção/pesquisa/app-prompt) muda de conteúdo e é A/B testado, então o botão certo não tem
  // um seletor fixo confiável.
  const closeBtn = page
    .locator(
      [
        '.z_modalBackdrop button[aria-label*="close" i]',
        '.z_modalBackdrop button[aria-label*="fechar" i]',
        '.z_modalBackdrop [data-testid*="close" i]',
        '.z_modalBackdrop button:has-text("×")',
        '.z_modalBackdrop button:has-text("✕")',
      ].join(', '),
    )
    .first();
  if (await closeBtn.isVisible().catch(() => false)) {
    await closeBtn.click({ timeout: 1500 }).catch(() => {});
    await sleep(200);
    if (!(await backdrop.isVisible().catch(() => false))) return;
  }

  // Clique fora do conteúdo do modal, no canto do próprio backdrop — funciona pra a maioria dos
  // padrões de "clique fora fecha", mas não para todos.
  await backdrop.click({ position: { x: 5, y: 5 }, timeout: 1500 }).catch(() => {});
  await sleep(200);
  if (!(await backdrop.isVisible().catch(() => false))) return;

  // Último recurso: remove o backdrop direto do DOM. Não simula uma interação real, mas também
  // não dispara nenhuma chamada de rede nem manda nada pro servidor — só limpa um obstáculo
  // visual que nenhuma tentativa "educada" acima conseguiu fechar. Visto em produção: alguns
  // popups não fecham por Escape nem por clique fora, só por um botão interno cujo
  // seletor/rótulo muda a cada teste A/B — forçar a remoção evita depender de adivinhar certo
  // toda vez, e é seguro porque só afeta o DOM local desta página, sem enviar nada ao servidor.
  await page.evaluate(() => {
    document.querySelectorAll('.z_modalBackdrop').forEach((el) => el.remove());
  }).catch(() => {});
}

// Clica em `locator` tolerando um overlay/modal que intercepta o clique e pode aparecer/sumir
// durante a espera — em vez de uma única tentativa longa (onde o Playwright reage sozinho a
// mudanças de layout, mas nunca tenta FECHAR o que está bloqueando), faz várias tentativas
// curtas, dispensando overlays ANTES de cada uma (não só depois de uma falhar): um popup que
// aparece bem no início do clique consumia os 6s inteiros de retry interno do Playwright sem
// nenhuma chance de ser fechado, já que o dismiss antigo só rodava DEPOIS do timeout inteiro
// estourar — visto em produção (timeout de 6s inteiro gasto tentando clicar através do mesmo
// backdrop, 15+ tentativas internas do Playwright, todas bloqueadas).
async function clickResilient(page, locator, { attempts = 6, attemptTimeoutMs = 3000 } = {}) {
  let lastErr;
  for (let i = 0; i < attempts; i += 1) {
    // eslint-disable-next-line no-await-in-loop
    await dismissOverlaysIfPresent(page);
    try {
      // eslint-disable-next-line no-await-in-loop
      await locator.click({ timeout: attemptTimeoutMs });
      return;
    } catch (err) {
      lastErr = err;
      // eslint-disable-next-line no-await-in-loop
      await sleep(300);
    }
  }
  // Último recurso: o elemento passou em `waitFor({state:'visible'})` (existe, tem tamanho,
  // não está com display/visibility escondendo) mas o clique "de verdade" ainda falha — sinal de
  // que algo sem seletor previsível está sobrepondo por cima (ex.: uma camada de transição do
  // modal que abriu, ainda animando). `force:true` pula só a checagem de "nada por cima", não a
  // de visibilidade — razoável aqui porque já confirmamos visibilidade antes de chegar a este
  // ponto.
  try {
    await locator.click({ timeout: attemptTimeoutMs, force: true });
    return;
  } catch (err) {
    lastErr = err;
  }
  throw lastErr;
}

function parseFollowerCount(text) {
  if (!text) return 0;
  const m = String(text).trim().match(/^([\d.]+)\s*([kKmM]?)$/);
  if (!m) return 0;
  const num = Number.parseFloat(m[1]);
  const mult = m[2].toLowerCase() === 'k' ? 1e3 : m[2].toLowerCase() === 'm' ? 1e6 : 1;
  return Math.round(num * mult);
}

// Placeholder genérico (multi-idioma) usado só como 2º fallback, caso o site sirva uma versão
// não-inglesa para o IP do servidor (ver browserSession.js#open, que já fixa locale/Accept-Language
// para tentar evitar isso, mas sem garantia — CDNs podem decidir por geolocalização de IP mesmo
// assim).
const FALLBACK_PLACEHOLDER_RE = /search|pesquis|buscar|procurar|rechercher|suchen|cerca/i;

// O Sofascore passou a esconder a caixa de busca atrás de um gatilho ("Pesquisar no Sofascore",
// com dica de atalho "Ctrl+K" visível ao lado) em vez de deixá-la sempre visível no header como
// documentado no topo deste arquivo — confirmado por captura de tela real em 2026-08: o campo só
// existe/fica visível depois de abrir esse painel. Sem isso, findSearchInput nunca via nada pra
// esperar e a busca inteira parecia "bloqueada" (mesmo sintoma de um desafio anti-bot, mas a causa
// real era só o seletor não abrir mais o painel). Tenta o atalho de teclado primeiro — não depende
// de idioma nem do texto exato do botão, então sobrevive a variações regionais/A-B — com clique em
// candidatos plausíveis como reforço. Tolerante a falha: se o painel já estiver visível (layout
// antigo) ou nada disso funcionar, segue para findSearchInput normalmente, que ainda tenta achar
// um input já visível de qualquer forma.
async function openSearchPanel(page) {
  const alreadyVisible = async () =>
    (await page.getByPlaceholder(SEARCH_PLACEHOLDER_RE).first().isVisible().catch(() => false)) ||
    (await page.getByPlaceholder(FALLBACK_PLACEHOLDER_RE).first().isVisible().catch(() => false));

  if (await alreadyVisible()) return;

  await page.keyboard.press('Control+K').catch(() => {});
  await sleep(300);
  if (await alreadyVisible()) return;

  const triggerSelectors = [
    'button:has-text("Pesquisar no Sofascore")',
    'button:has-text("Search")',
    '[aria-label*="search" i]',
    '[aria-label*="pesquis" i]',
    '[data-testid*="search" i]',
  ];
  for (const sel of triggerSelectors) {
    try {
      const btn = page.locator(sel).first();
      if (await btn.isVisible({ timeout: 800 })) {
        await humanMouseMoveTo(page, btn);
        await btn.click({ timeout: 1500 });
        await sleep(300);
        return;
      }
    } catch {
      // seletor não encontrado/não clicável — tenta o próximo
    }
  }
}

// Localiza a caixa de busca com estratégias em ordem de confiança decrescente: (1) placeholder
// exato conhecido, (2) placeholder genérico de busca em outros idiomas, (3) qualquer input de
// texto visível dentro de header/nav/[role=search] — último recurso para layouts sem nenhum
// placeholder reconhecível. A maior parte do orçamento (80%) vai para o (1): se a página ainda
// não hidratou o suficiente para ele aparecer, provavelmente também não hidratou o suficiente
// para (2)/(3) — o gargalo normalmente não é "o seletor está errado", é "a SPA ainda não
// terminou de renderizar" (comum em containers com CPU limitada, ex.: Railway) — então dar mais
// tempo ao seletor mais confiável rende mais do que dividir igualmente entre os três.
async function findSearchInput(page, totalTimeoutMs) {
  const primaryTimeout = Math.max(Math.floor(totalTimeoutMs * 0.8), totalTimeoutMs - 6000);
  const primary = page.getByPlaceholder(SEARCH_PLACEHOLDER_RE).first();
  try {
    await primary.waitFor({ state: 'visible', timeout: primaryTimeout });
    return primary;
  } catch {
    // tenta o próximo fallback
  }

  const fallbackTimeout = Math.max(Math.floor((totalTimeoutMs - primaryTimeout) / 2), 3000);
  const fallback = page.getByPlaceholder(FALLBACK_PLACEHOLDER_RE).first();
  try {
    await fallback.waitFor({ state: 'visible', timeout: fallbackTimeout });
    logger.debug('[DISCOVERY] Caixa de busca localizada pelo seletor alternativo (placeholder genérico).');
    return fallback;
  } catch {
    // tenta o último recurso
  }

  const generic = page.locator('header input, nav input, [role="search"] input').first();
  await generic.waitFor({ state: 'visible', timeout: fallbackTimeout });
  logger.debug('[DISCOVERY] Caixa de busca localizada pelo seletor genérico (header/nav input).');
  return generic;
}

async function currentTournamentHrefs(page) {
  return page
    .evaluate(() => {
      const hrefRe = /\/tournament\//i;

      function isVisible(el) {
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) return false;
        const style = window.getComputedStyle(el);
        return style.visibility !== 'hidden' && style.display !== 'none' && style.opacity !== '0';
      }

      function collectSearchResultAnchors() {
        const active = document.activeElement;
        const activeRect = active?.getBoundingClientRect?.() ?? null;
        const anchors = [...document.querySelectorAll('a[href*="/tournament/"]')].filter(isVisible);

        if (!activeRect) {
          return anchors;
        }

        // A busca do header abre um painel logo abaixo da caixa digitada. Em algumas páginas já
        // existem links de campeonato visíveis no fundo (breadcrumb, cards, etc.) e ler o
        // documento inteiro mistura esses links com o autocomplete. Restringimos, então, aos
        // anchors visíveis geometricamente alinhados à caixa ativa: abaixo dela e no mesmo
        // "corredor" horizontal. Se nada casar, caímos para a lista visível completa.
        const horizontalPadding = Math.max(220, activeRect.width * 0.6);
        const verticalSlack = 32;
        const maxVerticalDistance = Math.max(900, window.innerHeight);

        const scoped = anchors.filter((anchor) => {
          const rect = anchor.getBoundingClientRect();
          const verticallyBelow = rect.top >= (activeRect.bottom - verticalSlack)
            && rect.top <= (activeRect.bottom + maxVerticalDistance);
          const horizontallyAligned = rect.right >= (activeRect.left - horizontalPadding)
            && rect.left <= (activeRect.right + horizontalPadding);
          return verticallyBelow && horizontallyAligned;
        });

        return scoped.length > 0 ? scoped : anchors;
      }

      return collectSearchResultAnchors()
        .map((el) => el.getAttribute('href'))
        .filter((href) => typeof href === 'string' && hrefRe.test(href));
    })
    .catch(() => []);
}

// Só olhar pra `count > 0` não basta: se a página já mostra algum link de campeonato ANTES mesmo
// de digitar (ex.: uma seção de "populares"/"em alta" que aparece ao focar a caixa vazia), o
// count fica > 0 imediatamente e este código lia esse conteúdo como se fosse resultado da busca —
// visto em produção: candidatos genéricos (Champions League, La Liga, Premier League...) voltando
// pra qualquer termo digitado, porque a lista real (debounced) nunca chegava a ser lida, só a que
// já estava lá antes de começar a digitar. Corrigido exigindo que o conjunto de hrefs MUDE em
// relação ao snapshot capturado antes da digitação (ver searchTournamentsViaUI) — só aceita como
// "resultado" algo que não estava presente antes de a busca real começar a responder.
//
// Não basta parar no PRIMEIRO sinal de mudança, também: testado ao vivo (fora do Railway, rede
// rápida) a mesma busca que em produção devolvia sempre os mesmos ~6 resultados devolveu mais de
// 100 — a lista de sugestões carrega incrementalmente, e num container com CPU
// compartilhada/limitada (Railway — mesma limitação já documentada em várias partes deste
// módulo) a hidratação é lenta o suficiente pra essa função "ver" só os primeiros itens
// renderizados e parar de esperar, achando que a lista já tinha assentado. Isso produzia
// exatamente o sintoma relatado ("a busca devolve sempre a mesma lista pequena pra queries
// diferentes"): não era um painel fixo de populares sendo lido por engano, era a lista real
// pega pela metade, sempre no mesmo ponto de carregamento. Corrigido exigindo que a CONTAGEM de
// resultados fique estável (sem crescer) por algumas leituras seguidas antes de aceitar a lista
// como completa — só desiste dessa espera extra se o timeout total estourar antes.
const STABLE_POLLS_REQUIRED = 3; // ~450ms sem a lista crescer

async function waitForResults(page, timeoutMs, baselineHrefs) {
  const deadline = Date.now() + timeoutMs;
  let sawNewResults = false;
  let sawVisibleResults = false;
  let lastSize = -1;
  let stablePolls = 0;

  while (Date.now() < deadline) {
    // eslint-disable-next-line no-await-in-loop
    const hrefs = await currentTournamentHrefs(page);
    const hasVisibleResults = hrefs.length > 0;
    const isNew = hrefs.length > 0 && (hrefs.length !== baselineHrefs.size || hrefs.some((h) => !baselineHrefs.has(h)));

    if (hasVisibleResults) {
      sawVisibleResults = true;
    }

    // O caso "mudou em relação ao baseline" continua sendo o sinal mais forte de que a busca
    // respondeu de verdade. Mas o Sofascore às vezes mantém o MESMO href visível antes e depois
    // da digitação quando o primeiro resultado já coincide com o campeonato certo; nesse cenário,
    // exigir mudança absoluta produz falso "nenhum resultado apareceu". Aceitamos então também
    // uma lista visível não-vazia que fique estável por alguns polls, mesmo sem mudança.
    if (isNew || hasVisibleResults) {
      if (isNew) sawNewResults = true;
      if (hrefs.length === lastSize) {
        stablePolls += 1;
        if (stablePolls >= STABLE_POLLS_REQUIRED) return true;
      } else {
        lastSize = hrefs.length;
        stablePolls = 0;
      }
    }

    // eslint-disable-next-line no-await-in-loop
    await sleep(150);
  }
  // Timeout total estourou antes de a lista assentar — devolve o que já viu (melhor uma lista
  // possivelmente incompleta do que nada, igual ao comportamento anterior) em vez de descartar.
  return sawNewResults || sawVisibleResults;
}

async function extractRawCandidates(page) {
  return page.evaluate(() => {
    function isVisible(el) {
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height) return false;
      const style = window.getComputedStyle(el);
      return style.visibility !== 'hidden' && style.display !== 'none' && style.opacity !== '0';
    }

    function collectSearchResultAnchors() {
      const active = document.activeElement;
      const activeRect = active?.getBoundingClientRect?.() ?? null;
      const anchors = [...document.querySelectorAll('a[href*="/tournament/"]')].filter(isVisible);

      if (!activeRect) return anchors;

      const horizontalPadding = Math.max(220, activeRect.width * 0.6);
      const verticalSlack = 32;
      const maxVerticalDistance = Math.max(900, window.innerHeight);

      const scoped = anchors.filter((anchor) => {
        const rect = anchor.getBoundingClientRect();
        const verticallyBelow = rect.top >= (activeRect.bottom - verticalSlack)
          && rect.top <= (activeRect.bottom + maxVerticalDistance);
        const horizontallyAligned = rect.right >= (activeRect.left - horizontalPadding)
          && rect.left <= (activeRect.right + horizontalPadding);
        return verticallyBelow && horizontallyAligned;
      });

      return scoped.length > 0 ? scoped : anchors;
    }

    const anchors = collectSearchResultAnchors();
    const seen = new Set();
    return anchors.map((a) => {
      const spans = [...a.querySelectorAll('span')].map((s) => s.textContent.trim()).filter(Boolean);
      return {
        href: a.getAttribute('href'),
        name: spans[0] ?? null,
        followersText: spans[1] ?? null,
        countryText: spans[2] ?? null,
        sportText: spans[3] ?? null,
      };
    }).filter((item) => {
      if (!item.href || seen.has(item.href)) return false;
      seen.add(item.href);
      return true;
    });
  });
}

// Busca "query" na caixa de pesquisa do header e devolve os campeonatos encontrados (já
// filtrados por esporte). Cada candidato: { id, name, slug, country, countrySlug, sport,
// followers, href } — shape compatível com o que `normalizers.js#normalizeTournament` produz a
// partir da API antiga, para que `validator.js#pickTournamentMatch` funcione sem alterações.
export async function searchTournamentsViaUI(session, query, options = {}) {
  const sport = options.sport ?? config.search.defaultSport;
  const page = session.page;

  // Duas tentativas completas (novo goto + novo accept-cookies) antes de desistir: cobre tanto
  // um bloqueio/desafio anti-bot transitório (às vezes some numa segunda carga) quanto uma
  // simples lentidão de hidratação da SPA no primeiro load.
  const maxAttempts = 2;
  let input = null;
  let lastDiag = null;
  let httpStatus = null;
  let lastGotoError = null;
  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    logger.info(`[DISCOVERY] Abrindo Sofascore...${attempt > 1 ? ` (tentativa ${attempt}/${maxAttempts})` : ''}`);
    const tracker = trackRequests(page);
    try {
      // eslint-disable-next-line no-await-in-loop
      const response = await page.goto(config.site.baseUrl, {
        waitUntil: 'domcontentloaded',
        timeout: config.browser.navigationTimeout,
      });

      // Checagem direta do status HTTP da navegação principal — muito mais confiável e rápida
      // que inferir bloqueio por heurística de conteúdo (BLOCK_HINTS, contagem de scripts): se a
      // própria home devolveu um status fora de 2xx, é um bloqueio confirmado, não uma suposição.
      // Visto em produção: a Sofascore respondia `{"error":{"code":403,...}}` até para "/" (não
      // só para os endpoints de API) — o corpo JSON dentro de HTML mínimo do Chrome é exatamente
      // o padrão que os outros diagnósticos abaixo tentavam adivinhar por texto.
      if (response && !response.ok()) {
        httpStatus = response.status();
        tracker.stop();
        logger.warn(`[DISCOVERY] Home da Sofascore bloqueada: HTTP ${httpStatus} na tentativa ${attempt}/${maxAttempts}.`);
        // Não adianta recarregar imediatamente contra um bloqueio ativo do mesmo IP — só gera
        // mais tráfego suspeito sem chance real de suceder. Desiste direto, sem a 2ª tentativa.
        break;
      }

      // Já carregou a home com sucesso aqui — evita que `fetchApiJson` (browserSession.js)
      // recarregue a home de novo mais adiante na mesma sessão (ver `warmUp`).
      session.warmedUp = true;

      // eslint-disable-next-line no-await-in-loop
      await randomWait(config.humanLike.afterLoadMs);

      // eslint-disable-next-line no-await-in-loop
      await acceptCookiesIfPresent(page);

      // Um scroll pequeno antes de interagir — nada instantâneo, como pediu a especificação.
      // eslint-disable-next-line no-await-in-loop
      await page.mouse.wheel(0, randomBetween(80, 240)).catch(() => {});
      // eslint-disable-next-line no-await-in-loop
      await randomWait(config.humanLike.beforeClickMs);

      // eslint-disable-next-line no-await-in-loop
      await openSearchPanel(page);

      // eslint-disable-next-line no-await-in-loop
      input = await findSearchInput(page, config.browser.navigationTimeout);
      tracker.stop();
      break;
    } catch (err) {
      // Erro de NAVEGAÇÃO (DNS, conexão recusada, proxy indisponível, timeout de conexão) é uma
      // categoria bem diferente de "a página carregou mas a caixa não apareceu" — aqui nem chegou
      // a existir uma resposta HTTP, o Chromium mostra `chrome-error://chromewebdata/` no lugar
      // da URL pedida. `err.message` traz o motivo exato do Chromium (ex.:
      // `net::ERR_PROXY_CONNECTION_FAILED`, `net::ERR_NAME_NOT_RESOLVED`,
      // `net::ERR_TUNNEL_CONNECTION_FAILED`) — sem capturar isso explicitamente (o código antigo
      // tinha um `catch {}` sem variável, jogando essa informação fora), o diagnóstico final não
      // tinha como distinguir "proxy mal configurado" de "página vazia servida pela Sofascore".
      lastGotoError = err?.message ?? String(err);
      // eslint-disable-next-line no-await-in-loop
      lastDiag = await diagnosePageState(page, tracker);
      tracker.stop();
      logger.warn(
        `[DISCOVERY] Caixa de busca não apareceu na tentativa ${attempt}/${maxAttempts} ` +
          `(título="${lastDiag.title}", url="${lastDiag.url}", readyState="${lastDiag.readyState}", ` +
          `requests: ${lastDiag.requests?.finished ?? '?'} concluída(s)/${lastDiag.requests?.started ?? '?'} iniciada(s)/` +
          `${lastDiag.requests?.pending ?? '?'} pendente(s), erro de navegação="${lastGotoError}"` +
          `${lastDiag.blockedHint ? `, indício de bloqueio="${lastDiag.blockedHint}"` : ''}).`,
      );
    }
  }

  if (!input) {
    const diag = lastDiag ?? {};
    const req = diag.requests ?? {};
    // Um site do porte da Sofascore carrega dezenas de scripts/requisições normalmente — poucos
    // scripts E poucas requisições ao mesmo tempo (mesmo com readyState="complete", ou seja, sem
    // nada "faltando") é sinal forte de uma página propositalmente reduzida no lugar da real, não
    // de uma mudança de layout comum (que preservaria o resto do bundle da aplicação).
    const looksMinimal = (diag.scriptCount ?? 0) <= 1 && (req.finished ?? 0) <= 2;
    let blockNote;
    if (lastGotoError) {
      blockNote =
        `Erro de navegação do Chromium (não uma resposta HTTP — nem chegou a existir uma): ` +
        `"${lastGotoError}". Isso costuma ser DNS ou conectividade do próprio host — confira se ` +
        'o host consegue resolver/alcançar sofascore.com normalmente.';
    } else if (httpStatus) {
      blockNote =
        `HTTP ${httpStatus} ao carregar a própria home da Sofascore (não um endpoint de API) — ` +
        'confirmação direta de bloqueio do IP deste servidor pela Sofascore, não uma suposição por ' +
        'heurística. Isso costuma ser temporário (limite de requisições/reputação de IP) — evite ' +
        'tentar de novo em sequência (cada tentativa nova pode prolongar o bloqueio); aguarde antes ' +
        'de tentar outra vez. Se persistir por muito tempo, considere espaçar mais as descobertas ou ' +
        'trocar o IP de saída deste servidor.';
    } else if (diag.blockedHint) {
      blockNote =
        `Indício de bloqueio/desafio anti-bot detectado no HTML da página ("${diag.blockedHint}") — ` +
        'provavelmente o IP deste servidor está sendo desafiado pela Sofascore antes mesmo da ' +
        'página carregar normalmente (comum em hospedagens de datacenter como Railway).';
    } else if ((req.finished ?? 0) <= 1 && (req.pending ?? 0) > 0) {
      blockNote =
        `Rede parece travada: ${req.started} requisição(ões) iniciada(s), só ${req.finished} concluída(s), ` +
        `${req.pending} ainda pendente(s) mesmo depois de esgotar o tempo — a maioria nunca terminou. ` +
        'Isso é diferente de "lento": sugere conexões sendo aceitas e nunca respondidas (limitação ' +
        'silenciosa de tráfego pelo host/CDN para este IP), não falta de CPU nem um 403 explícito.';
    } else if (looksMinimal) {
      blockNote =
        `Página suspeita de estar reduzida/incompleta: só ${diag.scriptCount ?? 0} script(s) e ` +
        `${req.finished ?? 0} requisição(ões) concluída(s) no total (readyState="${diag.readyState}") — ` +
        'muito abaixo do que a home real da Sofascore carrega. Provável resposta "vazia" servida ' +
        'no lugar da SPA completa para este IP, sem nenhum aviso visível de bloqueio. HTML recebido ' +
        `(início): ${diag.htmlSnippet ?? '(indisponível)'}`;
    } else if (diag.readyState && diag.readyState !== 'complete') {
      blockNote =
        `${req.finished ?? '?'} requisição(ões) concluída(s) normalmente, mas o documento ainda está ` +
        `"${diag.readyState}" (nunca chegou a "complete") — a SPA parece ter travado no meio da ` +
        `inicialização, não na rede. bodyChildCount=${diag.bodyChildCount ?? '?'}, scriptCount=${diag.scriptCount ?? '?'}.`;
    } else {
      blockNote =
        `${req.finished ?? '?'} requisição(ões) concluída(s) e a página terminou de carregar ` +
        `(readyState="${diag.readyState}", bodyChildCount=${diag.bodyChildCount ?? '?'}, ` +
        `scriptCount=${diag.scriptCount ?? '?'}) — a rede e o carregamento parecem normais, então é ` +
        'provável que o site tenha mudado o layout/seletor da caixa de busca, ou serviu um layout ' +
        `regional diferente do esperado. HTML recebido (início): ${diag.htmlSnippet ?? '(indisponível)'}`;
    }
    logger.debug(`[DISCOVERY] HTML completo (até 2000 chars) recebido na falha: ${diag.htmlSnippet ?? '(indisponível)'}`);
    throw new SearchBoxNotFoundError(
      `Não foi possível localizar a caixa de busca do Sofascore após ${maxAttempts} tentativa(s).\n` +
        `Título da página: "${diag.title ?? '?'}"\nURL final: ${diag.url ?? '?'}\n${blockNote}`,
      {
        httpStatus,
        gotoError: lastGotoError,
        title: diag.title,
        url: diag.url,
        blockedHint: diag.blockedHint,
        readyState: diag.readyState,
        bodyChildCount: diag.bodyChildCount,
        scriptCount: diag.scriptCount,
        requests: diag.requests,
        htmlSnippet: diag.htmlSnippet,
        query,
      },
    );
  }

  await dismissOverlaysIfPresent(page);
  await humanMouseMoveTo(page, input);
  try {
    await clickResilient(page, input);
  } catch (err) {
    // Recuperação de último recurso: visto em produção, intermitente, sem conseguir reproduzir de
    // propósito — o clique falha mesmo depois de 6 tentativas + clique forçado, mais comum quando
    // esta é a 2ª+ busca na MESMA sessão (ex.: o retry de "termo mais curto" em
    // tournamentService.js). Suspeita: algum resquício da busca anterior (painel ainda fechando,
    // dropdown de resultado anterior) deixa o campo "visível" pro Playwright mas não clicável de
    // verdade. Um reload físico é um reset mais confiável do que insistir no mesmo elemento —
    // tenta abrir o painel e achar/clicar o campo mais uma vez do zero antes de desistir.
    logger.warn(
      `[DISCOVERY] Clique na caixa de busca falhou mesmo com retries — recarregando a página e ` +
        `tentando mais uma vez: ${err.message.split('\n')[0]}`,
    );
    await page.reload({ waitUntil: 'domcontentloaded', timeout: config.browser.navigationTimeout }).catch(() => {});
    await randomWait(config.humanLike.afterLoadMs);
    await acceptCookiesIfPresent(page);
    await openSearchPanel(page);
    input = await findSearchInput(page, config.browser.navigationTimeout);
    if (!input) throw err;
    await dismissOverlaysIfPresent(page);
    await humanMouseMoveTo(page, input);
    try {
      await clickResilient(page, input);
    } catch (err2) {
      // Último recurso antes de desistir: `.focus()` não passa pelas mesmas checagens de
      // actionability que `.click()` (nada por cima, visível, recebe eventos de ponteiro) — só
      // chama o foco do DOM direto via CDP. Visto em produção que o campo às vezes fica
      // clicavelmente bloqueado por algo sem seletor previsível (ex.: uma camada de transição
      // ainda animando) mas continua perfeitamente capaz de RECEBER FOCO — e focar é tudo que
      // este fluxo precisa pra digitar em seguida (typeHumanLike usa o foco atual da página, não
      // depende de um clique ter acontecido). Confirma o foco de verdade (não assume que
      // `.focus()` não ter lançado erro significa que funcionou) antes de seguir em frente.
      try {
        await input.focus({ timeout: 2000 });
        const focused = await input.evaluate((el) => el === document.activeElement).catch(() => false);
        if (!focused) throw err2;
        logger.warn(
          '[DISCOVERY] Clique na caixa de busca falhou mesmo após reload, mas .focus() funcionou — ' +
            'seguindo sem clique físico (mesmo sintoma intermitente já visto em produção).',
        );
      } catch {
        // Mesmo depois do reload, continuou inclicável e infocável — provavelmente não é um
        // resquício de estado da busca anterior (isso o reload já teria resolvido). Anexa o mesmo
        // diagnóstico rico usado quando o campo nunca aparece (SearchBoxNotFoundError mais
        // abaixo) — sem isso, o log só mostrava o timeout genérico do Playwright, escondendo se
        // era, por exemplo, um desafio do Cloudflare disfarçado de página normal (o campo
        // "existe" no DOM do desafio, só nunca fica de fato interagível).
        const diag = await diagnosePageState(page).catch(() => ({}));
        throw new SearchBoxNotFoundError(
          `Campo de busca localizado mas nunca ficou clicável nem focável, mesmo após reload (query: "${query}").\n` +
            `Título da página: "${diag.title ?? '?'}"\nURL final: ${diag.url ?? '?'}\n` +
            `${diag.blockedHint ? `Indício de bloqueio/desafio anti-bot no HTML: "${diag.blockedHint}".\n` : ''}` +
            `Erro original do clique: ${err2.message.split('\n')[0]}`,
          { title: diag.title, url: diag.url, blockedHint: diag.blockedHint, htmlSnippet: diag.htmlSnippet, query },
        );
      }
    }
  }
  logger.info('[DISCOVERY] Pesquisa aberta.');
  await randomWait(config.humanLike.beforeClickMs);

  // Snapshot ANTES de digitar — ver waitForResults acima. Precisa ser tirado com a caixa já
  // focada/clicada (não antes), pra capturar exatamente o que o clique em si já pode ter revelado.
  const baselineHrefs = new Set(await currentTournamentHrefs(page));

  logger.info(`[DISCOVERY] Digitando: "${query}"`);
  await typeHumanLike(page, query);

  const found = await waitForResults(page, config.search.resultsTimeout, baselineHrefs);
  if (!found) {
    logger.warn('[DISCOVERY] Nenhum resultado apareceu na busca.');
    return [];
  }
  await randomWait(config.humanLike.afterClickMs); // deixa a lista "assentar" antes de ler

  const raw = await extractRawCandidates(page);
  const candidates = raw
    .map((r) => {
      const m = r.href?.match(RESULT_HREF_RE);
      if (!m) return null;
      const [, sportSlug, countrySlug, slug, idStr] = m;
      return {
        id: Number.parseInt(idStr, 10),
        name: r.name ?? slug,
        slug,
        country: r.countryText ?? countrySlug,
        countrySlug,
        sport: sportSlug,
        followers: parseFollowerCount(r.followersText),
        href: r.href,
      };
    })
    .filter(Boolean)
    .filter((c) => !sport || c.sport === sport);

  logger.info(`[DISCOVERY] ${candidates.length} resultado(s) encontrado(s)${sport ? ` (esporte: ${sport})` : ''}.`);
  return candidates;
}

// Clica no resultado escolhido para abrir a página do campeonato de verdade (em vez de só
// confiar no href) — serve tanto para "parecer humano" quanto para confirmar que a navegação
// funciona. Se o clique falhar por qualquer motivo (elemento desapareceu, etc.), cai para uma
// navegação direta ao mesmo href como último recurso.
export async function openTournamentPage(session, candidate) {
  const page = session.page;
  try {
    const link = page.locator(`a[href="${candidate.href}"]`).first();
    await dismissOverlaysIfPresent(page);
    await humanMouseMoveTo(page, link);
    await clickResilient(page, link, { attempts: 5, attemptTimeoutMs: 3000 });
    await page.waitForLoadState('domcontentloaded', { timeout: config.browser.navigationTimeout });
  } catch (err) {
    logger.debug(`Falha ao clicar no resultado, navegando direto ao mesmo link: ${err.message}`);
    await page.goto(`${config.site.baseUrl}${candidate.href}`, {
      waitUntil: 'domcontentloaded',
      timeout: config.browser.navigationTimeout,
    });
  }
  await randomWait(config.humanLike.afterClickMs);
  logger.info(`[DISCOVERY] Página aberta: ${candidate.href}`);
}
