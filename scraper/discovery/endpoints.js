/**
 * Único lugar do módulo que conhece os caminhos da API pública do Sofascore usados para
 * descoberta. Se o Sofascore renomear ou reestruturar algum desses endpoints no futuro, o
 * ajuste necessário é (quase sempre) só aqui — nenhum serviço (`tournamentService`,
 * `seasonService`, `roundsService`, `matchesService`) constrói caminhos por conta própria, eles
 * sempre pedem uma função deste arquivo.
 *
 * Todos os caminhos são acessados pelo `DiscoverySession` navegando o navegador real até eles
 * (ver `browserSession.js#fetchApiJson`) — nunca por uma chamada HTTP manual fora do navegador.
 *
 * NÃO existe (de propósito) nenhum endpoint de busca (`/api/v1/search/*`) aqui — a busca de
 * campeonatos por nome é feita 100% via navegação real na caixa de pesquisa do site (ver
 * browserSearch.js), nunca navegando direto para a API de busca (que costuma responder HTTP 403
 * em IPs de datacenter, ex.: Railway). `tournamentById` abaixo NÃO é um endpoint de busca — é
 * uma consulta direta por um id já conhecido (usado só quando o campeonato já foi descoberto e
 * está em cache, ver tournamentCache.js, ou quando o usuário informa o id explicitamente).
 */
export const endpoints = {
  tournamentById: (tournamentId) => `/api/v1/unique-tournament/${tournamentId}`,
  seasons: (tournamentId) => `/api/v1/unique-tournament/${tournamentId}/seasons`,
  rounds: (tournamentId, seasonId) =>
    `/api/v1/unique-tournament/${tournamentId}/season/${seasonId}/rounds`,
  eventsByRound: (tournamentId, seasonId, round) =>
    `/api/v1/unique-tournament/${tournamentId}/season/${seasonId}/events/round/${round}`,
  eventsPage: (tournamentId, seasonId, direction, page) =>
    `/api/v1/unique-tournament/${tournamentId}/season/${seasonId}/events/${direction}/${page}`,
};
