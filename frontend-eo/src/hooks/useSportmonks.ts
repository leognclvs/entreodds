/**
 * Hooks da tela de Estatísticas na versão api-football: classificação,
 * partidas e artilheiros vêm do backend `apps.apifootball` (que serve de um
 * cache com TTL — plano free = 100 req/dia), não mais do catálogo editável
 * (`apps.catalog`). O backend já devolve os dados NO FORMATO que os
 * componentes existentes (`StandingsTable`, `MatchesByRound`, `ScorersTable`)
 * consomem — ver `apps/apifootball/transform.py`.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { MatchListItem, TeamStanding, TopScorer } from "@/types/catalog";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Uma liga+temporada rastreada na api-football (espelha `TrackedLeagueSerializer`). */
export interface ApiLeague {
  id: string;
  api_league_id: number;
  season: number;
  name: string;
  country: string;
  logo: string;
  slug: string;
  is_active: boolean;
  sort_order: number;
  created_at: string;
}

/** Resposta dos endpoints de leitura: dado transformado + metadados do cache. */
interface Cacheado<T> {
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

/** Ligas ativas, para a barra lateral. */
export function useApiLeagues() {
  return useQuery({
    queryKey: ["apifootball", "leagues"],
    queryFn: () => listarTudoPaginado<ApiLeague>("/apifootball/leagues/"),
    staleTime: 5 * 60_000,
  });
}

export function useApiLeague(slug: string | undefined) {
  const { data: ligas } = useApiLeagues();
  return ligas?.find((l) => l.slug === slug);
}

export function useApiStandings(slug: string | undefined) {
  return useQuery({
    queryKey: ["apifootball", "standings", slug],
    queryFn: async () =>
      (await api.get<Cacheado<TeamStanding[]>>(`/apifootball/leagues/${slug}/standings/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

export function useApiFixtures(slug: string | undefined) {
  return useQuery({
    queryKey: ["apifootball", "fixtures", slug],
    queryFn: async () =>
      (await api.get<Cacheado<MatchListItem[]>>(`/apifootball/leagues/${slug}/fixtures/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

export function useApiTopScorers(slug: string | undefined) {
  return useQuery({
    queryKey: ["apifootball", "topscorers", slug],
    queryFn: async () =>
      (await api.get<Cacheado<TopScorer[]>>(`/apifootball/leagues/${slug}/top-scorers/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

// ─── Admin (gerenciar ligas rastreadas) ───────────────────────────────────

export interface ApiFootballStatus {
  account: {
    plan?: string;
    active?: boolean;
    requests_today?: number;
    requests_limit?: number;
    error?: string;
  };
  leagues: {
    slug: string;
    name: string;
    caches: Record<"standings" | "fixtures" | "topscorers", string | null>;
  }[];
}

/** Lista TODAS as ligas (inclui inativas) — só staff. */
export function useAdminApiLeagues() {
  return useQuery({
    queryKey: ["apifootball", "admin", "leagues"],
    queryFn: () => listarTudoPaginado<ApiLeague>("/apifootball/leagues/"),
  });
}

export function useApiFootballStatus() {
  return useQuery({
    queryKey: ["apifootball", "admin", "status"],
    queryFn: async () => (await api.get<ApiFootballStatus>("/apifootball/leagues/status/")).data,
    staleTime: 30_000,
  });
}

export interface ApiLeagueInput {
  api_league_id: number;
  season: number;
  slug?: string;
  is_active?: boolean;
  sort_order?: number;
}

export function useCreateApiLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: ApiLeagueInput) =>
      (await api.post<ApiLeague>("/apifootball/leagues/", input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["apifootball"] }),
  });
}

export function useUpdateApiLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ slug, input }: { slug: string; input: Partial<ApiLeagueInput> }) =>
      (await api.patch<ApiLeague>(`/apifootball/leagues/${slug}/`, input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["apifootball"] }),
  });
}

export function useDeleteApiLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) => {
      await api.delete(`/apifootball/leagues/${slug}/`);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["apifootball"] }),
  });
}

/** Força a re-busca (ignora o TTL) dos 3 endpoints da liga — gasta ~3 requisições da cota. */
export function useRefreshApiLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) =>
      (await api.post<{ result: Record<string, string>; status: ApiFootballStatus["account"] }>(
        `/apifootball/leagues/${slug}/refresh/`,
      )).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["apifootball"] }),
  });
}
