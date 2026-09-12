import { chromium } from 'playwright';
import config from '../core/config.js';
import logger from '../core/logger.js';

// NUNCA lança navegador — sempre se conecta a um Chrome comum que o admin abriu manualmente com
// --remote-debugging-port (ver core/config.js#oddspedia e o plano da feature: um Chromium
// lançado por automação, mesmo via Playwright com headless:false, é detectado pelo Cloudflare
// Managed Challenge desta instância específica do Oddspedia).
export async function connect() {
  try {
    return await chromium.connectOverCDP(config.oddspedia.cdpEndpoint);
  } catch (err) {
    throw new Error(
      `Não consegui conectar ao Chrome em ${config.oddspedia.cdpEndpoint}. Abra manualmente: ` +
      `chrome.exe --remote-debugging-port=9222 --user-data-dir="<pasta>", navegue até o ` +
      `Oddspedia, faça login e passe pela verificação do Cloudflare antes de coletar. (${err.message})`,
    );
  }
}

export async function checkStatus() {
  let browser;
  try {
    browser = await connect();
    const connected = browser.contexts().length > 0 && browser.contexts()[0].pages().length >= 0;
    return { connected };
  } catch (err) {
    return { connected: false, error: err.message };
  } finally {
    // connectOverCDP nunca deve fechar a janela real do usuário — só solta a referência da
    // conexão CDP em si, que é leve e não afeta o navegador.
    if (browser) await browser.close().catch(() => {});
  }
}

// Abre uma página nova no contexto real do usuário, roda `fn(page)`, e sempre fecha só a
// página no final — nunca o context/browser, que são a janela de verdade do admin com as
// próprias abas dele. `browser.close()` aqui SÓ derruba a conexão CDP local, não a janela real
// (comportamento padrão do Playwright para conexões via connectOverCDP).
export async function withPage(fn) {
  const browser = await connect();
  try {
    if (browser.contexts().length === 0) {
      throw new Error('Chrome conectado, mas sem nenhuma janela/aba aberta — abra uma aba nele antes de coletar.');
    }
    const context = browser.contexts()[0];
    const page = await context.newPage();
    try {
      return await fn(page);
    } finally {
      await page.close().catch((err) => logger.debug(`Erro ao fechar página do Oddspedia: ${err.message}`));
    }
  } finally {
    await browser.close().catch(() => {});
  }
}
