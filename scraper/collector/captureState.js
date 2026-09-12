// Estado + classificação de uma coleta, extraído de collector.js para ser reaproveitado tanto
// pelo caminho "API direta" (collector/apiCollector.js) quanto pelo caminho tradicional por
// abas (collector/collector.js) — os dois produzem exatamente o mesmo formato de saída
// (captured/players), então a camada de sincronização (sync/matchSync.js) não sabe nem precisa
// saber qual dos dois capturou os dados.
import logger from '../core/logger.js';
import config from '../core/config.js';
import { classifyUrl, extractPlayersFromLineups, isRelevantResponse } from './parser.js';
import { saveCategory, savePlayers, seasonFolderFor, moveToSeasonFolder, matchDir } from './saver.js';

export const CAPTURED_LABELS = {
  match: 'partida (match)',
  statistics: 'estatísticas',
  incidents: 'eventos (incidents)',
  lineups: 'escalações (lineups)',
  graph: 'gráfico (momentum)',
  winProbability: 'probabilidade de vitória',
  bestPlayers: 'melhores jogadores',
  pregameForm: 'forma pré-jogo',
  averagePositions: 'posições médias em campo',
  h2h: 'confronto direto (h2h)',
  standings: 'classificação',
  managers: 'técnicos',
  comments: 'comentários',
  votes: 'votação',
  highlights: 'melhores momentos',
  officialTweets: 'tweets oficiais',
  aiInsights: 'insights de IA',
  playerStatistics: 'estatísticas individuais de jogador',
};

export function labelFor(category) {
  if (CAPTURED_LABELS[category]) return CAPTURED_LABELS[category];
  if (category.startsWith('odds_')) return `odds (${category.slice(5)})`;
  if (category.startsWith('winningOdds_')) return `winning odds (${category.slice(12)})`;
  return category;
}

// Algumas partidas compartilham o mesmo `customId` (o código curto na URL, ex.: "Uskb") com
// OUTRA partida de uma temporada diferente entre os mesmos times — confirmado com dados reais:
// Bournemouth x Liverpool usa "Uskb" tanto na ida 2025/26 quanto na 2026/27. Pré-carregar
// `targetMatchId` com o id esperado (extraído da própria URL) garante que uma partida errada
// nunca "vença" por ter respondido primeiro.
export function parseExpectedMatchId(url) {
  const match = url.match(/#id:(\d+)/);
  return match ? match[1] : null;
}

// `onEvent`, quando informado, recebe notificações estruturadas de progresso (usadas pelo
// backend web para acompanhamento em tempo real). Puramente aditivo: se omitido, o coletor se
// comporta exatamente como antes.
export function createState(expectedMatchId = null, onEvent = null) {
  return {
    targetMatchId: expectedMatchId,
    captured: new Map(), // category -> JSON bruto
    players: new Map(), // playerId -> dados mesclados do jogador
    // Categorias cuja resposta chegou mas foi descartada por status HTTP fora de 2xx — permite
    // ao caminho de API direta (collector/apiCollector.js) parar de esperar imediatamente em
    // vez de aguardar o timeout inteiro achando que a resposta "ainda não chegou".
    blockedCategories: new Set(),
    warnings: [],
    onEvent: onEvent || (() => {}),
  };
}

function mergePlayerStatistics(state, playerId, data) {
  const existing = state.players.get(playerId) || { playerId };
  state.players.set(playerId, { ...existing, statisticsDetailed: data });
}

function ingestLineups(state, lineups) {
  // ORDEM DO SPREAD IMPORTA: `existing` primeiro, `data` (a captura FRESCA de lineups, com
  // `substitute`/`captain`/`jerseyNumber`/`position`) por cima — nunca o contrário. Como estava
  // (`{...data, ...existing}`), se `mergePlayerStatistics` (endpoint por jogador) já tivesse
  // rodado antes pra este `playerId`, uma SEGUNDA chamada a `ingestLineups` (ex.: o endpoint de
  // lineups sendo recapturado depois de confirmado — comum: `confirmed:false` só com titulares
  // previstos, depois `confirmed:true` com titulares+banco de verdade) faria `existing` (a
  // captura ANTERIOR, potencialmente incompleta) sobrescrever `data` (a nova, completa) inteira
  // — perdendo justamente os campos que só a captura mais recente de lineups tem.
  for (const { playerId, data } of extractPlayersFromLineups(lineups)) {
    const existing = state.players.get(playerId) || {};
    state.players.set(playerId, { ...existing, ...data });
  }
}

export async function handleResponse(state, url, json, status) {
  if (!isRelevantResponse(url, config.network.apiHostPattern)) return;

  const info = classifyUrl(url);
  if (!info) return;

  if (!state.targetMatchId) {
    state.targetMatchId = info.matchId;
    logger.info(`Partida identificada: matchId=${state.targetMatchId}`);
    state.onEvent({ type: 'match-identified', matchId: state.targetMatchId });
  } else if (info.matchId !== state.targetMatchId) {
    // Ignora dados de outras partidas (ex.: widgets de "outros jogos" na mesma página).
    logger.debug(`[matchId=${state.targetMatchId}] Ignorando resposta de outra partida (${info.matchId}): ${url}`);
    return;
  }

  // Um status fora de 2xx com corpo JSON (ex.: 403/429/503 com um payload de erro) passa
  // despercebido se não checarmos isso explicitamente — o corpo é lido normalmente e pareceria
  // uma resposta válida, só que vazia/malformada (ex.: match.json sem homeTeam/awayTeam),
  // escondendo um bloqueio anti-bot atrás de um erro confuso mais adiante em sync/matchSync.js.
  // Descartamos a resposta aqui (sem gravar em state.captured) e deixamos os fallbacks já
  // existentes (nova tentativa via Resilience Engine, ou o caminho por abas) tratarem disso
  // como "esta categoria não foi capturada", igual a qualquer outra falha de captura.
  //
  // 404 é tratado à parte de 403/429/5xx: muitas categorias são OPCIONAIS por partida (nem toda
  // partida tem odds rastreadas, forma pré-jogo, gráfico de momentum, resumo de mídia por país
  // etc.) — a Sofascore responde 404 genuíno pra "isso não existe aqui", não um bloqueio. Tratar
  // isso como "provável bloqueio" (como acontecia antes) alarmava à toa em toda coleta normal,
  // já que praticamente toda partida tem pelo menos uma dessas categorias ausente.
  if (status != null && (status < 200 || status >= 300)) {
    const bodySnippet = JSON.stringify(json).slice(0, 300);
    if (status === 404) {
      logger.debug(`[matchId=${state.targetMatchId}] Não disponível: ${info.category} (HTTP 404 — normal, esta partida não tem esse recurso).`);
    } else {
      const message = `[matchId=${state.targetMatchId}] HTTP ${status} ao buscar ${info.category} (${url}) — provável bloqueio/rate-limit da Sofascore. Corpo: ${bodySnippet}`;
      logger.warn(message);
      state.warnings.push(message);
      state.onEvent({ type: 'warning', message });
    }
    // Mesmo um 404 "normal" entra em `blockedCategories` — o caminho de API direta
    // (apiCollector.js#waitForCapture) usa isso pra parar de esperar na hora em vez de aguardar
    // o timeout inteiro achando que a resposta "ainda não chegou".
    state.blockedCategories.add(info.category);
    return;
  }

  if (info.category === 'unknown') {
    if (!config.network.saveUnknownEndpoints) return;
    logger.warn(`[matchId=${state.targetMatchId}] Endpoint desconhecido descoberto, salvando em misc/: ${info.pathname}`);
    state.onEvent({ type: 'unknown-endpoint', pathname: info.pathname });
    try {
      await saveCategory(state.targetMatchId, 'unknown', json, info.pathname);
    } catch (err) {
      const message = `[matchId=${state.targetMatchId}] Falha ao salvar endpoint desconhecido ${info.pathname}: ${err.message}`;
      state.warnings.push(message);
      logger.error(message);
      state.onEvent({ type: 'warning', message });
    }
    return;
  }

  if (info.category === 'playerStatistics') {
    logger.info(`[matchId=${state.targetMatchId}] Capturado: ${CAPTURED_LABELS.playerStatistics} (jogador ${info.playerId})`);
    mergePlayerStatistics(state, info.playerId, json);
    state.onEvent({ type: 'player-captured', playerId: info.playerId });
    return;
  }

  logger.info(`[matchId=${state.targetMatchId}] Capturado: ${labelFor(info.category)}`);
  state.captured.set(info.category, json);
  state.onEvent({ type: 'captured', category: info.category, label: labelFor(info.category) });

  if (info.category === 'lineups') {
    ingestLineups(state, json);
  }
}

export async function flush(state) {
  // `captured`/`players` expõem os dados brutos em memória (além dos arquivos gravados em
  // disco abaixo) — usado pela camada de sincronização com o Supabase (ver scraper/sync/), que
  // não precisa reler do disco o que a própria coleta acabou de capturar.
  const result = {
    matchId: state.targetMatchId,
    files: [],
    playerCount: 0,
    warnings: state.warnings,
    matchDir: null,
    captured: Object.fromEntries(state.captured),
    players: Array.from(state.players.entries()).map(([playerId, data]) => ({ playerId, ...data })),
  };

  if (!state.targetMatchId) {
    logger.warn('Nenhum dado relevante foi capturado para esta partida.');
    return result;
  }

  for (const [category, json] of state.captured.entries()) {
    try {
      // eslint-disable-next-line no-await-in-loop
      result.files.push(await saveCategory(state.targetMatchId, category, json));
    } catch (err) {
      const message = `Falha ao salvar ${category}: ${err.message}`;
      result.warnings.push(message);
      logger.error(message);
      state.onEvent({ type: 'warning', message });
    }
  }

  if (state.players.size > 0) {
    for (const playerId of state.players.keys()) {
      logger.info(`Salvando jogador ${playerId}...`);
    }
    try {
      const written = await savePlayers(state.targetMatchId, state.players);
      result.files.push(...written);
      result.playerCount = written.length;
    } catch (err) {
      const message = `Falha ao salvar jogadores: ${err.message}`;
      result.warnings.push(message);
      logger.error(message);
      state.onEvent({ type: 'warning', message });
    }
  } else {
    logger.warn('Nenhum jogador foi identificado (endpoint de lineups não foi capturado).');
  }

  const matchJson = state.captured.get('match');
  const seasonFolder = matchJson ? seasonFolderFor(matchJson) : null;

  if (seasonFolder) {
    try {
      result.matchDir = await moveToSeasonFolder(state.targetMatchId, seasonFolder);
      logger.info(`Partida organizada em matches/${seasonFolder}/${state.targetMatchId}/`);
    } catch (err) {
      const message = `Falha ao organizar partida na pasta da temporada (${seasonFolder}): ${err.message}`;
      result.warnings.push(message);
      logger.error(message);
      result.matchDir = matchDir(state.targetMatchId);
      state.onEvent({ type: 'warning', message });
    }
  } else {
    result.matchDir = matchDir(state.targetMatchId);
    logger.debug('Campeonato/temporada não identificados; mantendo em matches/ sem subpasta.');
  }

  return result;
}
