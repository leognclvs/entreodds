import { Link } from "react-router-dom";
import { useLiveMatches } from "@/hooks/useLiveMatches";
import { TeamLogo } from "@/components/ui/TeamLogo";

export function LiveMatchCapsules() {
  const { data: matches, isError } = useLiveMatches();
  if (isError || !matches?.length) return null;
  return <nav aria-label="Jogos ao vivo" className="no-scrollbar col-span-2 row-start-2 flex min-w-0 items-center gap-2 overflow-x-auto py-0.5 sm:col-span-1 sm:col-start-2 sm:row-start-1 sm:justify-self-stretch">
    {matches.map(match => <Link key={match.id} to={`/partidas/${match.id}`} title={`${match.home_team_name} ${match.home_score} × ${match.away_score} ${match.away_team_name} · ${match.live_time ?? "Ao vivo"}`} aria-label={`${match.home_team_name} ${match.home_score} a ${match.away_score} ${match.away_team_name}, ${match.live_time ?? "ao vivo"}`} className="inline-flex h-7 shrink-0 items-center gap-2 rounded-full border border-stone-300 bg-stone-50 px-2.5 text-stone-900 transition-colors hover:border-stone-500 hover:bg-stone-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-stone-500">
      <TeamLogo name={match.home_team_name} logoUrl={match.home_team_logo} size={17} />
      <span className="font-mono text-[11px] font-bold tabular-nums tracking-normal">{match.home_score}–{match.away_score}</span>
      <TeamLogo name={match.away_team_name} logoUrl={match.away_team_logo} size={17} />
      <span className="live-clock-pulse ml-0.5 inline-flex min-w-7 items-center justify-end gap-1 font-mono text-[10px] font-semibold tabular-nums tracking-normal text-red-600"><span aria-hidden="true" className="h-1 w-1 shrink-0 rounded-full bg-red-500" />{match.live_time ?? "AO VIVO"}</span>
    </Link>)}
  </nav>;
}
