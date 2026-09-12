// "Modo Ao Vivo" — re-coleta periódica só das partidas que o admin marcou (matches.live_tracking_enabled,
// ver AdminColeta.tsx), sem precisar de clique manual em "Coletar" a cada atualização de placar.
// Desligado por padrão (config.livePolling.enabled) — ver core/config.js.
//
// Reaproveita o caminho de coleta já existente: cada tick chama enqueue(), a mesma função usada
// por POST /api/collect — a dedupe por eventId de enqueue() já evita empilhar um segundo job da
// mesma partida se o ciclo anterior ainda estiver rodando, e o rate limiter (resilience/) já
// protege qualquer coisa que passe por ali.
//
// Partida ligada depois do próprio horário já ter passado não entra nesse ciclo contínuo — fica
// em espera até kickoff+2h (matches.live_tracking_delay_until, migration 20260815120000) e então
// leva UMA coleta só, desligando o interruptor de novo (ver tick() abaixo) — evita tentar pegar
// repetidamente uma partida que pode já estar no meio do jogo (ou já ter terminado) sem o scraper
// saber, só porque o admin lembrou de ligar horas depois do apito inicial.
//
// Duas proteções extras, específicas daqui, depois de observar bloqueio 403 "challenge" da
// Sofascore em produção assim que isso foi ligado: (1) aquecimento de sessão — mesma técnica já
// usada em discovery/browserSession.js#warmUp (visitar a home antes de bater em /api/v1/...),
// nunca usada no caminho de coleta de partida até agora porque coleta manual/ocasional nunca
// precisou; polling contínuo, repetindo os MESMOS poucos IDs a cada minuto pra sempre, é um padrão
// bem mais fácil da Sofascore reconhecer como automação. (2) escalonamento — em vez de enfileirar
// todas as partidas acompanhadas no mesmo instante (abrindo N abas simultâneas, outro sinal forte
// de bot), espalha os enqueues ao longo do intervalo.
import config from '../core/config.js';
import logger from '../core/logger.js';
import { enqueue } from './jobQueue.js';
import { ensureEngine } from './engineContext.js';
import { listLiveTrackedMatches, clearLiveTracking } from '../sync/matchWrites.js';

let timer = null;

async function warmUpSession() {
  try {
    const { browser, resilience } = await ensureEngine();
    const context = resilience
      ? await resilience.session.ensureContext(browser, { userAgent: config.userAgent })
      : await browser.newContext({ userAgent: config.userAgent });
    const page = resilience ? await resilience.session.newPage() : await context.newPage();
    try {
      await page.goto(config.network.baseUrl, { waitUntil: 'domcontentloaded', timeout: config.timeouts.navigation });
      await page.waitForTimeout(config.delays.afterLoad);
    } finally {
      await page.close();
    }
  } catch (err) {
    logger.warn(`[livePolling] falha no aquecimento de sessão (seguindo mesmo assim): ${err.message}`);
  }
}

async function tick() {
  try {
    const tracked = await listLiveTrackedMatches();

    const finished = tracked.filter((m) => m.status === 'finished').map((m) => m.id);

    const now = Date.now();
    const notFinished = tracked.filter((m) => m.status !== 'finished');

    // Ligadas depois do próprio horário já ter passado (AdminColeta.tsx) carregam
    // `live_tracking_delay_until` (kickoff + 2h) — ficam de fora do polling normal até esse
    // instante, pra não pegar o jogo pela metade repetidamente.
    const stillWaiting = notFinished.filter(
      (m) => m.live_tracking_delay_until && new Date(m.live_tracking_delay_until).getTime() > now,
    );
    // A espera acabou: dispara UMA coleta completa (mesmo caminho de sempre, enqueue() abaixo) e
    // já desliga o interruptor — diferente de uma partida ligada antes do jogo começar, essa não
    // fica sendo re-coletada em ciclos seguintes.
    const delayedReady = notFinished.filter(
      (m) => m.live_tracking_delay_until && new Date(m.live_tracking_delay_until).getTime() <= now,
    );
    const normalLive = notFinished.filter((m) => !m.live_tracking_delay_until);

    const toStop = [...finished, ...delayedReady.map((m) => m.id)];
    if (toStop.length > 0) await clearLiveTracking(toStop);

    const pending = [...normalLive, ...delayedReady].filter((m) => m.sofascore_id != null);
    if (pending.length === 0) return;

    await warmUpSession();

    // Espalha os enqueues ao longo de até 60% do intervalo (nunca mais que 30s entre um e outro)
    // em vez de abrir todas as abas no mesmo instante.
    const staggerMs = pending.length > 1
      ? Math.min(30000, Math.floor((config.livePolling.intervalMs * 0.6) / pending.length))
      : 0;

    pending.forEach((m, i) => {
      setTimeout(() => {
        // Fallback de URL usado em qualquer lugar do scraper que só tem o id numérico (ver
        // discovery/normalizers.js#buildMatchUrl) — o segmento antes do "#id:" não precisa ser o
        // slug real pra navegação funcionar.
        const url = `${config.network.baseUrl}/football/match/x/${m.sofascore_id}#id:${m.sofascore_id}`;
        enqueue(
          url,
          {
            competitionName: m.competition_name,
            seasonId: m.season_id,
            matchday: m.matchday,
            groupName: m.group_name,
            matchId: m.id,
            skipIfFinished: false,
          },
          // `statusType: 'inprogress'` é o que dá PRIORITY.live (0) em jobQueue.js#computePriority
          // — sem isso, a falta de `kickoff`/`statusType` fazia computePriority cair no fallback
          // "desconhecido" (5, a PIOR prioridade, pior que até partida passada), então um jogo ao
          // vivo perdia a vez pra qualquer outra coisa na fila (backfill, descoberta, coleta
          // manual avulsa) em vez de furar a fila como o comentário da fila promete.
          { eventId: m.sofascore_id, statusType: 'inprogress' },
        );
      }, i * staggerMs).unref?.();
    });

    const waitingNote = stillWaiting.length > 0 ? `, ${stillWaiting.length} ainda em espera` : '';
    logger.debug(`[livePolling] ${pending.length} partida(s) re-enfileirada(s) (${delayedReady.length} coleta única pós-espera, escalonadas a cada ${staggerMs}ms)${waitingNote}.`);
  } catch (err) {
    logger.error(`[livePolling] erro no ciclo: ${err.message}`);
  }
}

export function startLivePolling() {
  if (timer) return;
  logger.info(`[livePolling] ligado — verificando a cada ${config.livePolling.intervalMs}ms.`);
  timer = setInterval(tick, config.livePolling.intervalMs);
  timer.unref?.();
}

export function stopLivePolling() {
  if (!timer) return;
  clearInterval(timer);
  timer = null;
}
