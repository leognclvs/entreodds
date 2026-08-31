import fs from 'node:fs/promises';
import path from 'node:path';

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Normaliza um texto livre para comparação tolerante a acentos/maiúsculas/espaços. */
export function normalizeText(value) {
  return String(value ?? '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '') // remove acentos (marcas diacríticas combinantes)
    .toLowerCase()
    .trim()
    .replace(/\s+/g, ' ');
}

/** Gera um slug (kebab-case, ascii) a partir de um texto — usado em nomes de arquivo/URLs. */
export function slugify(value) {
  return normalizeText(value)
    .replace(/[^a-z0-9\s-]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '') || 'unknown';
}

/**
 * Extrai a sequência de dígitos de um rótulo de temporada, aceitando os formatos usados pelo
 * Sofascore e pelo usuário: "2025/2026", "2025", "25/26", "2025-2026".
 * @returns {string[]} lista de blocos de dígitos encontrados, ex.: ["2025", "2026"]
 */
export function extractYearTokens(value) {
  return String(value ?? '').match(/\d+/g) || [];
}

async function atomicWriteFile(filePath, content) {
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  const tmpPath = `${filePath}.${process.pid}.${Date.now()}.tmp`;
  await fs.writeFile(tmpPath, content, 'utf-8');
  await fs.rename(tmpPath, filePath);
}

/** Grava JSON em disco de forma atômica (escreve em arquivo temporário e renomeia). */
export async function writeJsonFile(filePath, data) {
  await atomicWriteFile(filePath, JSON.stringify(data, null, 2));
}

/**
 * Lê um arquivo JSON, devolvendo `fallback` apenas se o arquivo genuinamente não existir
 * (ENOENT). Qualquer outro erro (JSON corrompido, arquivo bloqueado por sincronização de disco,
 * permissão) é relançado — silenciar esses casos aqui seria perigoso para quem chama isto para
 * ler estado importante (ex.: a fila em `queueStore.js`), porque um erro transitório de leitura
 * viraria, sem aviso nenhum, "não havia nada salvo". Quem só quer um cache best-effort (ex.:
 * `cache.js`) deve envolver a chamada em try/catch e decidir tratar qualquer erro como miss.
 */
export async function readJsonFile(filePath, fallback = null) {
  try {
    const content = await fs.readFile(filePath, 'utf-8');
    return JSON.parse(content);
  } catch (err) {
    if (err.code === 'ENOENT') return fallback;
    throw err;
  }
}

/** Grava texto em disco de forma atômica (mesma técnica de `writeJsonFile`). */
export async function writeTextFile(filePath, text) {
  await atomicWriteFile(filePath, text);
}

/** Lê um arquivo de texto e devolve suas linhas não vazias (sem as quebras de linha). Devolve `[]` se o arquivo não existir. */
export async function readTextLines(filePath) {
  try {
    const content = await fs.readFile(filePath, 'utf-8');
    return content
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
  } catch (err) {
    if (err.code === 'ENOENT') return [];
    throw err;
  }
}

/**
 * Executa `fn` com retentativas (backoff linear simples) até `maxRetries` tentativas extras.
 * Usado por serviços de descoberta para tolerar falhas transitórias de rede/navegação.
 */
export async function withRetries(fn, { maxRetries, delayMs = 1000, onRetry } = {}) {
  let lastError;
  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    try {
      // eslint-disable-next-line no-await-in-loop
      return await fn(attempt);
    } catch (err) {
      lastError = err;
      if (attempt >= maxRetries) break;
      if (onRetry) onRetry(err, attempt + 1);
      // eslint-disable-next-line no-await-in-loop
      await sleep(delayMs * (attempt + 1));
    }
  }
  throw lastError;
}
