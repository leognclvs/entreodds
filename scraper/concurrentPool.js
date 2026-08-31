// Roda worker(item, index) para os itens de `items`, com até `concurrency` execuções
// simultâneas — cada "trabalhador" pega o próximo item disponível assim que termina o anterior
// (fila compartilhada), em vez de dividir os itens em lotes fixos de tamanho `concurrency`.
export async function runPool(items, concurrency, worker) {
  let cursor = 0;
  async function runNext() {
    for (;;) {
      const index = cursor;
      cursor += 1;
      if (index >= items.length) return;
      // eslint-disable-next-line no-await-in-loop
      await worker(items[index], index);
    }
  }
  const workerCount = Math.max(1, Math.min(concurrency, items.length));
  await Promise.all(Array.from({ length: workerCount }, runNext));
}

// Serializa escritas assíncronas concorrentes (ex.: saveQueue) numa fila — cada chamada só
// executa depois que a anterior terminou, então snapshots tirados em ordem são gravados em
// ordem, sem duas escritas em disco se sobrepondo.
export function createSerialWriter() {
  let chain = Promise.resolve();
  return function schedule(fn) {
    chain = chain.then(fn, fn);
    return chain;
  };
}
