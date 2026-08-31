import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { scraperApi } from "@/lib/scraperApi";
import type { DiscoverBatchResult, DiscoverResult, ScraperRun, ScraperStatus } from "@/types/scraper";

/**
 * Status do servidor local do scraper (navegador ligado/desligado, fila
 * atual) — poll leve, só pra tela mostrar se o servidor está de pé.
 */
export function useScraperStatus() {
  return useQuery({
    queryKey: ["scraper", "status"],
    queryFn: async () => (await scraperApi.get<ScraperStatus>("/status")).data,
    refetchInterval: 10_000,
    retry: false,
  });
}

export function useDiscover() {
  return useMutation({
    mutationFn: async (input: { tournament: string; season: string }) =>
      (await scraperApi.post<DiscoverResult>("/discover", input)).data,
  });
}

interface CollectBatchInput {
  matches: { url: string; eventId: number; kickoff: string | null; status?: { type: string } }[];
  competitionName: string;
  seasonId?: string | null;
  matchday?: number | null;
  groupName?: string | null;
}

export function useCollectBatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CollectBatchInput) =>
      (await scraperApi.post<DiscoverBatchResult & { batchId: string; runs: ScraperRun[] }>("/collect/batch", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["scraper", "runs"] }),
  });
}

interface CollectSingleInput {
  url: string;
  competitionName: string;
  seasonId?: string | null;
  matchday?: number | null;
  groupName?: string | null;
}

export function useCollectSingle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CollectSingleInput) => (await scraperApi.post<ScraperRun>("/collect", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["scraper", "runs"] }),
  });
}

/**
 * Coletas em andamento/recentes — poll curto (3s) porque é uma tela de
 * operação ao vivo (o admin quer ver o status mudar), bem diferente do
 * `refetchInterval: 30_000` de `useLiveMatches` (leitura passiva do placar).
 */
export function useScraperRuns(batchId?: string) {
  return useQuery({
    queryKey: ["scraper", "runs", batchId ?? "all"],
    queryFn: async () => (await scraperApi.get<ScraperRun[]>("/runs", { params: { batchId } })).data,
    refetchInterval: 3_000,
  });
}

export function useCancelRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => (await scraperApi.post<ScraperRun>(`/runs/${id}/cancel`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["scraper", "runs"] }),
  });
}
