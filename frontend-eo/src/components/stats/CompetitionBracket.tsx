import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import type { BracketRoundDef, GroupStandings, SlotSource, TeamStanding } from "@/types/catalog";

const ORDINAIS_PT = ["1º", "2º", "3º", "4º", "5º", "6º", "7º", "8º"];

function resolveSlotTeam(source: SlotSource, groupData: GroupStandings[], bestThirds: TeamStanding[]): TeamStanding | null {
  if (source.type === "group_position") {
    const grupo = groupData.find((g) => g.name === source.group);
    return grupo?.standings[(source.position ?? 1) - 1] ?? null;
  }
  if (source.type === "best_third") {
    return bestThirds[(source.position ?? 1) - 1] ?? null;
  }
  return null;
}

function slotDescription(source: SlotSource, bracket: BracketRoundDef[]): string {
  switch (source.type) {
    case "group_position": {
      const ord = ORDINAIS_PT[(source.position ?? 1) - 1] ?? `${source.position}º`;
      return `${ord} Grupo ${source.group ?? "?"}`;
    }
    case "best_third": {
      if (source.position === 1) return "Melhor 3º";
      const ord = ORDINAIS_PT[(source.position ?? 1) - 1] ?? `${source.position}º`;
      return `${ord} Melhor 3º`;
    }
    case "match_winner": {
      const r = bracket.find((x) => x.id === source.round_id);
      return `Venc. ${r?.name ?? source.round_id ?? "?"} P${(source.match_idx ?? 0) + 1}`;
    }
    case "match_loser": {
      const r = bracket.find((x) => x.id === source.round_id);
      return `Perd. ${r?.name ?? source.round_id ?? "?"} P${(source.match_idx ?? 0) + 1}`;
    }
    case "draw":
      return "Sorteio";
    case "custom":
      return source.label || "Vaga personalizada";
  }
}

function SlotDisplay({
  source,
  bracket,
  groupData,
  bestThirds,
}: {
  source: SlotSource;
  bracket: BracketRoundDef[];
  groupData: GroupStandings[];
  bestThirds: TeamStanding[];
}) {
  const resolvido = resolveSlotTeam(source, groupData, bestThirds);
  const label = slotDescription(source, bracket);
  const logos = useTeamLogoMap();
  if (resolvido) {
    return (
      <span className="inline-flex items-center gap-1.5 font-semibold text-stone-900">
        {resolvido.team_id ? (
          <Link to={`/times/${resolvido.team_id}`} className="inline-flex items-center gap-1.5 hover:underline">
            <TeamLogo name={resolvido.team_name} logoUrl={logos.get(resolvido.team_name)} size={18} />
            {resolvido.team_name}
          </Link>
        ) : (
          <>
            <TeamLogo name={resolvido.team_name} logoUrl={logos.get(resolvido.team_name)} size={18} />
            {resolvido.team_name}
          </>
        )}
        <span className="text-[10px] font-normal text-stone-400">({label})</span>
      </span>
    );
  }
  return <span className="text-sm text-stone-500 italic">{label}</span>;
}

/**
 * Aba "Chaveamento": mata-mata configurado em `format_config.knockout_bracket`
 * — réplica de `BracketView` do original. Puramente de EXIBIÇÃO: quem
 * configura o chaveamento é staff, editando `format_config` como JSON pelo
 * Django Admin (não há editor visual dedicado nesta reconstrução — mesma
 * decisão já tomada pra Liga/Geo/Negócio, ver auditoria de portação).
 */
export function CompetitionBracket({
  bracket,
  groupData,
  bestThirds,
}: {
  bracket: BracketRoundDef[];
  groupData: GroupStandings[];
  bestThirds: TeamStanding[];
}) {
  return (
    <div className="space-y-8">
      {bracket.map((round) => (
        <div key={round.id}>
          <div className="mb-3 flex items-center gap-3 border-b border-stone-200 pb-2">
            <h3 className="font-serif text-lg font-bold text-stone-900">{round.name}</h3>
            {round.leg_format && (
              <span className="border border-stone-200 px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-stone-400 uppercase">
                {round.leg_format === "two_legs" ? "Ida e volta" : "Jogo único"}
              </span>
            )}
          </div>
          {round.matches.length === 0 ? (
            <p className="text-sm text-stone-400 italic">Nenhuma partida configurada nesta fase.</p>
          ) : (
            <div className="space-y-2">
              {round.matches.map((match, mIdx) => (
                <div key={mIdx} className="flex items-center gap-2 border border-stone-200 px-4 py-2.5 hover:bg-stone-50">
                  <span className="w-6 shrink-0 text-[10px] font-bold text-stone-300">P{mIdx + 1}</span>
                  <div className="grid flex-1 grid-cols-3 items-center gap-3">
                    <div className="text-right">
                      <SlotDisplay source={match.home} bracket={bracket} groupData={groupData} bestThirds={bestThirds} />
                    </div>
                    <div className="text-center text-sm font-bold text-stone-300">×</div>
                    <div className="text-left">
                      <SlotDisplay source={match.away} bracket={bracket} groupData={groupData} bestThirds={bestThirds} />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
