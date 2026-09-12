import { sanitizeFilename } from './utils.js';

// A API da Sofascore é servida em /api/v{n}/... a partir do próprio host do site
// (ex.: www.sofascore.com/api/v1/event/123). Removemos esse prefixo de versão antes de
// comparar as regras abaixo, e todas as regras são ANCORADAS no início (^) do caminho
// restante. Isso é essencial: várias respostas legítimas contêm "event/{id}/..." como um
// SUBCAMINHO de outro recurso não relacionado à partida (ex.: /fantasy/event/{id} ou
// /tv/channel/{id}/event/{id}/votes) — sem ancoragem, essas respostas seriam confundidas
// com os endpoints reais da partida e sobrescreveriam dados corretos.
const API_PREFIX = /^\/api\/v\d+\//;

function normalizePath(pathname) {
  return pathname.replace(API_PREFIX, '').replace(/^\//, '');
}

// Cada regra mapeia um trecho do caminho da API da Sofascore para uma categoria de dado.
// Para suportar um endpoint novo (ou uma mudança futura), basta adicionar uma linha aqui —
// nenhuma outra parte do código depende de endpoints fixos. Regras mais específicas devem
// vir antes das mais genéricas, já que a primeira regra que casar é usada.
const ENDPOINT_RULES = [
  { category: 'playerStatistics', regex: /^event\/(\d+)\/player\/(\d+)\/statistics/, hasPlayer: true },
  { category: 'lineups', regex: /^event\/(\d+)\/lineups/ },
  { category: 'statistics', regex: /^event\/(\d+)\/statistics/ },
  { category: 'incidents', regex: /^event\/(\d+)\/incidents/ },
  { category: 'winProbability', regex: /^event\/(\d+)\/graph\/win-probability/ },
  { category: 'graph', regex: /^event\/(\d+)\/graph$/ },
  { category: 'bestPlayers', regex: /^event\/(\d+)\/best-players/ },
  { category: 'pregameForm', regex: /^event\/(\d+)\/pregame-form/ },
  { category: 'averagePositions', regex: /^event\/(\d+)\/average-positions/ },
  { category: 'h2h', regex: /^event\/(\d+)\/h2h/ },
  { category: 'standings', regex: /^event\/(\d+)\/standings/ },
  { category: 'managers', regex: /^event\/(\d+)\/managers/ },
  { category: 'comments', regex: /^event\/(\d+)\/comments/ },
  { category: 'votes', regex: /^event\/(\d+)\/votes/ },
  { category: 'highlights', regex: /^event\/(\d+)\/highlights/ },
  { category: 'officialTweets', regex: /^event\/(\d+)\/official-tweets/ },
  { category: 'aiInsights', regex: /^event\/(\d+)\/ai-insights/ },
  {
    // Há uma resposta por provedor de odds/mercado (ex.: odds/1/all, odds/100/featured).
    // Cada combinação vira um arquivo próprio para não sobrescrever as demais.
    category: 'odds',
    regex: /^event\/(\d+)\/odds\/([\w-]+)\/([\w-]+)/,
    buildCategory: (m) => `odds_${m[2]}_${m[3]}`,
  },
  {
    category: 'winningOdds',
    regex: /^event\/(\d+)\/provider\/([\w-]+)\/winning-odds/,
    buildCategory: (m) => `winningOdds_${m[2]}`,
  },
  { category: 'match', regex: /^event\/(\d+)$/ },
];

const GENERIC_MATCH_ID = /^event\/(\d+)/;

// Nome de arquivo de saída (fora de players/) para as categorias mais comuns. Categorias sem
// entrada aqui (incluindo as dinâmicas de odds) caem no padrão `${category}.json` em saver.js.
export const CATEGORY_FILENAMES = {
  match: 'match.json',
  statistics: 'statistics.json',
  incidents: 'events.json',
  lineups: 'lineups.json',
  graph: 'graph.json',
  winProbability: 'win_probability.json',
  bestPlayers: 'best_players.json',
  pregameForm: 'pregame_form.json',
  averagePositions: 'average_positions.json',
  h2h: 'h2h.json',
  standings: 'standings.json',
  managers: 'managers.json',
  comments: 'comments.json',
  votes: 'votes.json',
  highlights: 'highlights.json',
  officialTweets: 'official_tweets.json',
  aiInsights: 'ai_insights.json',
};

// Analisa a URL de uma resposta e devolve a categoria + IDs relevantes, ou null se a URL
// não estiver relacionada a uma partida (ex.: assets estáticos, imagens, analytics).
export function classifyUrl(rawUrl) {
  let pathname;
  try {
    pathname = new URL(rawUrl).pathname;
  } catch {
    return null;
  }

  const normalized = normalizePath(pathname);

  for (const rule of ENDPOINT_RULES) {
    const match = normalized.match(rule.regex);
    if (!match) continue;
    return {
      category: rule.buildCategory ? rule.buildCategory(match) : rule.category,
      matchId: match[1],
      playerId: rule.hasPlayer ? match[2] : null,
    };
  }

  // Endpoint não mapeado, mas ainda pertence a uma partida (começa com /event/{id}/...).
  // Continuamos capturando para não perder dados quando a Sofascore mudar/adicionar endpoints.
  const generic = normalized.match(GENERIC_MATCH_ID);
  if (generic) {
    return { category: 'unknown', matchId: generic[1], playerId: null, pathname };
  }

  return null;
}

export function unknownFilename(pathname) {
  return `${sanitizeFilename(pathname)}.json`;
}

// Filtra por host (sufixo, para aceitar tanto www.sofascore.com quanto api.sofascore.com,
// caso a Sofascore volte a usar um subdomínio dedicado) e por prefixo de caminho /api/,
// evitando responses JSON de terceiros (anúncios, SDKs de vídeo, etc.) que não interessam.
export function isRelevantResponse(url, apiHostSuffix) {
  if (typeof url !== 'string') return false;
  try {
    const parsed = new URL(url);
    return parsed.hostname.endsWith(apiHostSuffix) && parsed.pathname.startsWith('/api/');
  } catch {
    return false;
  }
}

// O endpoint de escalações (lineups) da Sofascore já traz um objeto `statistics` por jogador
// (minutos, nota, finalizações, passes, etc.). Usamos essa fonte como base para os arquivos
// players/*.json; se um endpoint dedicado de estatísticas individuais também for capturado
// (categoria 'playerStatistics'), ele é mesclado por cima em collector.js.
export function extractPlayersFromLineups(lineups) {
  const players = [];
  for (const side of ['home', 'away']) {
    const team = lineups?.[side];
    if (!team?.players?.length) continue;
    for (const entry of team.players) {
      const playerId = entry?.player?.id;
      if (!playerId) continue;
      players.push({
        playerId: String(playerId),
        data: { ...entry, team: side },
      });
    }
  }
  return players;
}
