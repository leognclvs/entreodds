import { useLiveMatches } from "@/hooks/useLiveMatches";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";

/**
 * Faixa fina de partidas ao vivo, no topo da Home. Só existe (renderiza
 * `null`) quando há pelo menos uma partida com `status="live"` — não ocupa
 * espaço nenhum em dias sem jogo ao vivo. Os chips ficam num contêiner com
 * `animate-marquee` (ver `index.css`): quando há mais chips do que cabe na
 * largura da tela, a fileira desliza infinitamente para a esquerda; o
 * `<div>` duplica a lista de chips uma segunda vez logo em seguida, para o
 * loop do "translateX(-50%)" fechar sem deixar um buraco visível no meio.
 */
export function LiveGamesSection() {
  const { data: matches } = useLiveMatches();
  const logos = useTeamLogoMap();

  if (!matches || matches.length === 0) return null;

  // Só faz o loop infinito (duplicando os chips) quando há jogos suficientes
  // para transbordar a largura — com poucos jogos, duplicar parecia bug.
  const animar = matches.length >= 5;

  const chips = matches.map((match) => (
    <div
      key={match.id}
      className="flex shrink-0 items-center gap-2 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs"
    >
      <TeamLogo name={match.home_team_name} logoUrl={match.home_team_logo ?? logos.get(match.home_team_name)} size={16} />
      <span className="font-medium text-stone-700">{match.home_team_name}</span>
      <span className="font-mono font-bold tabular-nums text-stone-900">
        {match.home_score} - {match.away_score}
      </span>
      <span className="font-medium text-stone-700">{match.away_team_name}</span>
      <TeamLogo name={match.away_team_name} logoUrl={match.away_team_logo ?? logos.get(match.away_team_name)} size={16} />
    </div>
  ));

  return (
    <div className="-mt-5 mb-6 border-y border-stone-200 bg-stone-50">
      <div className="mx-auto flex max-w-7xl items-center gap-4 overflow-hidden px-4 py-2 sm:px-6 lg:px-8">
        <div className="flex shrink-0 items-center gap-2 text-xs font-bold tracking-wider text-red-600 uppercase">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-75" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-red-500" />
          </span>
          Ao vivo
        </div>
        <div className="no-scrollbar flex gap-3 overflow-x-auto">
          {animar ? (
            <div className="flex shrink-0 animate-marquee gap-3 hover:[animation-play-state:paused]">
              {chips}
              {chips}
            </div>
          ) : (
            <div className="flex gap-3">{chips}</div>
          )}
        </div>
      </div>
    </div>
  );
}
