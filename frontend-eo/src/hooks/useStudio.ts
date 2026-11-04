import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';

export interface Choice { id: string; name: string }
export interface Fixture { id: string; home_team_name: string; away_team_name: string; date: string }
export interface StudioOptions { entities: Choice[]; competitions: Choice[]; seasons: Choice[]; selected_season?: string | null; selected_competition?: string | null; leagues: {slug: string; name: string}[]; fixtures: Fixture[] }
export function useStudioAccess() {
  const { profile } = useAuth();
  return useQuery({queryKey: ['studio-access', profile?.user], queryFn: async () => (await api.get<{features: Record<string, boolean>; league_enabled: boolean; staff: boolean}>('/studio/capabilities/')).data});
}
export interface StudioFilters { competition?: string; season?: string; competition_type?: string }
export function useStudioOptions(kind = 'teams', q = '', league = '', month = '', filters: StudioFilters = {}) {
  return useQuery({queryKey: ['studio-options', kind, q, league, month, filters], queryFn: async () => (await api.get<StudioOptions>('/studio/options/', {params: {kind, q, league, month, ...filters}})).data});
}
export function records<T>(data: T[] | { results: T[] }): T[] { return Array.isArray(data) ? data : data.results; }
export function studioError(error: unknown): string {
  const data = (error as {response?: {data?: unknown}})?.response?.data;
  if (typeof data === 'object' && data !== null) return Object.values(data).flat().join(' ');
  return 'Não foi possível concluir. Tente novamente.';
}
