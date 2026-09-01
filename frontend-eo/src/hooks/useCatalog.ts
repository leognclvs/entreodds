import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api } from "@/lib/api";
import type {
  Competition,
  GroupStandingsResponse,
  HeadToHead,
  MatchDetail,
  MatchEvent,
  MatchListItem,
  MatchStatsComparison,
  Player,
  PlayerMatchStatRow,
  PlayerStats,
  Season,
  Team,
  TeamCareerStanding,
  TeamInsight,
  TeamStanding,
  TopScorer,
} from "@/types/catalog";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarTudo<T>(url: string, params: Record<string, unknown> = {}): Promise<T[]> {
  const { data } = await api.get<Pagina<T>>(url, { params });
  return data.results;
}

/** Segue `next` até esgotar a paginação — diferente de `listarTudo` (só a 1ª página, ~25 itens), necessário aqui porque times facilmente passam de 25 no total (só o Brasileirão A+B já são 40). */
async function listarTudoPaginado<T>(url: string): Promise<T[]> {
  let proxima: string | null = url;
  let acumulado: T[] = [];
  while (proxima) {
    const { data }: { data: Pagina<T> } = await api.get<Pagina<T>>(proxima);
    acumulado = acumulado.concat(data.results);
    proxima = data.next;
  }
  return acumulado;
}

/** Lista completa de times — usada só para montar o mapa nome→logo (`useTeamLogoMap`); nenhuma tela lista "todos os times do site" soltos. */
export function useTeams() {
  return useQuery({
    queryKey: ["teams"],
    queryFn: () => listarTudoPaginado<Team>("/catalog/teams/"),
    staleTime: 5 * 60_000,
  });
}

/**
 * `Team.name` → `Team.logo`, para os MUITOS lugares do site que só têm o
 * NOME do time em mãos (`Match.home_team_name`, `TeamStanding.team_name`
 * — texto congelado no momento da coleta, sem FK garantida) e precisam
 * mostrar o escudo mesmo assim, via `<TeamLogo logoUrl={mapa.get(nome)} />`.
 */
export function useTeamLogoMap() {
  const { data: teams } = useTeams();
  return useMemo(() => new Map((teams ?? []).map((t) => [t.name, t.logo])), [teams]);
}

export function useCompetitions() {
  return useQuery({
    queryKey: ["competitions"],
    queryFn: () => listarTudo<Competition>("/catalog/competitions/"),
  });
}

export function useCompetition(id: string | undefined) {
  return useQuery({
    queryKey: ["competition", id],
    queryFn: async () => (await api.get<Competition>(`/catalog/competitions/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useCompetitionSeasons(competitionId: string | undefined) {
  return useQuery({
    queryKey: ["seasons", competitionId],
    queryFn: () => listarTudo<Season>("/catalog/seasons/", { competition: competitionId }),
    enabled: Boolean(competitionId),
  });
}

export function useStandings(competitionId: string | undefined, seasonId: string | undefined) {
  return useQuery({
    queryKey: ["standings", competitionId, seasonId],
    queryFn: async () =>
      (await api.get<TeamStanding[]>(`/catalog/competitions/${competitionId}/standings/`, { params: { season: seasonId } })).data,
    enabled: Boolean(competitionId && seasonId),
  });
}

export function useGroupStandings(competitionId: string | undefined, seasonId: string | undefined) {
  return useQuery({
    queryKey: ["group-standings", competitionId, seasonId],
    queryFn: async () =>
      (await api.get<GroupStandingsResponse>(`/catalog/competitions/${competitionId}/group-standings/`, { params: { season: seasonId } })).data,
    enabled: Boolean(competitionId && seasonId),
  });
}

export function useTopScorers(competitionId: string | undefined, seasonId: string | undefined) {
  return useQuery({
    queryKey: ["top-scorers", competitionId, seasonId],
    queryFn: async () =>
      (await api.get<TopScorer[]>(`/catalog/competitions/${competitionId}/top-scorers/`, { params: { season: seasonId } })).data,
    enabled: Boolean(competitionId && seasonId),
  });
}

export function useCompetitionMatches(competitionId: string | undefined, seasonId: string | undefined) {
  return useQuery({
    queryKey: ["competition-matches", competitionId, seasonId],
    // `listarTudoPaginado` (segue `next`), não `listarTudo` (só a 1ª página, ~25 itens): uma
    // temporada inteira facilmente passa de 25 partidas, e `Match` é ordenado por `-date` (mais
    // recente/futura primeiro) — rodadas mais ANTIGAS (as primeiras a terminar) são justamente
    // as que ficariam de fora, escondendo partidas já encerradas da aba "Partidas" mesmo com a
    // Classificação (endpoint dedicado, sem paginação) mostrando tudo certo.
    queryFn: () => listarTudoPaginado<MatchListItem>(`/catalog/matches/?competition=${competitionId}&season=${seasonId}`),
    enabled: Boolean(competitionId && seasonId),
  });
}

export function useTeam(id: string | undefined) {
  return useQuery({
    queryKey: ["team", id],
    queryFn: async () => (await api.get<Team>(`/catalog/teams/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useTeamCareerStandings(teamId: string | undefined) {
  return useQuery({
    queryKey: ["team-career-standings", teamId],
    queryFn: async () => (await api.get<TeamCareerStanding[]>(`/catalog/teams/${teamId}/career-standings/`)).data,
    enabled: Boolean(teamId),
  });
}

export function useTeamInsight(teamId: string | undefined, competitionId?: string) {
  return useQuery({
    queryKey: ["team-insight", teamId, competitionId],
    queryFn: async () =>
      (await api.get<TeamInsight>(`/catalog/teams/${teamId}/insight/`, { params: { competition: competitionId } })).data,
    enabled: Boolean(teamId),
    retry: false, // 404 é uma resposta válida (time sem partidas suficientes) — não faz sentido tentar de novo
  });
}

export function useTeamSquad(teamId: string | undefined) {
  return useQuery({
    queryKey: ["team-squad", teamId],
    // Um elenco completo (titulares + reservas de todas as posições) facilmente passa de 25
    // jogadores — `listarTudoPaginado`, não `listarTudo`, senão o fim do elenco some da tela.
    queryFn: () => listarTudoPaginado<Player>(`/catalog/players/?team=${teamId}`),
    enabled: Boolean(teamId),
  });
}

export function useTeamMatches(teamId: string | undefined) {
  return useQuery({
    queryKey: ["team-matches", teamId],
    queryFn: async () => {
      // Uma temporada de liga sozinha já são ~38 partidas (mandante+visitante somados) — bem
      // acima do limite de uma página (`listarTudoPaginado`, segue `next`).
      const [comoMandante, comoVisitante] = await Promise.all([
        listarTudoPaginado<MatchListItem>(`/catalog/matches/?home_team=${teamId}`),
        listarTudoPaginado<MatchListItem>(`/catalog/matches/?away_team=${teamId}`),
      ]);
      return [...comoMandante, ...comoVisitante].sort((a, b) => b.date.localeCompare(a.date));
    },
    enabled: Boolean(teamId),
  });
}

export function usePlayer(id: string | undefined) {
  return useQuery({
    queryKey: ["player", id],
    queryFn: async () => (await api.get<Player>(`/catalog/players/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function usePlayerStats(id: string | undefined) {
  return useQuery({
    queryKey: ["player-stats", id],
    queryFn: async () => (await api.get<PlayerStats>(`/catalog/players/${id}/stats/`)).data,
    enabled: Boolean(id),
  });
}

export function useMatch(id: string | undefined) {
  return useQuery({
    queryKey: ["match", id],
    queryFn: async () => (await api.get<MatchDetail>(`/catalog/matches/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useMatchStats(id: string | undefined) {
  return useQuery({
    queryKey: ["match-stats", id],
    queryFn: async () => (await api.get<MatchStatsComparison>(`/catalog/matches/${id}/stats/`)).data,
    enabled: Boolean(id),
    retry: false, // 404 é válido: partida ainda sem placar/estatísticas coletadas
  });
}

export function useMatchHeadToHead(id: string | undefined) {
  return useQuery({
    queryKey: ["match-head-to-head", id],
    queryFn: async () => (await api.get<HeadToHead>(`/catalog/matches/${id}/head-to-head/`)).data,
    enabled: Boolean(id),
  });
}

export function useMatchEvents(id: string | undefined) {
  return useQuery({
    queryKey: ["match-events", id],
    queryFn: () => listarTudoPaginado<MatchEvent>(`/catalog/match-events/?match=${id}`),
    enabled: Boolean(id),
  });
}

export function useMatchLineups(id: string | undefined) {
  return useQuery({
    queryKey: ["match-lineups", id],
    // Escalação completa (titulares + banco dos dois times) passa de 25 tranquilamente — já
    // vimos partida real com 46 linhas aqui. `listarTudoPaginado` (segue `next`), não
    // `listarTudo` (só a 1ª página) — senão a tela de "Escalação" mostra só uma fração do time.
    queryFn: () => listarTudoPaginado<PlayerMatchStatRow>(`/catalog/player-match-stats/?match=${id}`),
    enabled: Boolean(id),
  });
}
