/** Espelha `MatchListSerializer` de `apps/catalog/serializers.py`. */

export type MatchStatus = "scheduled" | "live" | "finished";

export interface MatchListItem {
  id: string;
  competition: string | null;
  competition_name: string;
  season: string | null;
  home_team: string | null;
  away_team: string | null;
  home_team_name: string;
  away_team_name: string;
  home_score: number;
  away_score: number;
  date: string;
  matchday: number;
  status: MatchStatus;
  group_name: string | null;
}
