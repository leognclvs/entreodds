import { StandingsTable } from "@/components/stats/StandingsTable";
import type { GroupStandingsResponse } from "@/types/catalog";

/** Classificação por grupo + melhores terceiros — aba "Classificação" de competições com fase de grupos (`misto`, ou `copa` com grupos). Ver `GET /catalog/competitions/{id}/group-standings/`. */
export function GroupStandingsView({ data, qualifiersPerGroup }: { data: GroupStandingsResponse; qualifiersPerGroup: number }) {
  return (
    <div className="space-y-8">
      {data.groups.map((group) => (
        <div key={group.name}>
          <h3 className="mb-3 border-b border-stone-200 pb-2 font-serif text-lg font-bold text-stone-900">Grupo {group.name}</h3>
          <StandingsTable standings={group.standings} qualifyingCount={qualifiersPerGroup} />
        </div>
      ))}

      {data.best_thirds.length > 0 && (
        <div>
          <h3 className="mb-3 border-b border-stone-200 pb-2 font-serif text-lg font-bold text-stone-900">Melhores Terceiros</h3>
          <StandingsTable standings={data.best_thirds} qualifyingCount={data.best_thirds.length} />
        </div>
      )}
    </div>
  );
}
