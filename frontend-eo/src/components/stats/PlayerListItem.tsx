import { Link } from "react-router-dom";

import type { Player } from "@/types/catalog";

const COR_POSICAO: Record<string, string> = {
  Goleiro: "bg-amber-100 text-amber-800",
  Zagueiro: "bg-blue-100 text-blue-800",
  "Lateral-Direito": "bg-blue-100 text-blue-800",
  "Lateral-Esquerdo": "bg-blue-100 text-blue-800",
  Volante: "bg-emerald-100 text-emerald-800",
  "Meio-Campo": "bg-emerald-100 text-emerald-800",
  Meia: "bg-emerald-100 text-emerald-800",
  Atacante: "bg-red-100 text-red-800",
  Ponta: "bg-red-100 text-red-800",
};

/** Uma linha do elenco — clicável, vai para a página do jogador. */
export function PlayerListItem({ player }: { player: Player }) {
  return (
    <Link to={`/jogadores/${player.id}`} className="flex items-center gap-3 border-b border-stone-100 py-3 hover:bg-stone-50">
      {player.photo ? (
        <img src={player.photo} alt={player.name} className="h-8 w-8 shrink-0 rounded-full object-cover" />
      ) : (
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-stone-200 text-xs font-bold text-stone-500">
          {player.name.charAt(0).toUpperCase()}
        </span>
      )}

      {player.position && (
        <span className={`px-1.5 py-0.5 text-[10px] font-semibold whitespace-nowrap ${COR_POSICAO[player.position] ?? "bg-stone-100 text-stone-600"}`}>
          {player.position}
        </span>
      )}

      <span className="flex-1 truncate text-sm font-semibold text-stone-900">{player.name}</span>
      {player.number != null && <span className="font-mono text-xs text-stone-400">#{player.number}</span>}
      <span className="hidden text-xs text-stone-400 sm:inline">{player.nationality}</span>
      {player.age != null && <span className="text-xs text-stone-400">{player.age} anos</span>}
    </Link>
  );
}
