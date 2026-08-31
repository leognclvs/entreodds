import { clsx } from "clsx";
import { ArrowLeftRight, CircleDot, Square } from "lucide-react";
import type { ReactNode } from "react";

import type { MatchEvent } from "@/types/catalog";

const ICONE: Record<MatchEvent["type"], ReactNode> = {
  goal: <CircleDot className="h-4 w-4 shrink-0 text-emerald-600" />,
  penalty: <CircleDot className="h-4 w-4 shrink-0 text-emerald-600" />,
  own_goal: <CircleDot className="h-4 w-4 shrink-0 text-red-600" />,
  yellow_card: <Square className="h-3.5 w-3.5 shrink-0 fill-amber-400 text-amber-400" />,
  red_card: <Square className="h-3.5 w-3.5 shrink-0 fill-red-600 text-red-600" />,
  substitution: <ArrowLeftRight className="h-4 w-4 shrink-0 text-stone-400" />,
};

const DESCRICAO_PADRAO: Record<MatchEvent["type"], string> = {
  goal: "Gol",
  penalty: "Gol de pênalti",
  own_goal: "Gol contra",
  yellow_card: "Cartão amarelo",
  red_card: "Cartão vermelho",
  substitution: "Substituição",
};

/** Aba "Eventos": linha do tempo minuto a minuto, eventos do time da casa alinhados à esquerda e os de fora à direita (padrão de "duas colunas" comum em telas de partida, mas construído do zero aqui, não copiado). */
export function MatchEventsTimeline({ events }: { events: MatchEvent[] }) {
  if (events.length === 0) {
    return <p className="py-8 text-center text-stone-400">Nenhum evento registrado para esta partida.</p>;
  }

  const ordenados = [...events].sort((a, b) => a.minute - b.minute);

  return (
    <div className="space-y-0.5">
      {ordenados.map((e) => (
        <div
          key={e.id}
          className={clsx(
            "flex items-center gap-3 border-b border-stone-100 py-2.5 text-sm",
            e.team === "away" && "flex-row-reverse text-right",
          )}
        >
          <span className="w-9 shrink-0 text-center font-mono text-xs text-stone-400">{e.minute}'</span>
          {ICONE[e.type]}
          <span className="min-w-0 flex-1">
            <span className="font-semibold text-stone-900">{e.player_name}</span>
            {e.assist_player_name && (
              <span className="text-stone-400"> {e.team === "away" ? `${e.assist_player_name} ←` : `→ ${e.assist_player_name}`}</span>
            )}
            <span className="block text-xs text-stone-400">{e.description || DESCRICAO_PADRAO[e.type]}</span>
          </span>
        </div>
      ))}
    </div>
  );
}
