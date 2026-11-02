import { Link } from "react-router-dom";
import { EmptyState } from "@/components/ui/EmptyState";
import { PlayerAvatar } from "@/components/ui/PlayerAvatar";
import type { TopScorer } from "@/types/catalog";

export function ScorersTable({ scorers }: { scorers: TopScorer[] }) {
  if (scorers.length === 0) return <EmptyState title="Nenhum gol registrado ainda" />;

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
          <th className="w-8 py-2 text-left">#</th>
          <th className="py-2 text-left">Jogador</th>
          <th className="py-2 text-left">Time</th>
          <th className="w-16 py-2 text-center">Gols</th>
          <th className="w-16 py-2 text-center">Assist.</th>
          <th className="w-20 py-2 text-center">Particip.</th>
        </tr>
      </thead>
      <tbody>
        {scorers.map((s, i) => (
          <tr key={`${s.player_name}-${s.team_name}`} className="border-b border-stone-100 hover:bg-stone-50">
            <td className="py-2 pl-2 text-stone-500">{i + 1}</td>
            <td className="py-2 font-semibold text-stone-900">
              {(() => {
                const conteudo = <span className="flex items-center gap-2"><PlayerAvatar photo={s.photo} name={s.player_name} />{s.player_name}</span>;
                return s.player_id ? <Link to={`/jogadores/${s.player_id}`} className="hover:underline">{conteudo}</Link> : conteudo;
              })()}
            </td>
            <td className="text-stone-600">{s.team_name}</td>
            <td className="text-center font-mono font-bold text-stone-900">{s.goals}</td>
            <td className="text-center text-stone-600">{s.assists}</td>
            <td className="text-center text-stone-500">{s.participacoes}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
