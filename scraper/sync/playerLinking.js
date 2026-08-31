// Linka player_id em linhas de eventos/estatísticas construídas pelos parsers puros (importers.js)
// — eles só sabem o NOME do jogador (não têm acesso ao banco pra resolver o id de verdade, mesmo
// motivo documentado em resolveOrCreateTeam/matchSync.js). Sempre namesMatch (nunca fuzzy livre),
// escopado pelo time da linha; só cai pro fallback sem escopo de time se isso não achar nada —
// nunca linka errado silenciosamente, só deixa null quando genuinamente não sabe.
//
// Módulo próprio (em vez de ficar só dentro de matchSync.js) porque backfill_player_ids.js
// reaproveita a MESMA função pra corrigir retroativamente linhas já gravadas antes dessa lógica
// existir — nunca duplica a regra de matching em dois lugares.
import { namesMatch } from './importers.js';

export function resolvePlayerId(allPlayers, playerName, teamId) {
  if (!playerName) return null;
  const sameTeam = teamId ? allPlayers.filter((p) => p.team_id === teamId) : [];
  const match = sameTeam.find((p) => namesMatch(p.name, playerName)) ?? allPlayers.find((p) => namesMatch(p.name, playerName));
  return match ? match.id : null;
}
