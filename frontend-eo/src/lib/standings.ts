import type { Competition, FormatConfig, MatchListItem, Season } from "@/types/catalog";

/**
 * Classificação simples calculada NO CLIENTE, a partir da lista crua de
 * partidas — réplica de `aggregateStandingsFromMatches`/`aggregateStandings`
 * (base) do projeto original. Usada só pelo Simulador e pela Timeline, que
 * precisam recalcular a tabela a cada interação do usuário (placar
 * hipotético, corte por rodada) sem ida ao servidor — por isso é
 * deliberadamente mais simples que `apps.catalog.standings.aggregate_standings`
 * (sem xG/posse/desempate por confronto direto): o original também usava
 * essa versão enxuta para estas duas telas especificamente, e não a mais
 * completa usada na Classificação principal.
 */
export interface BasicTeamStanding {
  team: string;
  teamId: string | null;
  played: number;
  wins: number;
  draws: number;
  losses: number;
  goalsFor: number;
  goalsAgainst: number;
  goalDiff: number;
  points: number;
}

function linhaVazia(team: string, teamId: string | null): BasicTeamStanding {
  return { team, teamId, played: 0, wins: 0, draws: 0, losses: 0, goalsFor: 0, goalsAgainst: 0, goalDiff: 0, points: 0 };
}

/** Só considera partidas com `status === "finished"` — mesmo critério do original (placar simulado deve chegar já marcado como `finished` pelo chamador, ver `CompetitionSimulator`). */
export function aggregateStandingsFromMatches(matches: MatchListItem[]): BasicTeamStanding[] {
  const tabela = new Map<string, BasicTeamStanding>();
  const linha = (team: string, teamId: string | null) => {
    if (!tabela.has(team)) tabela.set(team, linhaVazia(team, teamId));
    return tabela.get(team)!;
  };

  for (const m of matches) {
    if (m.status !== "finished") continue;
    const casa = linha(m.home_team_name, m.home_team);
    const fora = linha(m.away_team_name, m.away_team);

    casa.played++;
    fora.played++;
    casa.goalsFor += m.home_score;
    casa.goalsAgainst += m.away_score;
    fora.goalsFor += m.away_score;
    fora.goalsAgainst += m.home_score;

    if (m.home_score > m.away_score) {
      casa.wins++;
      casa.points += 3;
      fora.losses++;
    } else if (m.home_score < m.away_score) {
      fora.wins++;
      fora.points += 3;
      casa.losses++;
    } else {
      casa.draws++;
      fora.draws++;
      casa.points++;
      fora.points++;
    }
  }

  return [...tabela.values()]
    .map((t) => ({ ...t, goalDiff: t.goalsFor - t.goalsAgainst }))
    .sort((a, b) => b.points - a.points || b.goalDiff - a.goalDiff || b.goalsFor - a.goalsFor || a.team.localeCompare(b.team));
}

/** Mescla `format_config` da competição com o da temporada selecionada (a temporada tem prioridade campo a campo) — mesma regra de `entityService.ts#getEffectiveFormatConfig` do original. */
export function effectiveFormatConfig(competition: Competition | undefined, season: Season | undefined): FormatConfig {
  return { ...(competition?.format_config ?? {}), ...(season?.format_config ?? {}) };
}
