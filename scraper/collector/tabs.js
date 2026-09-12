import config from '../core/config.js';
import logger from '../core/logger.js';
import { sleep } from './utils.js';

// Percorre as abas da página de partida (Estatísticas, Escalações, H2H, Odds, Classificação...)
// para forçar o carregamento de dados que só são buscados sob demanda. As abas são localizadas
// por role="tab" + texto visível (padrão de acessibilidade da Sofascore) — nunca por coordenadas
// ou índice de posição, então a ordem/quantidade de abas pode mudar sem quebrar o código.
//
// Quando `options.resilience` é informado, as pausas fixas entre cliques (config.delays) dão
// lugar a micro-delays aleatórios do Resilience Engine, aplicados antes e depois de cada clique.
// `options.signal` (opcional), quando abortado, interrompe a navegação entre uma aba e outra —
// usado para cancelar uma coleta em andamento (ver server/jobQueue.js#cancelJob).
export async function navigateTabs(page, options = {}) {
  const { resilience, signal } = options;
  if (!config.tabs.enabled) return;

  for (const name of config.tabs.names) {
    if (signal?.aborted) break;
    try {
      const tab = page.getByRole('tab', { name, exact: false }).first();
      // waitFor faz polling de verdade (auto-wait do Playwright) até a aba aparecer, em vez de
      // checar count()/isVisible() uma única vez — a barra de abas da Sofascore pode ainda estar
      // hidratando quando chegamos aqui, e um check instantâneo pulava a aba permanentemente
      // (sem essa espera, "Statistics"/"Estatísticas" — primeira da lista — era descartada com
      // frequência, deixando partidas já encerradas sem statistics.json).
      try {
        await tab.waitFor({ state: 'visible', timeout: config.timeouts.selector });
      } catch {
        continue;
      }

      if (resilience) await resilience.microDelay('MICRO_DELAY_BEFORE_TAB');
      await tab.click({ timeout: config.timeouts.tabClick });
      logger.debug(`Aba "${name}" aberta.`);

      if (resilience) await resilience.microDelay('MICRO_DELAY_AFTER_TAB');
      else await sleep(config.delays.betweenTabs);
    } catch (err) {
      logger.debug(`Aba "${name}" não encontrada/clicável: ${err.message}`);
    }
  }

  if (config.tabs.expandPlayerStats) {
    await expandPlayerStats(page);
  }
}

// Recurso opcional (config.tabs.expandPlayerStats): clica em cada jogador listado na escalação
// para tentar disparar o endpoint de estatísticas individuais dedicado, caso exista. Seletor
// robusto baseado no atributo semântico do link (/player/slug/id), não em posição na tela.
async function expandPlayerStats(page) {
  const playerLinks = page.locator('a[href*="/player/"]');
  const count = await playerLinks.count().catch(() => 0);
  logger.debug(`Tentando expandir estatísticas de ${count} jogador(es).`);

  for (let i = 0; i < count; i += 1) {
    try {
      await playerLinks.nth(i).click({ timeout: config.timeouts.tabClick });
      await sleep(config.delays.betweenTabs);
      await page.keyboard.press('Escape');
      await sleep(300);
    } catch (err) {
      logger.debug(`Falha ao expandir jogador #${i}: ${err.message}`);
    }
  }
}
