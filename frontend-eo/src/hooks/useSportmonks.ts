/**
 * Hooks da tela de Estatísticas na versão SportMonks: classificação,
 * partidas, artilheiros (e odds / detalhe de partida / time / jogador) vêm
 * do backend `apps.sportmonks`, que serve de um cache com TTL. O backend já
 * devolve os dados NO FORMATO que os componentes existentes (`StandingsTable`,
 * `MatchesByRound`, `ScorersTable`) consomem — ver `apps/sportmonks/transform.py`.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";

import { api } from "@/lib/api";
import type {
  HeadToHead,
  MatchDetail,
  MatchEvent,
  MatchListItem,
  MatchStatsComparison,
  Player,
  PlayerMatchStatRow,
  PlayerStats,
  Team,
  TeamCareerStanding,
  TeamStanding,
  TopScorer,
} from "@/types/catalog";
import type { MatchPrediction } from "@/types/predictions";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Uma liga+temporada rastreada na SportMonks (espelha `TrackedLeagueSerializer`). */
export interface SmLeague {
  id: string;
  sm_league_id: number;
  sm_season_id: number;
  season_label: string;
  name: string;
  country: string;
  logo: string;
  slug: string;
  is_active: boolean;
  sort_order: number;
  created_at: string;
}

/** Resposta dos endpoints de leitura: dado transformado + metadados do cache. */
export interface Cacheado<T> {
  data: T;
  fetched_at: string | null;
  stale: boolean;
}

async function listarTudoPaginado<T>(url: string): Promise<T[]> {
  let proxima: string | null = url;
  let acc: T[] = [];
  while (proxima) {
    const { data }: { data: Pagina<T> } = await api.get<Pagina<T>>(proxima);
    acc = acc.concat(data.results);
    proxima = data.next;
  }
  return acc;
}

// ─── Leitura pública (tela de Estatísticas) ────────────────────────────────

export function useSmLeagues() {
  return useQuery({
    queryKey: ["sportmonks", "leagues"],
    queryFn: () => listarTudoPaginado<SmLeague>("/sportmonks/leagues/"),
    staleTime: 5 * 60_000,
  });
}

export function useSmLeague(slug: string | undefined) {
  const { data: ligas } = useSmLeagues();
  return ligas?.find((l) => l.slug === slug);
}

/** Todas as `SmLeague` (temporadas) do mesmo campeonato que `slug`, da mais recente pra mais antiga. */
export function useSmSeasonsDoCampeonato(slug: string | undefined) {
  const { data: ligas } = useSmLeagues();
  const atual = ligas?.find((l) => l.slug === slug);
  if (!atual) return undefined;
  return ligas!
    .filter((l) => l.sm_league_id === atual.sm_league_id)
    .sort((a, b) => b.sm_season_id - a.sm_season_id);
}

/** Um campeonato agregando todas as suas temporadas rastreadas — a temporada mais recente primeiro. */
export interface SmCompetition {
  sm_league_id: number;
  name: string;
  country: string;
  logo: string;
  seasons: SmLeague[];
}

/**
 * Agrupa `useSmLeagues()` por `sm_league_id` — um campeonato pode ter várias
 * temporadas rastreadas (ex.: Premier League 2025/2026 e 2026/2027), e boa
 * parte da UI (sidebar da tela de Estatísticas, seletor de jogo da Central
 * de Análises) quer UM item por campeonato, não um por temporada.
 */
export function useSmCompetitions() {
  const query = useSmLeagues();
  const competicoes = useMemo<SmCompetition[] | undefined>(() => {
    if (!query.data) return undefined;
    const porLiga = new Map<number, SmLeague[]>();
    for (const lg of query.data) {
      if (!porLiga.has(lg.sm_league_id)) porLiga.set(lg.sm_league_id, []);
      porLiga.get(lg.sm_league_id)!.push(lg);
    }
    return Array.from(porLiga.values()).map((temporadas) => {
      const ordenadas = [...temporadas].sort((a, b) => b.sm_season_id - a.sm_season_id);
      const atual = ordenadas[0];
      return {
        sm_league_id: atual.sm_league_id,
        name: atual.name,
        country: atual.country,
        logo: atual.logo,
        seasons: ordenadas,
      };
    });
  }, [query.data]);
  return { ...query, data: competicoes };
}

export function useSmStandings(slug: string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "standings", slug],
    queryFn: async () =>
      (await api.get<Cacheado<TeamStanding[]>>(`/sportmonks/leagues/${slug}/standings/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

export function useSmFixtures(slug: string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "fixtures", slug],
    queryFn: async () =>
      (await api.get<Cacheado<MatchListItem[]>>(`/sportmonks/leagues/${slug}/fixtures/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

export function useSmTopScorers(slug: string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "topscorers", slug],
    queryFn: async () =>
      (await api.get<Cacheado<TopScorer[]>>(`/sportmonks/leagues/${slug}/top-scorers/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

// ─── Dados "extra" (odds pré-jogo, detalhe de partida, time, jogador) ──────
// Payloads soltos da SportMonks (limpos), pra telas que ainda serão ligadas.

export interface SmOddsSelection {
  label: string | null;
  value: string | null;
  probability: string | null;
  handicap: string | null;
  total: string | null;
  updated_at: string | null;
  suspended: boolean;
}
export interface SmOddsMarket {
  id: number;
  name: string;
  bookmakers: { id: number; name: string; selections: SmOddsSelection[] }[];
}

export function useSmFixtureOdds(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "odds", fixtureId],
    queryFn: async () =>
      (await api.get<Cacheado<{ markets: SmOddsMarket[] }>>(`/sportmonks/fixtures/${fixtureId}/odds/`)).data,
    enabled: Boolean(fixtureId),
    staleTime: 2 * 60_000,
  });
}

/** Bundle de UMA partida — header + comparação de stats + escalação + eventos, tudo de uma chamada. */
export interface SmMatchBundle {
  match: MatchDetail | null;
  stats: MatchStatsComparison | null;
  lineups: PlayerMatchStatRow[];
  events: MatchEvent[];
}

export function useSmFixtureDetail(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "fixture", fixtureId],
    queryFn: async () =>
      (await api.get<Cacheado<SmMatchBundle>>(`/sportmonks/fixtures/${fixtureId}/`)).data,
    enabled: Boolean(fixtureId),
  });
}

export function useSmFixtureH2H(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "h2h", fixtureId],
    queryFn: async () =>
      (await api.get<Cacheado<HeadToHead>>(`/sportmonks/fixtures/${fixtureId}/head-to-head/`)).data,
    enabled: Boolean(fixtureId),
  });
}

/** Previsões da SportMonks já no formato `MatchPrediction` (mesmo painel do motor próprio). 404 = sem previsões. */
export function useSmFixturePredictions(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "predictions", fixtureId],
    queryFn: async () =>
      (await api.get<Cacheado<MatchPrediction>>(`/sportmonks/fixtures/${fixtureId}/predictions/`)).data,
    enabled: Boolean(fixtureId),
    retry: false,
  });
}

/** Bundle de um time — header + partidas (recentes + próximas) + elenco + números por competição/temporada. */
export interface SmTeamBundle {
  team: Team | null;
  matches: MatchListItem[];
  squad: Player[];
  season_stats: TeamCareerStanding[];
}

export function useSmTeam(teamId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "team", teamId],
    queryFn: async () =>
      (await api.get<Cacheado<SmTeamBundle>>(`/sportmonks/teams/${teamId}/`)).data,
    enabled: Boolean(teamId),
  });
}

/** Bundle de um jogador — header + estatísticas por temporada (`partidas_recentes` vem vazio). */
export interface SmPlayerBundle {
  player: Player | null;
  stats: PlayerStats | null;
}

export function useSmPlayer(playerId: number | string | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "player", playerId],
    queryFn: async () =>
      (await api.get<Cacheado<SmPlayerBundle>>(`/sportmonks/players/${playerId}/`)).data,
    enabled: Boolean(playerId),
  });
}

// ─── Admin (gerenciar ligas rastreadas) ───────────────────────────────────

export interface SmRate {
  remaining?: number;
  resets_in_seconds?: number;
  requested_entity?: string;
  seen_at?: string;
}

export interface SmStatus {
  rate: SmRate;
  leagues: {
    slug: string;
    name: string;
    caches: Record<"standings" | "fixtures" | "topscorers", string | null>;
  }[];
}

/** Metadados de uma liga da SportMonks + suas temporadas (pro formulário de cadastro). */
export interface SmLeagueMeta {
  name: string;
  country: string;
  logo: string;
  seasons: { id: number; name: string; finished: boolean; is_current: boolean }[];
}

export function useAdminSmLeagues() {
  return useQuery({
    queryKey: ["sportmonks", "admin", "leagues"],
    queryFn: () => listarTudoPaginado<SmLeague>("/sportmonks/leagues/"),
  });
}

export function useSmStatus() {
  return useQuery({
    queryKey: ["sportmonks", "admin", "status"],
    queryFn: async () => (await api.get<SmStatus>("/sportmonks/leagues/status/")).data,
    staleTime: 30_000,
  });
}

/** Busca temporadas de uma liga sob demanda (id digitado no formulário). */
export function useSmLeagueSeasons(leagueId: number | undefined) {
  return useQuery({
    queryKey: ["sportmonks", "league-seasons", leagueId],
    queryFn: async () =>
      (await api.get<SmLeagueMeta>("/sportmonks/leagues/league-seasons/", { params: { league_id: leagueId } })).data,
    enabled: Boolean(leagueId),
    retry: false,
  });
}

export interface SmLeagueInput {
  sm_league_id: number;
  sm_season_id: number;
  slug?: string;
  is_active?: boolean;
  sort_order?: number;
}

export function useCreateSmLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: SmLeagueInput) =>
      (await api.post<SmLeague>("/sportmonks/leagues/", input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sportmonks"] }),
  });
}

export function useUpdateSmLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ slug, input }: { slug: string; input: Partial<SmLeagueInput> }) =>
      (await api.patch<SmLeague>(`/sportmonks/leagues/${slug}/`, input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sportmonks"] }),
  });
}

export function useDeleteSmLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) => {
      await api.delete(`/sportmonks/leagues/${slug}/`);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sportmonks"] }),
  });
}

/** Força a re-busca (ignora o TTL) dos 3 endpoints da liga. */
export function useRefreshSmLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) =>
      (await api.post<{ result: Record<string, string>; rate: SmRate }>(
        `/sportmonks/leagues/${slug}/refresh/`,
      )).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sportmonks"] }),
  });
}
