import logger from './logger.js';
import cache from './cache.js';
import { endpoints } from './endpoints.js';
import { normalizeTournament } from './normalizers.js';
import { pickTournamentMatch, expandAlias } from './validator.js';
import { TournamentNotFoundError } from './errors.js';
import { normalizeText } from './utils.js';
import { searchTournamentsViaUI, openTournamentPage } from './browserSearch.js';
import { getCachedBySearchTerm, getCachedByTournamentId, saveTournament, touchVerified } from './tournamentCache.js';

function stripSponsorSuffix(query) {
  const words = query.trim().split(/\s+/).filter(Boolean);
  if (words.length <= 1) return null;
  return words.slice(0, -1).join(' ');
}

/**
 * Busca um campeonato pelo id numérico exato do Sofascore, direto no endpoint do campeonato
 * (`/unique-tournament/{id}`) — **não** é um endpoint de busca (não navega para
 * `/api/v1/search/*`), é uma consulta direta por um id que o usuário já informou. Devolve
 * `null` se o id não existir (a API responde `{ error: { code: 404 } }`).
 */
async function fetchTournamentById(session, id) {
  const numericId = Number(id);
  const cachedPermanent = await getCachedByTournamentId(numericId);
  if (cachedPermanent) {
    await touchVerified(numericId);
    return cachedPermanent;
  }

  const cacheKey = `id:${id}`;
  const cached = await cache.get('tournaments', cacheKey);
  if (cached) return cached;

  const json = await session.fetchApiJson(endpoints.tournamentById(id), `campeonato id=${id}`);
  const entity = json?.uniqueTournament;
  if (!entity?.id) {
    await cache.saveUnknown(`tournament-${id}`, json);
    return null;
  }

  const tournament = normalizeTournament(entity);
  await cache.set('tournaments', cacheKey, tournament);
  await saveTournament(tournament, String(id));
  return tournament;
}

/**
 * Busca campeonatos por nome via navegação real na caixa de pesquisa do site (ver
 * browserSearch.js) — NUNCA navega para /api/v1/search/*. Devolve a lista de candidatos já no
 * formato usado pelo resto do módulo (compatível com o que a antiga busca via API produzia),
 * para que `pickTournamentMatch`/`resolveByPopularity` (validator.js) funcionem sem alterações.
 */
export async function searchTournaments(session, query) {
  const candidates = await searchTournamentsViaUI(session, query);

  if (candidates.length === 0) {
    logger.warn(`[DISCOVERY] Nenhum campeonato encontrado na busca por "${query}".`);
    return [];
  }

  return candidates.map((c) => ({
    id: c.id,
    name: c.name,
    slug: c.slug,
    country: c.country,
    countrySlug: c.countrySlug,
    sport: c.sport,
    raw: { userCount: c.followers, href: c.href },
  }));
}

/**
 * Localiza um único campeonato a partir do termo informado pelo usuário. Ordem de resolução:
 *   1. Id numérico exato -> consulta direta (fetchTournamentById), sem busca nenhuma.
 *   2. Cache permanente (tabela `tournaments`, ver tournamentCache.js) pelo termo normalizado —
 *      se encontrado, USA DIRETO, sem abrir o navegador (ver README.md, "Cache permanente").
 *   3. Busca via UI (searchTournaments -> pickTournamentMatch) e grava o resultado no cache
 *      permanente para a próxima vez.
 *
 * Lança `TournamentNotFoundError` (com todos os candidatos encontrados e uma sugestão, nunca só
 * "Falhou") se a busca não retornar nenhum campeonato correspondente, ou
 * `AmbiguousTournamentError` (propagada de `pickTournamentMatch`) se houver mais de um candidato
 * plausível sem um vencedor claro por popularidade.
 */
export async function findTournament(session, query) {
  const trimmed = query.trim();

  if (/^\d+$/.test(trimmed)) {
    logger.info(`[DISCOVERY] Localizando campeonato por id: ${trimmed}...`);
    const byId = await fetchTournamentById(session, trimmed);
    if (!byId) {
      throw new TournamentNotFoundError(
        `Nenhum campeonato encontrado com id=${trimmed}. ` +
          'Confira se não é o id da TEMPORADA (o número após "#id:" na URL do campeonato) — ' +
          'o id do campeonato é o número no final do caminho da URL, antes do "#".',
        { query: trimmed },
      );
    }
    logger.success(`[DISCOVERY] Competição localizada: ${byId.name} (${byId.country}), id=${byId.id}`);
    return byId;
  }

  const expandedQuery = expandAlias(trimmed);
  logger.info(
    `[DISCOVERY] Localizando campeonato: "${trimmed}"` +
      (expandedQuery !== trimmed ? ` (expandido para "${expandedQuery}")` : '') +
      '...',
  );

  const cached = await getCachedBySearchTerm(expandedQuery);
  if (cached) {
    logger.success(
      `[DISCOVERY] Campeonato encontrado no cache: ${cached.name} (${cached.country}), ` +
        `id=${cached.id} — nenhuma busca necessária.`,
    );
    await touchVerified(cached.id);
    return cached;
  }

  // Assinatura do conjunto de candidatos (ids ordenados) — usada logo abaixo pra detectar o caso
  // em que a "busca" devolve exatamente a mesma lista pra duas queries DIFERENTES (sinal forte de
  // que não é resultado de busca de verdade, e sim algum painel de "populares/em alta" da própria
  // Sofascore sendo lido por engano como se fosse resultado — ver comentário mais abaixo).
  const candidateSignature = (list) => list.map((c) => c.id).sort((a, b) => a - b).join(',');

  let candidates = await searchTournaments(session, expandedQuery);
  let effectiveQuery = expandedQuery;
  let lastSignature = candidateSignature(candidates);
  let match = candidates.length > 0 ? pickTournamentMatch(effectiveQuery, candidates) : null;

  // Fallback: nome de patrocinador na query (ex. "Brasileirão Betano", "Brasileirão Assaí") nunca
  // bate com o nome que o Sofascore usa internamente (ele não inclui patrocinador) — a busca real
  // via UI acaba não retornando o campeonato certo, e às vezes nem retorna nada relacionado (o
  // Sofascore cai numa lista de "sugestões/populares" quando o texto digitado não casa com nada).
  // Como o patrocinador do Brasileirão muda todo ano, não dá pra resolver isso com uma lista fixa
  // de aliases (ver config.aliases) — a estratégia genérica é tentar de novo com a ÚLTIMA PALAVRA
  // removida, repetindo até achar um match ou a query não poder mais encurtar.
  const triedQueries = [trimmed];
  let suspectedStaleList = false;
  const MAX_SHORTEN_ATTEMPTS = 2;
  for (let attempt = 0; !match && attempt < MAX_SHORTEN_ATTEMPTS; attempt += 1) {
    const shortened = stripSponsorSuffix(effectiveQuery);
    if (!shortened) break;
    effectiveQuery = shortened;
    triedQueries.push(effectiveQuery);
    logger.info(`[DISCOVERY] Sem correspondência — tentando termo mais curto: "${effectiveQuery}"...`);
    candidates = await searchTournaments(session, effectiveQuery);
    const signature = candidateSignature(candidates);
    const directMatch = candidates.length > 0 ? pickTournamentMatch(effectiveQuery, candidates) : null;

    // Duas queries de texto DIFERENTE nunca deveriam produzir a MESMA lista de ids se a busca
    // estivesse realmente filtrando por texto — quando isso acontece, o que foi lido não é
    // resultado de busca nenhum (é algum bloco fixo da página, ex. "campeonatos populares"),
    // então não faz sentido nem tentar casar contra ele: trata como se não tivesse achado nada.
    // Exceção importante: se o termo encurtado JÁ casa claramente com algum item dessa lista,
    // isso não é evidência suficiente de "painel fixo". O caso real do print do usuário é
    // justamente esse: "Brasileirão Betano" -> "Brasileirão" ainda pode mostrar o MESMO item
    // correto, porque a busca ficou mais ampla mas o primeiro/único resultado continuou sendo o
    // campeonato certo. Descartar essa lista só porque os ids repetiram gerava um falso
    // negativo e escondia um resultado válido.
    if (candidates.length > 0 && signature === lastSignature && !directMatch) {
      suspectedStaleList = true;
      logger.warn(
        `[DISCOVERY] A busca por "${effectiveQuery}" devolveu exatamente os mesmos ${candidates.length} ` +
          'resultados da tentativa anterior (mesmos ids) — provável painel de "populares/em alta" da ' +
          'Sofascore sendo lido no lugar de resultado de busca real. Ignorando esses candidatos.',
      );
      lastSignature = signature;
      continue;
    }

    lastSignature = signature;
    match = directMatch;
  }

  if (!match) {
    const list = suspectedStaleList
      ? []
      : candidates.slice(0, 10).map((c) => `  - ${c.name} (${c.country ?? '?'}) — id=${c.id}`);
    const listStr = list.join('\n');
    const triedNote = triedQueries.length > 1
      ? `Pesquisas tentadas (a última palavra foi removida a cada tentativa sem sucesso): ${triedQueries.map((q) => `"${q}"`).join(', ')}`
      : `Pesquisa: "${trimmed}"`;
    const staleWarning = suspectedStaleList
      ? '\n\nAVISO: a busca na Sofascore devolveu a mesma lista de campeonatos pra queries diferentes ' +
        '(sinal de que não são resultados de busca reais, e sim algum painel fixo de "populares" sendo ' +
        'lido por engano). Repetir a busca automaticamente não deve resolver — use o id numérico do ' +
        'campeonato (extraído manualmente da URL no Sofascore) pra este caso.'
      : '';
    throw new TournamentNotFoundError(
      `Campeonato não encontrado.\n\n${triedNote}${staleWarning}\n\n` +
        `Resultados encontrados na última tentativa (${suspectedStaleList ? 0 : candidates.length}):\n${listStr || '  nenhum'}\n\n` +
        `Sugestão: nenhum bateu com "${effectiveQuery}" o suficiente — se o nome tinha patrocinador ` +
        '(ex. "Brasileirão Betano"), tente sem ele; tente um dos nomes acima; ou use o id numérico exato.',
      {
        query: trimmed,
        expandedQuery,
        triedQueries,
        suspectedStaleList,
        candidates: suspectedStaleList ? [] : candidates.map((c) => ({ id: c.id, name: c.name, country: c.country })),
      },
    );
  }

  logger.info(`[DISCOVERY] Selecionando: ${match.name} (${match.country ?? '?'}).`);
  try {
    await openTournamentPage(session, { href: match.raw?.href ?? `/${match.sport ?? 'football'}/tournament/${match.countrySlug}/${match.slug}/${match.id}` });
  } catch (err) {
    logger.debug(`Não foi possível abrir a página do campeonato (seguindo mesmo assim): ${err.message}`);
  }

  logger.success(`[DISCOVERY] Competição localizada: ${match.name} (${match.country}), id=${match.id}`);
  logger.info(`[DISCOVERY] Tournament ID: ${match.id}`);

  // Cacheia pelo termo que REALMENTE bateu (`effectiveQuery`), nunca pelo termo original
  // (`expandedQuery`) quando o fallback de encurtamento precisou entrar em ação. Salvar pelo
  // termo original faria uma busca mais específica que precisou ser encurtada (ex.: "Brasileirão
  // Série B" encurtado pra "Brasileirão", que por sua vez casa AMBIGUAMENTE com 8 campeonatos e
  // assume o mais popular) gravar esse resultado ambíguo como se fosse a resposta definitiva
  // para o termo específico original — a próxima busca por "Brasileirão Série B" acertaria o
  // cache e devolveria o campeonato ERRADO (ex.: Série A) direto, sem nem tentar buscar de novo.
  // Cachear pelo termo efetivo evita isso: "Brasileirão Série B" nunca é gravado como sinônimo de
  // "Brasileirão", só o termo que genuinamente produziu esse candidato é.
  await saveTournament(match, effectiveQuery);
  return match;
}

/**
 * Lista campeonatos de um país. Ponto de extensão: hoje reaproveita `searchTournaments` com o
 * nome do país como termo, mas fica isolado em função própria para quem quiser trocar a
 * estratégia sem tocar nos chamadores (ver README.md, "Pontos de extensão").
 */
export async function searchTournamentsByCountry(session, country) {
  const all = await searchTournaments(session, country);
  return all.filter((t) => normalizeText(t.country) === normalizeText(country));
}
