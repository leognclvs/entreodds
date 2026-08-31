// Navegador + ResilienceEngine com auto-recuperação: se o Chromium crashar ou fechar de vez
// ("Target crashed", "Target page/context/browser has been closed"), relança um novo em vez de
// ficar tentando pra sempre contra um processo morto — já aconteceu uma vez em produção local
// (ver histórico), especialmente sob concorrência alta.
import { launchBrowser } from './collector/browser.js';
import { ResilienceEngine } from './resilience/index.js';
import logger from './core/logger.js';

export const BROWSER_DEAD_PATTERN = /target (page, context or )?(browser )?(has been closed|crashed)/i;

export async function newEngine() {
  const resilience = process.env.RESILIENCE_ENABLED !== 'false' ? new ResilienceEngine() : null;
  const browser = await launchBrowser();
  if (resilience) await resilience.session.ensureContext(browser);
  return { browser, resilience };
}

// `holder` é mutável de propósito: os workers do pool devem ler holder.browser/holder.resilience
// a CADA partida (nunca capturar a referência antiga numa closure) — assim que o relaunch troca
// esses campos, a PRÓXIMA iteração de qualquer worker já usa o navegador novo, sem precisar
// parar/reiniciar o pool inteiro.
export async function relaunchEngine(holder, label = '') {
  if (holder.relaunching) return holder.relaunching;
  holder.relaunching = (async () => {
    logger.warn(`${label}Navegador parece ter morrido (crash/fechamento) — relançando...`);
    try {
      if (holder.resilience) await holder.resilience.session.close();
    } catch {
      // já estava morto mesmo, ignora
    }
    try {
      await holder.browser.close();
    } catch {
      // idem
    }
    const fresh = await newEngine();
    holder.browser = fresh.browser;
    holder.resilience = fresh.resilience;
    logger.success(`${label}Navegador relançado com sucesso.`);
  })();
  try {
    await holder.relaunching;
  } finally {
    holder.relaunching = null;
  }
}

export async function closeEngine(holder) {
  try {
    if (holder.resilience) await holder.resilience.session.close();
  } catch {
    // navegador pode já estar morto
  }
  try {
    await holder.browser.close();
  } catch {
    // idem
  }
}
