/**
 * Primitivas de tempo reutilizadas por todo o Resilience Engine. Centralizadas aqui para que
 * nenhum outro módulo precise reimplementar aleatoriedade/backoff por conta própria.
 */

/**
 * Inteiro aleatório uniforme no intervalo [min, max], inclusive.
 * @param {number} min
 * @param {number} max
 * @returns {number}
 */
export function randomInt(min, max) {
  const lo = Math.min(min, max);
  const hi = Math.max(min, max);
  return Math.floor(Math.random() * (hi - lo + 1)) + lo;
}

/**
 * @param {number} ms
 * @param {{signal?: AbortSignal}} [options] - quando informado e abortado, a espera termina
 *   imediatamente com um erro `AbortError` em vez de esperar o tempo inteiro. Puramente aditivo:
 *   sem `signal`, o comportamento é idêntico ao original.
 * @returns {Promise<void>}
 */
export function sleep(ms, { signal } = {}) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(abortError());
      return;
    }
    const timer = setTimeout(resolve, Math.max(0, ms));
    if (!signal) return;
    signal.addEventListener(
      'abort',
      () => {
        clearTimeout(timer);
        reject(abortError());
      },
      { once: true },
    );
  });
}

function abortError() {
  const err = new Error('Cancelado pelo usuário.');
  err.name = 'AbortError';
  return err;
}

/**
 * Aguarda um tempo aleatório dentro de [min, max]. Nunca usa um valor fixo: se `enabled`
 * for falso, a pausa é simplesmente pulada (0 ms) em vez de cair para um valor constante.
 * @param {number} min
 * @param {number} max
 * @param {{enabled?: boolean, logger?: {debug: Function}, label?: string}} [options]
 * @returns {Promise<number>} tempo efetivamente aguardado, em ms
 */
export async function randomDelay(min, max, options = {}) {
  const { enabled = true, logger, label } = options;
  if (!enabled) return 0;

  const ms = randomInt(min, max);
  if (logger && label) {
    logger.debug(`Delay (${label}): ${ms} ms`);
  }
  await sleep(ms);
  return ms;
}
