import { clsx } from "clsx";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import type { Bracket, BracketBlock, BracketParticipant } from "@/types/catalog";

function Linha({ participante, placar, decidido }: { participante: BracketParticipant | undefined; placar: number | null | undefined; decidido: boolean }) {
  if (!participante) {
    return <div className="flex items-center gap-2 px-3 py-2 text-sm text-stone-400 italic">A definir</div>;
  }
  const venceu = decidido && participante.winner;
  const perdeu = decidido && !participante.winner;
  return (
    <div className={clsx("flex items-center gap-2 px-3 py-2 text-sm", venceu ? "font-bold text-stone-900" : perdeu ? "text-stone-400" : "text-stone-800")}>
      <TeamLogo name={participante.name} logoUrl={participante.logo ?? undefined} size={20} />
      <span className="min-w-0 flex-1 truncate">{participante.name}</span>
      {placar != null && <span className="font-mono tabular-nums">{placar}</span>}
    </div>
  );
}

function Confronto({ bloco }: { bloco: BracketBlock }) {
  const [casa, fora] = bloco.participants;
  const jogoUnico = bloco.legs <= 1;
  const primeiroJogo = bloco.events[0];
  const conteudo = (
    <div className={clsx("w-56 border bg-paper", bloco.in_progress ? "border-red-500" : "border-stone-300", primeiroJogo && "hover:border-stone-900")}>
      <Linha participante={casa} placar={bloco.aggregate?.home} decidido={bloco.finished} />
      <div className="border-t border-stone-100" />
      <Linha participante={fora} placar={bloco.aggregate?.away} decidido={bloco.finished} />
      <p className="border-t border-stone-100 px-3 py-1 text-[10px] tracking-wider text-stone-400 uppercase">
        {bloco.in_progress ? <span className="text-red-600">Ao vivo</span> : jogoUnico ? "Jogo único" : "Ida e volta · agregado"}
        {!bloco.finished && !bloco.in_progress && bloco.starts_at && ` · ${new Date(bloco.starts_at).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}`}
      </p>
    </div>
  );
  return primeiroJogo ? <Link to={`/partidas/${primeiroJogo}`}>{conteudo}</Link> : conteudo;
}

/** Chave de mata-mata: uma coluna por fase, na ordem da competição, rolável na horizontal. */
export function KnockoutBracket({ bracket }: { bracket: Bracket }) {
  const fases = bracket.rounds.filter((r) => r.blocks.length > 0);
  if (fases.length === 0) return <p className="py-8 text-center text-stone-400">A chave ainda não foi definida.</p>;
  return (
    <div className="-mx-4 overflow-x-auto px-4 pb-4 sm:mx-0 sm:px-0">
      <div className="flex min-w-max items-start gap-6">
        {fases.map((fase) => (
          <section key={fase.id} aria-label={fase.name}>
            <h3 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">
              {fase.name} <span className="font-normal text-stone-400">({fase.blocks.length})</span>
            </h3>
            <div className="space-y-3">
              {fase.blocks.map((bloco) => (
                <Confronto key={bloco.id ?? bloco.order} bloco={bloco} />
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
