import fs from 'node:fs/promises';
import path from 'node:path';
import config from './config.js';
import { readTextLines, slugify, extractYearTokens } from './utils.js';

/**
 * Nome do arquivo de exportação de URLs de uma competição+temporada específica — um arquivo por
 * competição (ex.: `urls_premier-league_2526.txt`), em vez de um único `urls.txt` combinado.
 * Mantém o mesmo critério de slug usado em `queueStore.queueFileName`, só que com as duas partes
 * separadas por `_` em vez de `-` (para ficar claro onde termina o campeonato e começa a
 * temporada, já que o slug do campeonato também pode conter hífens, ex.: "premier-league").
 */
export function urlsFileName(tournament, season) {
  const tournamentSlug = slugify(tournament.slug || tournament.name);
  const seasonTokens = extractYearTokens(season.year ?? season.name).join('');
  const seasonSlug = seasonTokens || slugify(season.year || season.name);
  return `urls_${tournamentSlug}_${seasonSlug}.txt`;
}

export function urlsFilePathFor(tournament, season) {
  return path.join(config.urls.dir, urlsFileName(tournament, season));
}

/**
 * Acrescenta `urls` a `filePath` (uma por linha), sem duplicar as que já estiverem lá — sem
 * NUNCA reescrever o arquivo inteiro. Formato deliberadamente mínimo (só a URL, sem metadados),
 * pensado para alimentar o coletor principal diretamente (`node index.js --file urls/....txt`).
 *
 * Importante (lição aprendida): a versão anterior lia o conteúdo existente, mesclava em memória
 * e regravava o arquivo inteiro. Se essa leitura por qualquer motivo devolvesse menos linhas do
 * que o arquivo realmente tinha (corrida, arquivo bloqueado por sincronização de disco — ex.:
 * OneDrive —, etc.), a escrita subsequente apagava silenciosamente tudo que não tivesse sido
 * lido. Usar `fs.appendFile` elimina essa classe de bug por construção: só é possível ACRESCENTAR
 * bytes ao final do arquivo, nunca truncar ou substituir o que já existe — o pior caso possível
 * de uma leitura ruim aqui é acrescentar uma URL duplicada, nunca perder dado.
 *
 * A fila rica com estado de processamento (`PENDING`/`RUNNING`/`COMPLETED`/...) continua sendo
 * gerada normalmente em `queue/*.json` por `queueBuilder.js`/`queueStore.js` — este módulo só
 * produz, a partir dela, uma exportação derivada e mais simples, uma por competição+temporada.
 *
 * @param {string} filePath
 * @param {string[]} urls
 * @returns {Promise<{ filePath: string, total: number, added: number }>}
 */
export async function mergeUrlsIntoFile(filePath, urls) {
  // Best-effort: usado só para não acrescentar duplicatas óbvias. Se a leitura falhar ou
  // devolver menos linhas do que a realidade, o pior resultado é uma duplicata no arquivo — não
  // há como isso apagar conteúdo, já que só acrescentamos abaixo.
  const existing = await readTextLines(filePath).catch(() => []);
  const seen = new Set(existing);
  const toAppend = [];

  for (const url of urls) {
    if (!url || seen.has(url)) continue;
    seen.add(url);
    toAppend.push(url);
  }

  if (toAppend.length > 0) {
    await fs.mkdir(path.dirname(filePath), { recursive: true });
    await fs.appendFile(filePath, `${toAppend.join('\n')}\n`, 'utf-8');
  }

  return { filePath, total: existing.length + toAppend.length, added: toAppend.length };
}
