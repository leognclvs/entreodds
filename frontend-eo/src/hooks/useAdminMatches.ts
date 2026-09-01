import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { PLAYER_STAT_CATALOG } from "@/config/playerStatCatalog";
import { api } from "@/lib/api";
import { MATCH_STAT_FIELDS } from "@/types/catalogAdmin";
import type {
  MatchAdminFull,
  MatchEventAdmin,
  MatchEventFormInput,
  MatchFormInput,
  PlayerMatchStatAdmin,
  PlayerMatchStatFormInput,
} from "@/types/catalogAdmin";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarTudo<T>(url: string, params?: Record<string, unknown>): Promise<T[]> {
  const { data } = await api.get<Pagina<T>>(url, { params });
  return data.results;
}

/** Segue `next` até esgotar a paginação — uma temporada inteira facilmente passa das ~25 partidas de uma única página (ver mesmo ajuste em `hooks/useCatalog.ts`). */
async function listarTudoPaginado<T>(url: string, params?: Record<string, unknown>): Promise<T[]> {
  let proxima: string | null = url;
  let proximosParams: Record<string, unknown> | undefined = params;
  let acumulado: T[] = [];
  while (proxima) {
    const { data }: { data: Pagina<T> } = await api.get<Pagina<T>>(proxima, { params: proximosParams });
    acumulado = acumulado.concat(data.results);
    proxima = data.next;
    proximosParams = undefined; // `next` já vem com os query params embutidos na URL
  }
  return acumulado;
}

// ─── Partida ────────────────────────────────────────────────────────────────

export function useAdminMatches(filtros: { competition?: string; season?: string; status?: string } = {}) {
  return useQuery({
    queryKey: ["admin-matches", filtros],
    queryFn: () => listarTudoPaginado<MatchAdminFull>("/catalog/matches/", filtros),
  });
}

/** Apaga TODAS as partidas de uma competição (opcionalmente restrito a uma temporada) numa tacada só — ver `MatchViewSet.bulk_delete` no backend. Eventos/estatísticas de jogador somem junto via CASCADE. */
export function useBulkDeleteMatches() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ competitionId, seasonId }: { competitionId: string; seasonId?: string }) => {
      const params: Record<string, string> = { competition: competitionId };
      if (seasonId) params.season = seasonId;
      const { data } = await api.delete<{ deleted: number }>("/catalog/matches/bulk-delete/", { params });
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-matches"] }),
  });
}

export function useAdminMatch(id: string | undefined) {
  return useQuery({
    queryKey: ["admin-match", id],
    queryFn: async () => (await api.get<MatchAdminFull>(`/catalog/matches/${id}/`)).data,
    enabled: Boolean(id),
  });
}

/** `MatchFormInput.stats` (`{ [chave]: { home, away } }`) → `home_${chave}`/`away_${chave}` achatados, do jeito que `Match` guarda de verdade. */
function achatarStats(stats: MatchFormInput["stats"]): Record<string, number> {
  const achatado: Record<string, number> = {};
  for (const campo of MATCH_STAT_FIELDS) {
    const par = stats[campo.key];
    achatado[`home_${campo.key}`] = par?.home ?? 0;
    achatado[`away_${campo.key}`] = par?.away ?? 0;
  }
  return achatado;
}

function montarPayloadPartida(input: MatchFormInput) {
  const { stats, ...resto } = input;
  return { ...resto, ...achatarStats(stats) };
}

export function useCreateMatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: MatchFormInput) => (await api.post<MatchAdminFull>("/catalog/matches/", montarPayloadPartida(input))).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-matches"] }),
  });
}

export function useUpdateMatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: MatchFormInput }) =>
      (await api.patch<MatchAdminFull>(`/catalog/matches/${id}/`, montarPayloadPartida(input))).data,
    onSuccess: (_data, { id }) => {
      queryClient.invalidateQueries({ queryKey: ["admin-matches"] });
      queryClient.invalidateQueries({ queryKey: ["admin-match", id] });
    },
  });
}

export function useDeleteMatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/catalog/matches/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-matches"] }),
  });
}

// ─── Eventos ────────────────────────────────────────────────────────────────

export function useAdminMatchEvents(matchId: string | undefined) {
  return useQuery({
    queryKey: ["admin-match-events", matchId],
    queryFn: () => listarTudo<MatchEventAdmin>("/catalog/match-events/", { match: matchId }),
    enabled: Boolean(matchId),
  });
}

export function useCreateMatchEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ matchId, input }: { matchId: string; input: MatchEventFormInput }) =>
      (await api.post<MatchEventAdmin>("/catalog/match-events/", { ...input, match: matchId })).data,
    onSuccess: (_d, { matchId }) => queryClient.invalidateQueries({ queryKey: ["admin-match-events", matchId] }),
  });
}

export function useDeleteMatchEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id }: { id: string; matchId: string }) => {
      await api.delete(`/catalog/match-events/${id}/`);
    },
    onSuccess: (_d, { matchId }) => queryClient.invalidateQueries({ queryKey: ["admin-match-events", matchId] }),
  });
}

// ─── Estatísticas de jogador (escalação) ───────────────────────────────────

export function useAdminMatchPlayerStats(matchId: string | undefined) {
  return useQuery({
    queryKey: ["admin-match-player-stats", matchId],
    queryFn: () => listarTudo<PlayerMatchStatAdmin>("/catalog/player-match-stats/", { match: matchId }),
    enabled: Boolean(matchId),
  });
}

/** `PlayerMatchStatFormInput.stats` (`{ [chave]: valor }`) → campos achatados no nível raiz, um por `PLAYER_STAT_CATALOG[].key`. */
function achatarStatsJogador(stats: PlayerMatchStatFormInput["stats"]): Record<string, number> {
  const achatado: Record<string, number> = {};
  for (const campo of PLAYER_STAT_CATALOG) {
    achatado[campo.key] = stats[campo.key] ?? 0;
  }
  return achatado;
}

function montarPayloadJogador(input: PlayerMatchStatFormInput) {
  const { stats, ...resto } = input;
  return { ...resto, ...achatarStatsJogador(stats) };
}

export function useCreatePlayerMatchStat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ matchId, input }: { matchId: string; input: PlayerMatchStatFormInput }) =>
      (await api.post<PlayerMatchStatAdmin>("/catalog/player-match-stats/", { ...montarPayloadJogador(input), match: matchId })).data,
    onSuccess: (_d, { matchId }) => queryClient.invalidateQueries({ queryKey: ["admin-match-player-stats", matchId] }),
  });
}

export function useUpdatePlayerMatchStat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; matchId: string; input: PlayerMatchStatFormInput }) =>
      (await api.patch<PlayerMatchStatAdmin>(`/catalog/player-match-stats/${id}/`, montarPayloadJogador(input))).data,
    onSuccess: (_d, { matchId }) => queryClient.invalidateQueries({ queryKey: ["admin-match-player-stats", matchId] }),
  });
}

export function useDeletePlayerMatchStat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id }: { id: string; matchId: string }) => {
      await api.delete(`/catalog/player-match-stats/${id}/`);
    },
    onSuccess: (_d, { matchId }) => queryClient.invalidateQueries({ queryKey: ["admin-match-player-stats", matchId] }),
  });
}
