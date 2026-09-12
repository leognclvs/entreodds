import fs from 'node:fs/promises';
import path from 'node:path';
import config from '../core/config.js';
import { CATEGORY_FILENAMES, unknownFilename } from './parser.js';
import { slugify } from './utils.js';

// Escrita atômica: grava em um arquivo temporário e renomeia, evitando arquivos truncados
// caso o processo seja interrompido no meio da escrita.
async function atomicWriteJson(filePath, data) {
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  const tmpPath = `${filePath}.${process.pid}.tmp`;
  await fs.writeFile(tmpPath, JSON.stringify(data, null, 2), 'utf-8');
  await fs.rename(tmpPath, filePath);
}

export function matchDir(matchId) {
  return path.join(config.outputDir, String(matchId));
}

// Salva o JSON exatamente como recebido (sem alterar estrutura, remover ou converter campos).
export async function saveCategory(matchId, category, data, pathname) {
  const filename =
    CATEGORY_FILENAMES[category] ||
    (category === 'unknown' ? path.join('misc', unknownFilename(pathname)) : `${category}.json`);
  const filePath = path.join(matchDir(matchId), filename);
  await atomicWriteJson(filePath, data);
  return filePath;
}

export async function savePlayers(matchId, playersMap) {
  const dir = path.join(matchDir(matchId), 'players');
  const written = [];
  for (const [playerId, data] of playersMap.entries()) {
    const filePath = path.join(dir, `${playerId}.json`);
    // eslint-disable-next-line no-await-in-loop
    await atomicWriteJson(filePath, data);
    written.push(filePath);
  }
  return written;
}

// Deriva o nome da subpasta de temporada (ex.: "premier-league-2526") a partir do JSON bruto
// capturado da categoria "match" (endpoint `event/{id}`, ver parser.js). Devolve `null` quando o
// campeonato/temporada não puderem ser identificados (ex.: 'match' nunca foi capturado) — quem
// chama decide então manter a partida em matches/{matchId}/ sem subpasta, sem quebrar nada.
export function seasonFolderFor(matchJson) {
  const event = matchJson?.event ?? matchJson;
  const tournamentName = event?.tournament?.uniqueTournament?.name ?? event?.tournament?.name;
  const seasonLabel = event?.season?.year ?? event?.season?.name;
  if (!tournamentName || !seasonLabel) return null;
  return `${slugify(tournamentName)}-${slugify(seasonLabel)}`;
}

// Move matches/{matchId}/ (estrutura usada durante a coleta, ver matchDir) para
// matches/{seasonFolder}/{matchId}/, uma vez que a temporada já é conhecida. Se o destino já
// existir (reprocessamento da mesma partida), substitui — a coleta mais recente prevalece.
export async function moveToSeasonFolder(matchId, seasonFolder) {
  const from = matchDir(matchId);
  const to = path.join(config.outputDir, seasonFolder, String(matchId));
  if (path.resolve(from) === path.resolve(to)) return to;
  await fs.mkdir(path.dirname(to), { recursive: true });
  await fs.rm(to, { recursive: true, force: true });
  await fs.rename(from, to);
  return to;
}
