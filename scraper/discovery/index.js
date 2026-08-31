/**
 * Ponto de entrada público do Match Discovery Engine.
 *
 * Uso básico:
 *
 *   import discovery from './discovery/index.js';
 *   const { tournament, season, matches, queue } = await discovery.discoverTournament(
 *     'Premier League',
 *     '2025/2026',
 *   );
 *
 * Ver README.md para a documentação completa (arquitetura, configuração, integração com o
 * coletor principal e pontos de extensão).
 */
import discovery, { DiscoveryEngine } from './discoveryEngine.js';

export { DiscoveryEngine };
// Exportada para permitir reuso de sessão/aba em descobertas em lote (ver
// server/discoveryService.js#runDiscoveryBatch e discoveryEngine.js#discoverTournament,
// parâmetro `options.session`) — sem isso, cada campeonato do lote abriria seu próprio Chromium.
export { DiscoverySession } from './browserSession.js';
export { searchTournaments, searchTournamentsByCountry } from './tournamentService.js';
export { listSeasons } from './seasonService.js';
export { QUEUE_STATES } from './queueBuilder.js';
export { loadQueue } from './queueStore.js';
export { mergeUrlsIntoFile, urlsFileName, urlsFilePathFor } from './urlExport.js';
export * as discoveryErrors from './errors.js';
export default discovery;
