import { ValidationError, SeasonNotFoundError, AmbiguousTournamentError } from './errors.js';
import { normalizeText, extractYearTokens } from './utils.js';
import config from './config.js';
import logger from './logger.js';

function canonicalizeComparableText(value) {
  return normalizeText(value).replace(/[-_/]+/g, ' ').replace(/\s+/g, ' ').trim();
}

function queryTokens(value) {
  return canonicalizeComparableText(value).split(' ').filter(Boolean);
}

/**
 * Expande siglas conhecidas (ex.: "EPL" -> "premier league") antes da busca — necessário
 * porque a sigla não tem NENHUMA sobreposição textual com o nome completo do campeonato, então
 * nenhuma comparação por substring/distância (o resto deste arquivo) conseguiria ligar uma à
 * outra sozinha. Ver config.aliases para a lista.
 * @returns {string} a query original, ou sua expansão se ela bater com um alias conhecido.
 */
export function expandAlias(query) {
  const normalized = normalizeText(query);
  const expanded = config.aliases[normalized];
  if (expanded) {
    logger.debug(`Sigla "${query}" expandida para "${expanded}".`);
    return expanded;
  }
  return query;
}

/**
 * Normaliza os argumentos públicos de `discoverTournament`, aceitando tanto a forma posicional
 * quanto a forma de objeto (ver README.md, "API pública").
 * @returns {{tournament: string, season: string}}
 */
export function parseDiscoverArgs(tournamentOrOptions, maybeSeason) {
  let tournament;
  let season;

  if (typeof tournamentOrOptions === 'object' && tournamentOrOptions !== null) {
    ({ tournament, season } = tournamentOrOptions);
  } else {
    tournament = tournamentOrOptions;
    season = maybeSeason;
  }

  if (!tournament || typeof tournament !== 'string' || !tournament.trim()) {
    throw new ValidationError('É necessário informar o nome, slug, id ou país do campeonato.');
  }
  if (!season || typeof season !== 'string' || !season.trim()) {
    throw new ValidationError('É necessário informar a temporada (ex.: "2025/2026" ou "2025").');
  }

  return { tournament: tournament.trim(), season: season.trim() };
}

/**
 * Muitos países têm um campeonato literalmente chamado do mesmo jeito (ex.: "Premier League"
 * existe na Inglaterra, na Líbia, e várias outras ligas usam o mesmo nome genérico com um país
 * na frente). Quando mais de um candidato casa igualmente bem com o termo buscado, desempata
 * pelo `userCount` (número de seguidores no Sofascore) — uma proxy razoável de "qual dessas é a
 * competição que a pessoa provavelmente quis dizer". Só lança `AmbiguousTournamentError` quando
 * não há um vencedor claro (contagens ausentes ou empatadas), pedindo então país ou id.
 */
function resolveByPopularity(query, matches, reason) {
  if (matches.length === 1) return matches[0];

  const ranked = [...matches].sort(
    (a, b) => (b.raw?.userCount ?? 0) - (a.raw?.userCount ?? 0),
  );
  const [top, runnerUp] = ranked;
  const topCount = top.raw?.userCount ?? 0;
  const runnerUpCount = runnerUp.raw?.userCount ?? 0;

  if (topCount > runnerUpCount) {
    logger.warn(
      `"${query}" ${reason} ${matches.length} campeonatos (${matches.map((c) => `${c.name}/${c.country}`).join(', ')}). ` +
        `Assumindo o mais popular: ${top.name} (${top.country}). Para escolher outro, use o id (ex.: "${runnerUp.id}") ou inclua o país no termo de busca.`,
    );
    return top;
  }

  throw new AmbiguousTournamentError(
    `"${query}" ${reason} ${matches.length} campeonatos e não foi possível decidir por popularidade. Especifique o país ou use o id.`,
    { candidates: matches.map((c) => ({ id: c.id, name: c.name, country: c.country })) },
  );
}

/**
 * Escolhe, entre os campeonatos encontrados na busca, o que melhor casa com o termo informado.
 * Prioriza: (1) slug exato, (2) nome exato (normalizado), (3) nome que contém o termo. Busca
 * por id numérico exato é resolvida antes de chegar aqui (ver `tournamentService.findTournament`
 * — busca por id vai direto no endpoint do campeonato, não passa pela busca textual).
 */
export function pickTournamentMatch(query, candidates) {
  if (candidates.length === 0) return null;

  const normalizedQuery = canonicalizeComparableText(query);
  const tokens = queryTokens(query);

  const bySlug = candidates.find((c) => canonicalizeComparableText(c.slug) === normalizedQuery);
  if (bySlug) return bySlug;

  const exactName = candidates.filter((c) => canonicalizeComparableText(c.name) === normalizedQuery);
  if (exactName.length > 0) {
    return resolveByPopularity(query, exactName, 'casou exatamente com');
  }

  const partial = candidates.filter((c) => {
    const normalizedName = canonicalizeComparableText(c.name);
    const normalizedSlug = canonicalizeComparableText(c.slug);
    return normalizedName.includes(normalizedQuery) || normalizedSlug.includes(normalizedQuery);
  });
  if (partial.length > 0) {
    return resolveByPopularity(query, partial, 'casou parcialmente com');
  }

  const tokenMatch = candidates.filter((c) => {
    const haystacks = [canonicalizeComparableText(c.name), canonicalizeComparableText(c.slug)];
    return haystacks.some((text) => tokens.every((token) => text.includes(token)));
  });
  if (tokenMatch.length > 0) {
    return resolveByPopularity(query, tokenMatch, 'casou pelos tokens do nome/slug');
  }

  return null;
}

/**
 * Localiza, entre as temporadas de um campeonato, a que corresponde ao rótulo informado pelo
 * usuário. O Sofascore representa temporadas de formas distintas por competição (`"25/26"`,
 * `"2025/2026"`, `"2025"`), então a comparação é feita por interseção de blocos de dígitos
 * (anos), não por igualdade literal de string.
 */
export function findMatchingSeason(seasonLabel, seasons) {
  const wantedYears = extractYearTokens(seasonLabel).map((y) => y.slice(-2)); // últimos 2 dígitos
  if (wantedYears.length === 0) {
    throw new ValidationError(`Temporada "${seasonLabel}" não contém nenhum ano reconhecível.`);
  }

  const matches = seasons.filter((season) => {
    const candidateYears = extractYearTokens(`${season.name ?? ''} ${season.year ?? ''}`).map(
      (y) => y.slice(-2),
    );
    return wantedYears.every((y) => candidateYears.includes(y));
  });

  if (matches.length === 0) {
    throw new SeasonNotFoundError(
      `Temporada "${seasonLabel}" não encontrada. Temporadas disponíveis: ` +
        seasons.slice(0, 10).map((s) => s.name ?? s.year).join(', '),
      { available: seasons.map((s) => ({ id: s.id, name: s.name, year: s.year })) },
    );
  }

  // Em caso de mais de um casamento (raro), prefere o mais recente (maior id costuma ser mais recente).
  return matches.sort((a, b) => (b.id ?? 0) - (a.id ?? 0))[0];
}
