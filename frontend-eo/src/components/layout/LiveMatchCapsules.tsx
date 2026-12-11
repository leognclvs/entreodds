import { Link } from "react-router-dom";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useLiveMatches } from "@/hooks/useLiveMatches";
import { TeamLogo } from "@/components/ui/TeamLogo";

export function LiveMatchCapsules() {
  const { data: matches } = useLiveMatches();
  const viewport = useRef<HTMLElement>(null);
  const group = useRef<HTMLDivElement>(null);
  const [distance, setDistance] = useState(0);
  const visible = Boolean(matches?.length);
  useEffect(() => {
    if (!viewport.current || !group.current) return;
    const measure = () => {
      const content = group.current;
      const container = viewport.current;
      if (!content?.isConnected || !container?.isConnected) return;
      const width = content.getBoundingClientRect().width;
      setDistance(width > container.clientWidth + 1 ? width + 8 : 0);
    };
    const observer = new ResizeObserver(measure);
    observer.observe(viewport.current);
    observer.observe(group.current);
    measure();
    return () => observer.disconnect();
  }, [visible]);
  if (!visible) return null;
  const capsules = (duplicate = false) => matches!.map(match => {
    // Sem confirmação recente o minuto está congelado: mostra até quando o dado vale, sem aparência de ao vivo.
    const since = match.live_stale && match.live_confirmed_at ? new Date(match.live_confirmed_at).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" }) : null;
    const state = match.live_stale ? `sem atualização${since ? ` desde ${since}` : ""} (parou em ${match.live_time ?? "andamento"})` : match.live_time ?? "ao vivo";
    return <Link tabIndex={duplicate ? -1 : undefined} key={match.id} to={`/partidas/${match.id}`} title={`${match.home_team_name} ${match.home_score} × ${match.away_score} ${match.away_team_name} · ${state}`} aria-label={`${match.home_team_name} ${match.home_score} a ${match.away_score} ${match.away_team_name}, ${state}`} className="inline-flex h-7 shrink-0 items-center gap-2 rounded-full border border-stone-300 bg-stone-50 px-2.5 text-stone-900 transition-colors hover:border-stone-500 hover:bg-stone-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-stone-500">
      <TeamLogo name={match.home_team_name} logoUrl={match.home_team_logo} size={17} />
      <span className={`font-mono text-[11px] font-bold tabular-nums tracking-normal ${match.live_stale ? "text-stone-400" : ""}`}>{match.home_score}–{match.away_score}</span>
      <TeamLogo name={match.away_team_name} logoUrl={match.away_team_logo} size={17} />
      {match.live_stale
        ? <span className="ml-0.5 whitespace-nowrap font-mono text-[10px] tabular-nums tracking-normal text-stone-400">parado{since && ` ${since}`}</span>
        : <span className="live-clock-pulse ml-0.5 inline-flex min-w-7 items-center justify-end gap-1 font-mono text-[10px] font-semibold tabular-nums tracking-normal text-red-600"><span aria-hidden="true" className="h-1 w-1 shrink-0 rounded-full bg-red-500" />{match.live_time ?? "AO VIVO"}</span>}
    </Link>;
  });
  return <nav ref={viewport} aria-label="Jogos ao vivo" className={`live-capsules no-scrollbar col-span-2 row-start-2 min-w-0 overflow-x-auto py-0.5 sm:col-span-1 sm:col-start-2 sm:row-start-1 sm:justify-self-stretch ${distance ? "live-capsules-overflow" : ""}`}>
    <div className="live-capsules-track flex w-max items-center gap-2" style={{ "--live-distance": `${distance}px`, "--live-duration": `${Math.max(15, distance / 28)}s` } as CSSProperties}>
      <div ref={group} className="flex shrink-0 items-center gap-2">{capsules()}</div>
      {distance > 0 && <div aria-hidden="true" className="live-capsules-copy flex shrink-0 items-center gap-2">{capsules(true)}</div>}
    </div>
  </nav>;
}
