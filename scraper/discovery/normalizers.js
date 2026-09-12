import config from './config.js';
import { slugify } from './utils.js';

/**
 * Funções puras de normalização: transformam o JSON bruto do Sofascore nos objetos canônicos
 * usados pelo restante do módulo, e constroem as URLs do site a partir de IDs/slugs já
 * conhecidos. Mantidas isoladas (sem I/O, sem rede) para serem fáceis de testar e de adaptar
 * caso o Sofascore mude nomes de campo — o resto do código nunca lê o JSON bruto diretamente.
 */

const STATUS_MAP = {
  notstarted: 'not_started',
  inprogress: 'in_progress',
  finished: 'finished',
  postponed: 'postponed',
  canceled: 'canceled',
  cancelled: 'canceled',
  interrupted: 'interrupted',
  suspended: 'suspended',
  abandoned: 'abandoned',
  delayed: 'delayed',
};

function normalizeStatus(rawStatus) {
  const type = rawStatus?.type ? String(rawStatus.type).toLowerCase() : null;
  return {
    code: rawStatus?.code ?? null,
    description: rawStatus?.description ?? null,
    type: type ? (STATUS_MAP[type] || type) : 'unknown',
  };
}

/**
 * @param {object} entity resultado bruto de `/api/v1/unique-tournament/{id}` (usado só para
 *   busca por id numérico direto — ver tournamentService.js#fetchTournamentById; a busca por
 *   nome não passa mais por aqui, ver browserSearch.js).
 */
export function normalizeTournament(entity) {
  return {
    id: entity.id,
    name: entity.name,
    slug: entity.slug || slugify(entity.name),
    country: entity.category?.name ?? null,
    countrySlug: entity.category?.slug ?? null,
    raw: entity,
  };
}

/** @param {object} season item bruto da lista `unique-tournament/{id}/seasons` */
export function normalizeSeason(season) {
  return {
    id: season.id,
    name: season.name ?? null,
    year: season.year ?? null,
    raw: season,
  };
}

/** @param {object|number} round item bruto de `.../rounds` (pode ser `{round, name, slug}` ou número) */
export function normalizeRound(round) {
  if (typeof round === 'number') return { round, name: null, slug: null };
  return {
    round: round.round ?? round.number ?? null,
    name: round.name ?? null,
    slug: round.slug ?? null,
  };
}

/**
 * Constrói a URL pública da partida no site do Sofascore. Prioriza `customId` (identificador
 * curto usado nas URLs reais) quando presente na resposta da API; quando ausente, cai para o
 * `eventId` numérico como último segmento — funcional para localizar a partida, mas marcado em
 * `urlIsFallback` para quem for persistir/depurar saber que não é a URL "canônica" exibida pelo
 * navegador (ver README.md, seção "Limitações conhecidas").
 *
 * O fragmento `#id:{eventId}` no final replica o formato real usado pelo próprio site do
 * Sofascore (`.../match/{slug}/{customId}#id:{eventId}`) e não é cosmético: confirmamos com
 * dados reais que a Sofascore pode reaproveitar o MESMO `slug`+`customId` para o jogo de ida e o
 * de volta entre os mesmos dois times na mesma temporada (ex.: Bournemouth x Liverpool na
 * rodada 1 e o retorno na rodada 23 — mesmo slug "bournemouth-liverpool", mesmo customId "Uskb",
 * `eventId` diferente). Sem esse fragmento, as duas partidas gerariam URLs idênticas e uma delas
 * nunca seria coletada. `eventId` é o único campo que garantidamente não colide.
 */
export function buildMatchUrl(event) {
  const homeSlug = event.homeTeam?.slug || slugify(event.homeTeam?.name);
  const awaySlug = event.awayTeam?.slug || slugify(event.awayTeam?.name);
  const matchSlug = event.slug || `${homeSlug}-${awaySlug}`;
  const idSegment = event.customId || String(event.id);
  return {
    url: `${config.site.baseUrl}/football/match/${matchSlug}/${idSegment}#id:${event.id}`,
    slug: matchSlug,
    urlIsFallback: !event.customId,
  };
}

/**
 * Deriva a "fase" da partida (ex.: "Quarterfinals", "Group A"), só quando há uma informação
 * realmente distinta do nome do campeonato — em rodadas normais de liga, `event.tournament.name`
 * é idêntico a `event.tournament.uniqueTournament.name` (mera referência de volta ao
 * campeonato), o que não é uma "fase" e resultaria em duplicar `tournament` sem necessidade.
 */
function extractStage(event) {
  if (event.roundInfo?.name) return event.roundInfo.name;
  const subTournamentName = event.tournament?.name;
  const parentTournamentName = event.tournament?.uniqueTournament?.name;
  if (subTournamentName && subTournamentName !== parentTournamentName) return subTournamentName;
  return null;
}

/**
 * Normaliza um evento (partida) bruto do Sofascore para o objeto canônico do Discovery Engine.
 * @param {object} event
 * @param {{tournamentName: string, country: string, seasonLabel: string}} context
 */
export function normalizeMatch(event, context) {
  const { url, slug, urlIsFallback } = buildMatchUrl(event);
  const kickoff = event.startTimestamp
    ? new Date(event.startTimestamp * 1000).toISOString()
    : null;

  return {
    eventId: event.id,
    url,
    tournament: context.tournamentName,
    country: context.country,
    season: context.seasonLabel,
    round: event.roundInfo?.round ?? event.round ?? null,
    stage: extractStage(event),
    homeTeam: event.homeTeam?.name ?? null,
    awayTeam: event.awayTeam?.name ?? null,
    kickoff,
    status: normalizeStatus(event.status),
    slug,
    urlIsFallback,
    // Campos adicionais disponibilizados pela Sofascore que não fazem parte do schema mínimo
    // pedido, mas que podem ser úteis ao coletor/consumidor — nada é descartado.
    extra: {
      homeScore: event.homeScore ?? null,
      awayScore: event.awayScore ?? null,
      venue: event.venue?.stadium?.name ?? null,
      referee: event.referee?.name ?? null,
      winnerCode: event.winnerCode ?? null,
    },
  };
}
