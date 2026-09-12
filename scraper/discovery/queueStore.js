import path from 'node:path';
import config from './config.js';
import logger from './logger.js';
import { readJsonFile, writeJsonFile, slugify } from './utils.js';

/**
 * Persistência em disco da fila de uma competição+temporada (`queue/{slug}-{season}.json`).
 * Responsabilidade única: ler/escrever o arquivo. A lógica de mesclagem/estado dos itens fica
 * em `queueBuilder.js` — este módulo não sabe o que é um "item de fila", só grava/lê arrays.
 */
export function queueFileName(tournament, season) {
  return `${slugify(tournament.slug || tournament.name)}-${slugify(season.year || season.name)}.json`;
}

export function queueFilePath(tournament, season) {
  return path.join(config.queue.dir, queueFileName(tournament, season));
}

/**
 * Carrega a fila persistida anteriormente para essa competição+temporada, ou `[]` se nunca
 * existiu. Se o arquivo existir mas não puder ser lido por outro motivo (JSON corrompido,
 * bloqueado por sincronização de disco — ex.: OneDrive/Dropbox — permissão, etc.), o erro **não**
 * é silenciado: é registrado como aviso e só então tratamos como fila vazia. Diferente do cache
 * (`cache.js`, onde qualquer erro de leitura é um miss inofensivo), aqui um erro engolido em
 * silêncio faria a fila inteira "esquecer" partidas já processadas (`COMPLETED`/`FAILED`) e
 * recriar tudo do zero na próxima descoberta — por isso o aviso explícito.
 */
export async function loadQueue(tournament, season) {
  const filePath = queueFilePath(tournament, season);
  let items;
  try {
    items = await readJsonFile(filePath, []);
  } catch (err) {
    logger.warn(
      `Não foi possível ler a fila existente em ${filePath} (${err.message}). ` +
        'Prosseguindo como se estivesse vazia — se isso for inesperado, verifique se o arquivo ' +
        'não está bloqueado por sincronização de disco (ex.: OneDrive) e rode a descoberta de novo.',
    );
    return [];
  }
  return Array.isArray(items) ? items : [];
}

/** Persiste a fila em disco (escrita atômica — ver `utils.writeJsonFile`). */
export async function saveQueue(tournament, season, items) {
  const filePath = queueFilePath(tournament, season);
  await writeJsonFile(filePath, items);
  return filePath;
}
