/**
 * Hierarquia de erros do Discovery Engine. Ter classes dedicadas (em vez de `Error` genérico)
 * permite que o chamador (ou o próprio engine, no relatório final) diferencie o que falhou —
 * ex.: "campeonato não encontrado" deve interromper tudo, enquanto "rodada 14 falhou" não deve.
 */

export class DiscoveryError extends Error {
  constructor(message, details = {}) {
    super(message);
    this.name = this.constructor.name;
    this.details = details;
  }
}

/** Nenhum campeonato encontrado para o termo de busca informado. */
export class TournamentNotFoundError extends DiscoveryError {}

/** O termo de busca casou com mais de um campeonato e não foi possível decidir sozinho. */
export class AmbiguousTournamentError extends DiscoveryError {}

/** Campeonato localizado, mas a temporada informada não existe entre as disponíveis. */
export class SeasonNotFoundError extends DiscoveryError {}

/** Falha ao obter as rodadas de uma temporada (após esgotar as tentativas configuradas). */
export class RoundsDiscoveryError extends DiscoveryError {}

/** Falha ao obter as partidas de uma rodada específica (após esgotar as tentativas). */
export class MatchesDiscoveryError extends DiscoveryError {}

/** Entrada do usuário ou dado descoberto não passou na validação de formato/consistência. */
export class ValidationError extends DiscoveryError {}

/** Uma resposta de rede esperada não apareceu na captura dentro do tempo configurado. */
export class ResponseTimeoutError extends DiscoveryError {}

/**
 * A Sofascore respondeu com um status HTTP fora da faixa 2xx (ex.: 403/429/503) — sinal forte
 * de bloqueio/rate-limit anti-bot, especialmente comum em IPs de datacenter (ex.: Railway) em
 * vez de uma rede residencial/local. `details.status` e `details.bodySnippet` ajudam a
 * diagnosticar sem precisar de acesso ao disco/console do host.
 */
export class BlockedResponseError extends DiscoveryError {}

/**
 * A caixa de busca do site não apareceu na página dentro do tempo esperado — diferente de
 * `BlockedResponseError` (que sabe o status HTTP porque veio de uma resposta JSON capturada por
 * CDP), aqui só temos o DOM renderizado para diagnosticar, então `details` traz o que der pra
 * observar (título da página, URL final após redirects, se algum indício de desafio anti-bot foi
 * encontrado no HTML) para o erro nunca ser só "timeout" sem contexto — ver
 * browserSearch.js#diagnosePageState.
 */
export class SearchBoxNotFoundError extends DiscoveryError {}
