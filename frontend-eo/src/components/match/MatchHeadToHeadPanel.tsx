import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import { formatDataBR } from "@/lib/format";
import type { HeadToHead } from "@/types/catalog";

/** Aba "Histórico": retrospecto agregado (pontos/gols de cada lado nos confrontos diretos, via `standings.compute_h2h`) + lista das últimas partidas entre os dois times. */
export function MatchHeadToHeadPanel({
  h2h, homeTeamName, awayTeamName,
}: {
  h2h: HeadToHead;
  homeTeamName: string;
  awayTeamName: string;
}) {
  const { retrospecto, partidas } = h2h;
  const logos = useTeamLogoMap();

  if (partidas.length === 0) {
    return <p className="py-8 text-center text-stone-400">Estes dois times ainda não se enfrentaram antes, nos dados cadastrados.</p>;
  }

  const resumo = [
    { nome: homeTeamName, pontos: retrospecto.pontos[homeTeamName] ?? 0, gols: retrospecto.gols[homeTeamName] ?? 0 },
    { nome: awayTeamName, pontos: retrospecto.pontos[awayTeamName] ?? 0, gols: retrospecto.gols[awayTeamName] ?? 0 },
  ];

  return (
    <div>
      <div className="mb-6 grid grid-cols-2 gap-4">
        {resumo.map((r) => (
          <div key={r.nome} className="border border-stone-200 py-4 text-center">
            <p className="mb-2 text-sm font-bold text-stone-900">{r.nome}</p>
            <div className="flex justify-center gap-6">
              <div>
                <p className="font-mono text-xl font-bold text-stone-900">{r.pontos}</p>
                <p className="text-[10px] tracking-wider text-stone-400 uppercase">Pontos</p>
              </div>
              <div>
                <p className="font-mono text-xl font-bold text-stone-900">{r.gols}</p>
                <p className="text-[10px] tracking-wider text-stone-400 uppercase">Gols</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      <p className="mb-3 text-sm font-bold text-stone-900">Últimos confrontos diretos</p>
      <div className="space-y-1">
        {partidas.map((m) => (
          <Link
            key={m.id}
            to={`/partidas/${m.id}`}
            title={m.walkover?.reason}
            className="flex items-center justify-between border-b border-stone-100 py-2 text-sm hover:bg-stone-50"
          >
            <span className="flex flex-1 items-center justify-end gap-2 text-right text-stone-700">
              {m.home_team_name}
              <TeamLogo name={m.home_team_name} logoUrl={m.home_team_logo ?? logos.get(m.home_team_name)} size={18} />
            </span>
            <span className="mx-4 font-mono font-bold text-stone-900">
              {m.walkover?.home_score ?? m.home_score} - {m.walkover?.away_score ?? m.away_score}
            </span>
            <span className="flex flex-1 items-center gap-2 text-stone-700">
              <TeamLogo name={m.away_team_name} logoUrl={m.away_team_logo ?? logos.get(m.away_team_name)} size={18} />
              {m.away_team_name}
            </span>
            <span className="ml-4 w-16 text-right text-xs text-stone-400">{formatDataBR(m.date)}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
