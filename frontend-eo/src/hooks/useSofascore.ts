/**
 * Hooks da tela de Estatísticas na versão Sofascore: classificação, partidas,
 * detalhe de partida/time/jogador vêm do backend `apps.sofascore`, que serve
 * de um cache com TTL (a API do Sofascore não é oficial — ver
 * `apps/sofascore/client.py`). O backend já devolve os dados NO FORMATO que
 * os componentes existentes (`StandingsTable`, `MatchesByRound`...) consomem
 * — ver `apps/sofascore/transform.py`.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";

import { FAMILIAS, importancia } from "@/lib/competitionOrder";
import { api } from "@/lib/api";
import type { Bracket,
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

/** Uma liga+temporada rastreada no Sofascore (espelha `TrackedLeagueSerializer`). */
export interface SofaLeague {
  competition_format?: "liga" | "copa" | "misto" | null;
  /** O backend tem projeção de formato misto (grupos + mata-mata) para este campeonato. */
  mixed_projection?: boolean;
  id: string;
  tournament_id: number;
  season_id: number;
  season_label: string;
  name: string;
  country: string;
  logo: string;
  slug: string;
  is_active: boolean;
  sort_order: number;
  created_at: string;
  source_url: string;
  sync_enabled: boolean;
  sync_interval_minutes: number;
  next_sync_at: string | null;
}

/** Resposta dos endpoints de leitura: dado transformado + metadados do cache. */
export interface Cacheado<T> {
  resources?: Record<string, { available: boolean; fetched_at: string | null; error?: string }>;
  data: T;
  fetched_at: string | null;
  stale: boolean;
}

export interface SeasonProbabilities {
  sample_games_min?: number;
  sample_games_max?: number;
  season_games_per_team?: number;
  available: boolean;
  supported?: boolean;
  reason?: string;
  columns?: { id: string; label: string; positions: number[]; color: string | null; kind: string }[];
  teams?: { team_id: string; games_remaining?: number; points_current?: number; points_remaining?: number; points_maximum?: number; probabilities: Record<string, number>; certainties?: Record<string, { value: 0 | 1; best_position: number; worst_position: number; reason: string }> }[];
  simulations?: number;
  remaining_matches?: number;
  live_matches?: number;
  live_updated_at?: string | null;
  fetched_at?: string | null;
  generated_at?: string;
  stale?: boolean;
  notes?: string[];
  regulation_url?: string | null;
}

export interface MixedProjection extends SeasonProbabilities {
  mixed?: boolean;
  groups?: Record<string, string | null>;
  team_names?: Record<string, string>;
  rounds?: { id: string; name: string; ties: string[] }[];
  ties?: Record<string, { first: string; second: string; probability: number; advance_first: number }[]>;
  /** Confrontos já iniciados: probabilidade que o modelo daria antes do primeiro jogo, só com o que se sabia até então. */
  tie_results?: Record<string, { first: string; second: string; winner: string | null; original_first: number; original_second: number; games_before: number }>;
}

export function useMixedProjection(slug: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["sofascore", "mixed-projection", slug],
    queryFn: async () => (await api.get<MixedProjection>(`/sofascore/leagues/${slug}/season-probabilities/`)).data,
    enabled: Boolean(slug && enabled),
    staleTime: 30_000,
    retry: false,
  });
}

export function useSeasonProbabilities(slug: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ["sofascore", "season-probabilities", slug],
    queryFn: async () => (await api.get<SeasonProbabilities>(`/sofascore/leagues/${slug}/season-probabilities/`)).data,
    enabled: Boolean(slug && enabled),
    staleTime: 2_000,
    refetchInterval: enabled ? 5_000 : false,
    refetchIntervalInBackground: false,
    retry: false,
  });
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

export function useSofaLeagues() {
  return useQuery({
    queryKey: ["sofascore", "leagues"],
    queryFn: () => listarTudoPaginado<SofaLeague>("/sofascore/leagues/"),
    staleTime: 5 * 60_000,
  });
}

export function useSofaLeague(slug: string | undefined) {
  const { data: ligas } = useSofaLeagues();
  return ligas?.find((l) => l.slug === slug);
}

/** Todas as `SofaLeague` (temporadas) do mesmo campeonato que `slug`, da mais recente pra mais antiga. */
export function useSofaSeasonsDoCampeonato(slug: string | undefined) {
  const { data: ligas } = useSofaLeagues();
  const atual = ligas?.find((l) => l.slug === slug);
  if (!atual) return undefined;
  return ligas!
    .filter((l) => l.tournament_id === atual.tournament_id)
    .sort((a, b) => b.season_id - a.season_id);
}

/** Um campeonato agregando todas as suas temporadas rastreadas — a temporada mais recente primeiro. */
export interface SofaCompetition {
  tournament_id: number;
  name: string;
  country: string;
  logo: string;
  seasons: SofaLeague[];
  /** Todos os slugs do item (em uma família de gironi, os de todos os gironi). */
  slugs: string[];
  /** Só em famílias (Serie C/D): os torneios-membros com o rótulo de cada um. */
  membros?: (SofaCompetition & { rotulo: string })[];
}

/**
 * Agrupa `useSofaLeagues()` por `tournament_id` — um campeonato pode ter
 * várias temporadas rastreadas, e boa parte da UI (sidebar da tela de
 * Estatísticas) quer UM item por campeonato, não um por temporada.
 */
export function useSofaCompetitions() {
  const query = useSofaLeagues();
  const competicoes = useMemo<SofaCompetition[] | undefined>(() => {
    if (!query.data) return undefined;
    const porTorneio = new Map<number, SofaLeague[]>();
    for (const lg of query.data) {
      if (!porTorneio.has(lg.tournament_id)) porTorneio.set(lg.tournament_id, []);
      porTorneio.get(lg.tournament_id)!.push(lg);
    }
    const simples = Array.from(porTorneio.values()).map((temporadas): SofaCompetition => {
      const ordenadas = [...temporadas].sort((a, b) => b.season_id - a.season_id);
      const atual = ordenadas[0];
      return {
        tournament_id: atual.tournament_id,
        name: atual.name,
        country: atual.country,
        logo: atual.logo,
        seasons: ordenadas,
        slugs: ordenadas.map((t) => t.slug),
      };
    });
    // Torneios divididos por girone viram um item só, com os gironi como membros.
    const resultado: SofaCompetition[] = [];
    const familias = new Map<string, SofaCompetition>();
    for (const c of simples) {
      const familia = FAMILIAS[c.tournament_id];
      if (!familia) {
        resultado.push(c);
        continue;
      }
      const membro = { ...c, rotulo: familia.rotulo };
      const existente = familias.get(familia.nome);
      if (!existente) {
        const novo: SofaCompetition = { ...c, name: familia.nome, membros: [membro] };
        familias.set(familia.nome, novo);
        resultado.push(novo);
      } else {
        existente.membros!.push(membro);
        existente.slugs = [...existente.slugs, ...c.slugs];
      }
    }
    for (const f of familias.values()) f.membros!.sort((a, b) => importancia(a.tournament_id) - importancia(b.tournament_id));
    return resultado;
  }, [query.data]);
  return { ...query, data: competicoes };
}

export function useSofaStandings(slug: string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "standings", slug],
    queryFn: async () => (await api.get<Cacheado<TeamStanding[]>>(`/sofascore/leagues/${slug}/standings/`)).data,
    enabled: Boolean(slug),
    staleTime: 2_000,
    refetchInterval: 5_000,
    refetchIntervalInBackground: false,
  });
}

export function useSofaBracket(slug: string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "bracket", slug],
    queryFn: async () => (await api.get<Cacheado<Bracket | null>>(`/sofascore/leagues/${slug}/bracket/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

export function useSofaFixtures(slug: string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "fixtures", slug],
    queryFn: async () => (await api.get<Cacheado<MatchListItem[]>>(`/sofascore/leagues/${slug}/fixtures/`)).data,
    enabled: Boolean(slug),
    staleTime: 2_000,
    refetchInterval: 5_000,
    refetchIntervalInBackground: false,
  });
}

export function useSofaTopScorers(slug: string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "topscorers", slug],
    queryFn: async () => (await api.get<Cacheado<TopScorer[]>>(`/sofascore/leagues/${slug}/top-scorers/`)).data,
    enabled: Boolean(slug),
    staleTime: 60_000,
  });
}

// ─── Dados "extra" (detalhe de partida, time, jogador) ─────────────────────

/** Bundle de UMA partida — header + comparação de stats + escalação + eventos, tudo de uma chamada. */
export interface SofaMatchBundle {
  statistics_periods?: { period: string; groups: { name: string; items: { key: string; label: string; home: string | number | null; away: string | number | null; home_value: number | null; away_value: number | null }[] }[] }[];
  match: MatchDetail | null;
  stats: MatchStatsComparison | null;
  lineups: PlayerMatchStatRow[];
  events: MatchEvent[];
  extras?: import("@/components/match/MatchShotsMomentum").MatchExtras;
}

export function useSofaFixtureDetail(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "fixture", fixtureId],
    queryFn: async () => (await api.get<Cacheado<SofaMatchBundle>>(`/sofascore/fixtures/${fixtureId}/`)).data,
    enabled: Boolean(fixtureId),
    refetchInterval: query => query.state.data?.data.match?.status === "finished" ? 60_000 : 5_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    staleTime: 5_000,
  });
}

/** Previsão gerada pelo motor próprio (`apps.predictions.engine`) a partir do histórico recente dos dois times (coletado do cache do Sofascore) — ver `apps.sofascore.services.gerar_previsao_sofascore`. 404 = histórico insuficiente. */
export function useSofaFixturePrediction(fixtureId: number | string | undefined, status?: "scheduled" | "live" | "finished", revision?: string) {
  return useQuery({
    queryKey: ["sofascore", "prediction", fixtureId, revision],
    queryFn: async () => (await api.get<MatchPrediction>(`/sofascore/fixtures/${fixtureId}/predict/`)).data,
    enabled: Boolean(fixtureId && status),
    placeholderData: (previous, previousQuery) => previousQuery?.queryKey[2] === fixtureId ? previous : undefined,
    refetchInterval: status === "live" ? 5_000 : status === "scheduled" ? 60_000 : false,
    refetchIntervalInBackground: false,
    retry: false,
  });
}

export function useSofaFixtureH2H(fixtureId: number | string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "h2h", fixtureId],
    queryFn: async () => (await api.get<Cacheado<HeadToHead>>(`/sofascore/fixtures/${fixtureId}/head-to-head/`)).data,
    enabled: Boolean(fixtureId),
  });
}

/** Bundle de um time — header + partidas (recentes + próximas) + elenco. */
export interface SofaTeamBundle {
  team: Team | null;
  matches: MatchListItem[];
  squad: Player[];
  season_stats: TeamCareerStanding[];
}

export function useSofaTeam(teamId: number | string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "team", teamId],
    queryFn: async () => (await api.get<Cacheado<SofaTeamBundle>>(`/sofascore/teams/${teamId}/`)).data,
    enabled: Boolean(teamId),
  });
}

/** Bundle de um jogador — só o header (o Sofascore não dá estatísticas por temporada de graça). */
export interface SofaPlayerBundle {
  player: Player | null;
  stats: PlayerStats | null;
}

export function useSofaPlayer(playerId: number | string | undefined) {
  return useQuery({
    queryKey: ["sofascore", "player", playerId],
    queryFn: async () => (await api.get<Cacheado<SofaPlayerBundle>>(`/sofascore/players/${playerId}/`)).data,
    enabled: Boolean(playerId),
  });
}

// ─── Admin (gerenciar ligas rastreadas) ───────────────────────────────────

export interface SofaStatus {
  live_feed?: { ok: boolean; detail?: string; matches?: number; checked_at: string } | null;
  database_provider?: string;
  worker_online: boolean;
  worker_heartbeat: string | null;
  leagues: {
    slug: string; name: string;
    caches: Record<"standings" | "fixtures" | "topscorers", string | null>;
    next_sync_at: string | null;
    catalog: { teams: number; players: number; matches: number; admin_url: string | null };
    last_run: null | {
      id: number; status: "pending" | "running" | "success" | "partial" | "failed";
      progress: number; total: number; current: string; error: string;
      coverage: Record<string, { collected?: number; unavailable?: number; detail?: string; urls?: string[] }>;
      created_at: string; started_at: string | null; finished_at: string | null;
    };
  }[];
}

/** Metadados de um torneio do Sofascore + suas temporadas (pro formulário de cadastro). */
export interface SofaTournamentMeta {
  tournament_id: number;
  name: string;
  country: string;
  logo: string;
  seasons: { id: number; name: string; year: string }[];
}

export interface SofaSearchResult {
  tournament_id: number;
  name: string;
  country: string;
}

export function useAdminSofaLeagues() {
  return useQuery({
    queryKey: ["sofascore", "admin", "leagues"],
    queryFn: () => listarTudoPaginado<SofaLeague>("/sofascore/leagues/"),
  });
}

export function useSofaStatus() {
  return useQuery({
    queryKey: ["sofascore", "admin", "status"],
    queryFn: async () => (await api.get<SofaStatus>("/sofascore/leagues/status/")).data,
    staleTime: 30_000,
    refetchInterval: 5_000,
  });
}

/** Busca torneios pelo nome — pra achar o `tournament_id` sem precisar saber de cor. */
export function useSofaSearch(query: string) {
  return useQuery({
    queryKey: ["sofascore", "search", query],
    queryFn: async () => (await api.get<SofaSearchResult[]>("/sofascore/leagues/search/", { params: { q: query } })).data,
    enabled: query.trim().length >= 3,
    retry: false,
  });
}

/** Busca temporadas de um torneio sob demanda (id escolhido na busca). */
export function useSofaTournamentSeasons(tournamentId: number | undefined, sourceUrl?: string) {
  return useQuery({
    queryKey: ["sofascore", "tournament-seasons", tournamentId, sourceUrl],
    queryFn: async () =>
      (await api.get<SofaTournamentMeta>("/sofascore/leagues/tournament-seasons/", { params: { tournament_id: tournamentId, source_url: sourceUrl } })).data,
    enabled: Boolean(tournamentId || sourceUrl),
    retry: false,
  });
}

export interface SofaLeagueInput {
  tournament_id: number;
  season_id: number;
  slug?: string;
  /** Só no cadastro manual (Sofascore bloqueando a busca). */
  name?: string;
  country?: string;
  season_label?: string;
  is_active?: boolean;
  sort_order?: number;
  source_url?: string;
  sync_enabled?: boolean;
  sync_interval_minutes?: number;
}

export function useCreateSofaLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: SofaLeagueInput) => (await api.post<SofaLeague>("/sofascore/leagues/", input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sofascore"] }),
  });
}

export function useUpdateSofaLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ slug, input }: { slug: string; input: Partial<SofaLeagueInput> }) =>
      (await api.patch<SofaLeague>(`/sofascore/leagues/${slug}/`, input)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sofascore"] }),
  });
}

export function useDeleteSofaLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) => {
      await api.delete(`/sofascore/leagues/${slug}/`);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sofascore"] }),
  });
}

/** Força a re-busca (ignora o TTL) da liga. */
/** Importa pacote JSON ou HAR com conteúdo, sem novas consultas ao Sofascore. */
export function useImportSofaFile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return (await api.post<{ importados: number; ignorados: string[]; catalogo?: { failures: { key: string; error: string }[] } }>("/sofascore/leagues/import/", form)).data;
    },
    onSuccess: async () => {
      await Promise.all([qc.invalidateQueries({ queryKey: ["sofascore"] }), qc.invalidateQueries({ queryKey: ["catalog"] })]);
    },
  });
}

export function useRefreshSofaLeague() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) =>
      (await api.post<{ run_id: number; status: string }>(`/sofascore/leagues/${slug}/refresh/`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sofascore"] }),
  });
}
