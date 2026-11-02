import { useState } from "react";
import { PlayerAvatar } from "@/components/ui/PlayerAvatar";
import { PlayerMatchCard } from "./PlayerMatchCard";

import type { PlayerMatchStatRow } from "@/types/catalog";

function corNota(nota: number): string {
  if (nota >= 8) return "bg-emerald-600";
  if (nota >= 7) return "bg-blue-600";
  if (nota >= 6) return "bg-stone-500";
  return "bg-red-600";
}

function LinhaJogador({ jogador }: { jogador: PlayerMatchStatRow }) {
  const [open, setOpen] = useState(false);
  const conteudo = (
    <div className="flex items-center gap-2 border-b border-stone-100 py-1.5 text-sm hover:bg-stone-50">
      <span className="w-6 shrink-0 text-center font-mono text-xs text-stone-400">{jogador.jersey_number ?? "–"}</span>
      <PlayerAvatar photo={jogador.photo} name={jogador.player_name} className="h-7 w-7" />
      <span className="flex-1 truncate font-medium text-stone-800">
        {jogador.player_name}
        {jogador.is_captain && <span className="ml-1 text-xs text-stone-400">(C)</span>}
      </span>
      {jogador.goals > 0 && <span className="text-xs text-stone-400">⚽ x{jogador.goals}</span>}
      {jogador.rating > 0 && (
        <span className={`flex h-5 w-9 shrink-0 items-center justify-center font-mono text-xs font-bold text-white ${corNota(Number(jogador.rating))}`}>
          {Number(jogador.rating).toFixed(1)}
        </span>
      )}
    </div>
  );
  return <><button type="button" className="block w-full text-left" onClick={() => setOpen(true)} aria-label={`Estatísticas de ${jogador.player_name} nesta partida`}>{conteudo}</button>{open && <PlayerMatchCard player={jogador} onClose={() => setOpen(false)} />}</>;
}

function Escalacao({ titulo, formacao, jogadores }: { titulo: string; formacao: string | null; jogadores: PlayerMatchStatRow[] }) {
  const titulares = jogadores.filter((j) => j.is_starter).sort((a, b) => (a.jersey_number ?? 99) - (b.jersey_number ?? 99));
  const banco = jogadores.filter((j) => !j.is_starter).sort((a, b) => (a.jersey_number ?? 99) - (b.jersey_number ?? 99));

  return (
    <div>
      <div className="mb-3 flex items-center justify-between border-b border-stone-200 pb-2">
        <h4 className="font-serif text-base font-bold text-stone-900">{titulo}</h4>
        {formacao && <span className="font-mono text-xs text-stone-400">{formacao}</span>}
      </div>

      {titulares.length === 0 && banco.length === 0 && <p className="text-sm text-stone-400">Sem jogadores registrados.</p>}

      <div className="space-y-1">
        {titulares.map((j) => (
          <LinhaJogador key={j.id} jogador={j} />
        ))}
      </div>

      {banco.length > 0 && (
        <>
          <p className="mt-4 mb-1.5 text-[10px] font-bold tracking-widest text-stone-400 uppercase">Banco</p>
          <div className="space-y-1">
            {banco.map((j) => (
              <LinhaJogador key={j.id} jogador={j} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

/** Aba "Escalações": dois times lado a lado, titulares + banco, nota de cada jogador (quando a partida já foi disputada). */
export function MatchLineups({
  homeFormation, awayFormation, homeTeamName, awayTeamName, players,
}: {
  homeFormation: string | null;
  awayFormation: string | null;
  homeTeamName: string;
  awayTeamName: string;
  players: PlayerMatchStatRow[];
}) {
  if (players.length === 0) {
    return <p className="py-8 text-center text-stone-400">Escalação ainda não cadastrada para esta partida.</p>;
  }

  const casa = players.filter((p) => p.team === "home");
  const fora = players.filter((p) => p.team === "away");

  return (
    <div className="grid gap-8 sm:grid-cols-2">
      <Escalacao titulo={homeTeamName} formacao={homeFormation} jogadores={casa} />
      <Escalacao titulo={awayTeamName} formacao={awayFormation} jogadores={fora} />
    </div>
  );
}
