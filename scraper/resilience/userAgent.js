/**
 * Lista de User-Agents recentes usados para simular navegadores desktop reais. Um item é
 * sorteado uma única vez por sessão de navegador (ver session.js) e permanece fixo durante
 * toda a coleta — trocar de User-Agent no meio de uma sessão é mais suspeito do que não
 * rotacionar, pois a maioria dos sites correlaciona UA com fingerprint de TLS/cookies.
 *
 * Para adicionar novos User-Agents no futuro, basta inserir novas strings nos grupos abaixo
 * (ou criar um novo grupo) — nenhuma outra parte do engine depende do tamanho ou da ordem
 * desta lista.
 */

const CHROME_WINDOWS = [
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
];

const CHROME_LINUX = [
  'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
  'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
];

const CHROME_MACOS = [
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
];

const EDGE_WINDOWS = [
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0',
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0',
];

/** @type {string[]} */
export const USER_AGENTS = [...CHROME_WINDOWS, ...CHROME_LINUX, ...CHROME_MACOS, ...EDGE_WINDOWS];

/**
 * Sorteia um User-Agent da lista.
 * @param {string[]} [list] - Lista alternativa (útil para injetar UAs customizados em testes).
 * @returns {string}
 */
export function pickRandomUserAgent(list = USER_AGENTS) {
  return list[Math.floor(Math.random() * list.length)];
}

export default USER_AGENTS;
