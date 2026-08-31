import path from 'node:path';
import config from './config.js';
import logger from './logger.js';
import { readJsonFile, writeJsonFile, slugify } from './utils.js';

/**
 * Cache genérico em disco, particionado por namespace ("tournaments", "seasons", "rounds",
 * "matches"). Cada entrada guarda `updatedAt` (timestamp de quando foi salva) e `data`; a
 * expiração é decidida por TTL configurável por namespace (ver `ttlFor`), nunca hardcoded.
 *
 * Reutilizado em memória durante uma mesma execução (Map) e persistido em disco entre
 * execuções, para que o Discovery Engine não precise reabrir o navegador para dados que não
 * mudam com frequência (campeonatos, temporadas, rodadas).
 */
export class DiscoveryCache {
  constructor(options = {}) {
    this.enabled = options.enabled ?? config.cache.enabled;
    this.dir = options.dir ?? config.cache.dir;
    this.memory = new Map(); // `${namespace}:${key}` -> { updatedAt, data }
  }

  ttlFor(namespace) {
    return namespace === 'matches' ? config.cache.matchesTtl : config.cache.ttl;
  }

  filePathFor(namespace, key) {
    return path.join(this.dir, namespace, `${slugify(key)}.json`);
  }

  isFresh(entry, namespace) {
    if (!entry) return false;
    return Date.now() - entry.updatedAt < this.ttlFor(namespace);
  }

  /**
   * Recupera um valor do cache se ainda estiver dentro do TTL. Consulta primeiro a memória
   * (rápido, cobre chamadas repetidas na mesma execução) e depois o disco (cobre execuções
   * anteriores do processo).
   */
  async get(namespace, key) {
    if (!this.enabled) return null;

    const memKey = `${namespace}:${key}`;
    const cached = this.memory.get(memKey);
    if (this.isFresh(cached, namespace)) {
      logger.debug(`Cache (memória) hit: ${namespace}/${key}`);
      return cached.data;
    }

    // O cache é puramente um atalho de performance, nunca a fonte de verdade (essa é sempre a
    // rede) — por isso, ao contrário de `queueStore.loadQueue`, qualquer erro de leitura aqui
    // (arquivo corrompido, bloqueado por sincronização de disco, etc.) é tratado como um simples
    // cache miss, não é relançado.
    let fromDisk;
    try {
      fromDisk = await readJsonFile(this.filePathFor(namespace, key));
    } catch (err) {
      logger.debug(`Cache (disco) ilegível para ${namespace}/${key}, tratando como miss: ${err.message}`);
      return null;
    }

    if (this.isFresh(fromDisk, namespace)) {
      logger.debug(`Cache (disco) hit: ${namespace}/${key}`);
      this.memory.set(memKey, fromDisk);
      return fromDisk.data;
    }

    return null;
  }

  async set(namespace, key, data) {
    const entry = { updatedAt: Date.now(), data };
    this.memory.set(`${namespace}:${key}`, entry);
    if (!this.enabled) return;
    await writeJsonFile(this.filePathFor(namespace, key), entry);
    logger.debug(`Cache atualizado: ${namespace}/${key}`);
  }

  /**
   * Salva uma resposta não reconhecida (categoria `unknown`) para inspeção manual futura —
   * não participa do fluxo de leitura/TTL, é só um registro para facilitar adaptação do código
   * quando o Sofascore mudar algum endpoint (ver config.network.saveUnknownEndpoints).
   */
  async saveUnknown(pathname, json) {
    if (!config.network.saveUnknownEndpoints) return;
    const filePath = path.join(this.dir, 'unknown', `${slugify(pathname)}.json`);
    await writeJsonFile(filePath, { pathname, capturedAt: new Date().toISOString(), json });
  }
}

export default new DiscoveryCache();
