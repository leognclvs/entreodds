// Cache genérico em memória, TTL configurável (config.cache.ttlMs) — evita reconsultar o
// Supabase para os mesmos times/jogadores/competições/temporadas a cada partida de um lote
// grande. Puramente em memória (esvazia a cada reinício do processo, o que é intencional: o
// Supabase continua sendo a fonte de verdade, isto é só um atalho de performance).
import config from '../core/config.js';

const store = new Map(); // key -> { value, expiresAt } | { promise } (carregamento em andamento)

// Sem dedup de chamadas concorrentes, N partidas processadas em paralelo (MAX_CONCURRENT_PAGES,
// ver server/jobQueue.js) com o cache expirado disparavam N `loader()` independentes: cada uma
// resolvia com o SEU PRÓPRIO array de times/jogadores, e cada uma sobrescrevia `store` na volta.
// resolveOrCreateTeam/resolveOrCreatePlayers fazem `allTeams.push(created)` pra que a PRÓXIMA
// partida do lote veja o time/jogador recém-criado sem reconsultar o banco — mas isso só
// funciona se todas as chamadas concorrentes compartilharem o MESMO array. Com N arrays
// diferentes, duas partidas concorrentes criando o mesmo time novo (ex.: recém-promovido, ainda
// não cadastrado) não se enxergavam, geravam create duplicado e podiam falhar com violação de
// unique constraint (sofascore_id) — falha permanente do import daquela partida no retry, já
// que o array "vencedor" no cache nunca continha a linha certa. Guardar a PROMISE em andamento
// (não só o valor final) garante que chamadas concorrentes recebam a mesma referência.
export async function cached(key, loader) {
  const hit = store.get(key);
  if (hit) {
    if (hit.promise) return hit.promise;
    if (hit.expiresAt > Date.now()) return hit.value;
  }

  const promise = loader()
    .then((value) => {
      store.set(key, { value, expiresAt: Date.now() + config.cache.ttlMs });
      return value;
    })
    .catch((err) => {
      store.delete(key); // não cacheia falha — próxima chamada tenta de novo
      throw err;
    });
  store.set(key, { promise });
  return promise;
}

// Invalida uma entrada (ex.: depois de criar um time/jogador novo, para a próxima leitura
// já vir atualizada em vez de esperar o TTL expirar).
export function invalidate(key) {
  store.delete(key);
}

export function clearCache() {
  store.clear();
}
