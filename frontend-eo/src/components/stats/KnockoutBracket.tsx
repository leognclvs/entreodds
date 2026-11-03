import { clsx } from "clsx";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import type { Bracket, BracketBlock, BracketParticipant, BracketTree, MatchListItem, TeamStanding } from "@/types/catalog";

/** Classificados de um grupo (fase de grupos que alimenta a chave). */
export interface GrupoClassificado {
  grupo: string;
  linhas: TeamStanding[];
}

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

const ROTULO_JOGO = ["Ida", "Volta"];

/** Placar de cada jogo do confronto (ida e volta), quando a partida está na lista de partidas da temporada. */
function Jogos({ bloco, jogos }: { bloco: BracketBlock; jogos: Map<string, MatchListItem> | undefined }) {
  if (!jogos || bloco.events.length === 0) return null;
  const lista = bloco.events.map((id) => jogos.get(id)).filter((m): m is MatchListItem => Boolean(m));
  if (lista.length === 0) return null;
  return (
    <ul className="border-t border-stone-100 px-3 py-1.5 text-xs text-stone-600">
      {lista.map((m, i) => (
        <li key={m.id}>
          <Link to={`/partidas/${m.id}`} className="flex items-center justify-between gap-2 hover:underline">
            <span className="text-stone-400">{lista.length > 1 ? (ROTULO_JOGO[i] ?? `Jogo ${i + 1}`) : "Jogo"}</span>
            <span className="truncate">
              {m.home_team_name} {m.status === "scheduled" ? "x" : `${m.home_score}–${m.away_score}`} {m.away_team_name}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Confronto({ bloco, jogos }: { bloco: BracketBlock; jogos?: Map<string, MatchListItem> }) {
  const [casa, fora] = bloco.participants;
  const jogoUnico = bloco.legs <= 1;
  return (
    <div className={clsx("w-64 border bg-paper", bloco.in_progress ? "border-red-500" : "border-stone-300")}>
      <Linha participante={casa} placar={bloco.aggregate?.home} decidido={bloco.finished} />
      <div className="border-t border-stone-100" />
      <Linha participante={fora} placar={bloco.aggregate?.away} decidido={bloco.finished} />
      <Jogos bloco={bloco} jogos={jogos} />
      <p className="border-t border-stone-100 px-3 py-1 text-[10px] tracking-wider text-stone-400 uppercase">
        {bloco.in_progress ? <span className="text-red-600">Ao vivo</span> : jogoUnico ? "Jogo único" : "Ida e volta · placar agregado"}
        {!bloco.finished && !bloco.in_progress && bloco.starts_at && ` · ${new Date(bloco.starts_at).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}`}
      </p>
    </div>
  );
}

function Arvore({ arvore, jogos }: { arvore: BracketTree; jogos?: Map<string, MatchListItem> }) {
  const fases = arvore.rounds.filter((r) => r.blocks.length > 0);
  return (
    <div className="-mx-4 overflow-x-auto px-4 pb-4 sm:mx-0 sm:px-0">
      <div className="flex min-w-max items-start gap-6">
        {fases.map((fase) => (
          <section key={fase.id} aria-label={fase.name}>
            <h4 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">
              {fase.name} <span className="font-normal text-stone-400">({fase.blocks.length})</span>
            </h4>
            <div className="space-y-3">
              {fase.blocks.map((bloco) => (
                <Confronto key={bloco.id ?? bloco.order} bloco={bloco} jogos={jogos} />
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}

/** Quem chegou à chave: os classificados de cada grupo, com o motivo (zona) e os pontos. */
function Classificados({ grupos }: { grupos: GrupoClassificado[] }) {
  return (
    <section className="mb-8">
      <h3 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">Classificados dos grupos</h3>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {grupos.map(({ grupo, linhas }) => (
          <div key={grupo} className="border border-stone-300 bg-paper">
            <p className="border-b border-stone-100 px-3 py-1.5 text-xs font-bold text-stone-700">{grupo}</p>
            {linhas.map((l) => (
              <div key={l.team_id ?? l.team_name} className="flex items-center gap-2 px-3 py-1.5 text-sm">
                <span className="w-4 text-xs text-stone-400">{l.position}</span>
                <TeamLogo name={l.team_name} logoUrl={l.team_logo ?? undefined} size={18} />
                <span className="min-w-0 flex-1 truncate font-semibold text-stone-900">{l.team_name}</span>
                <span className="font-mono text-xs tabular-nums text-stone-500">{l.points} pts</span>
              </div>
            ))}
            {linhas[0]?.zone_description && <p className="border-t border-stone-100 px-3 py-1 text-[10px] tracking-wider text-stone-400 uppercase">{linhas[0].zone_description}</p>}
          </div>
        ))}
      </div>
    </section>
  );
}

/** Chaveamento: classificados dos grupos (quando há) e uma ou mais chaves, uma coluna por fase, roláveis na horizontal. */
export function KnockoutBracket({ bracket, jogos, classificados }: { bracket: Bracket; jogos?: Map<string, MatchListItem>; classificados?: GrupoClassificado[] }) {
  const arvores = (bracket.trees?.length ? bracket.trees : [{ name: bracket.name, title: "", rounds: bracket.rounds }]).filter((t) => t.rounds.some((r) => r.blocks.length > 0));
  if (arvores.length === 0) return <p className="py-8 text-center text-stone-400">A chave ainda não foi definida.</p>;
  return (
    <div>
      {classificados && classificados.length > 0 && <Classificados grupos={classificados} />}
      <div className="space-y-8">
        {arvores.map((arvore) => (
          <section key={arvore.name || arvore.title}>
            {(arvores.length > 1 || arvore.title) && <h3 className="mb-3 font-serif text-lg font-bold text-stone-900">{arvore.title || arvore.name}</h3>}
            <Arvore arvore={arvore} jogos={jogos} />
          </section>
        ))}
      </div>
    </div>
  );
}
