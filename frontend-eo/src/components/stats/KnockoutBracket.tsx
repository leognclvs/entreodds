import { clsx } from "clsx";
import { useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { formatDataBR } from "@/lib/format";
import type { Bracket, BracketBlock, BracketParticipant, BracketRound, BracketTree, MatchListItem } from "@/types/catalog";

type Jogos = Map<string, MatchListItem> | undefined;

const SLOT = 68; // altura (px) do espaço de um confronto na primeira coluna; cada coluna seguinte dobra
const SLOT_COMPACTO = 54; // idem, quando as primeiras fases foram ocultadas
const GAP = 28; // espaço entre colunas, onde passam os conectores
const ROTULO = ["Ida", "Volta"];

/** Placar de um time em cada jogo do confronto (na ordem ida, volta). */
function placaresPorJogo(bloco: BracketBlock, participante: BracketParticipant | undefined, jogos: Jogos) {
  if (!participante || !jogos) return [];
  return bloco.events
    .map((id) => jogos.get(id))
    .filter((m): m is MatchListItem => m !== undefined && m.status !== "scheduled")
    .map((m) => ({ id: m.id, gols: m.home_team === participante.team_id ? m.home_score : m.away_score }));
}

function Linha({ bloco, participante, placar, jogos, compacto }: { bloco: BracketBlock; participante: BracketParticipant | undefined; placar: number | null | undefined; jogos: Jogos; compacto: boolean }) {
  const altura = compacto ? "h-6" : "h-7";
  if (!participante) return <div className={clsx("flex items-center px-2 text-xs text-stone-400 italic", altura)}>A definir</div>;
  const venceu = bloco.finished && participante.winner;
  const perdeu = bloco.finished && !participante.winner;
  const jogosDoTime = bloco.legs > 1 ? placaresPorJogo(bloco, participante, jogos) : [];
  return (
    <div className={clsx("flex items-center gap-1.5 px-2 text-[13px]", altura, venceu ? "font-bold text-stone-900" : perdeu ? "text-stone-400" : "text-stone-800")}>
      <TeamLogo name={participante.name} logoUrl={participante.logo ?? undefined} size={16} />
      <span className="min-w-0 flex-1 truncate">{participante.name}</span>
      {jogosDoTime.map((j, i) => (
        <Link key={j.id} to={`/partidas/${j.id}`} title={ROTULO[i] ?? `Jogo ${i + 1}`} className="w-3 text-center font-mono text-[11px] font-normal text-stone-400 tabular-nums hover:text-stone-900">
          {j.gols}
        </Link>
      ))}
      <span className="w-5 text-right font-mono tabular-nums">{placar ?? ""}</span>
    </div>
  );
}

/** Confronto compacto: dois times, o placar de cada jogo (ida e volta) em cinza e o agregado em destaque. */
function Confronto({ bloco, jogos, compacto }: { bloco: BracketBlock; jogos: Jogos; compacto: boolean }) {
  const [casa, fora] = bloco.participants;
  const unico = bloco.events.length === 1 ? bloco.events[0] : null;
  const caixa = (
    <div className={clsx(compacto ? "w-48" : "w-56", "border bg-paper", bloco.in_progress ? "border-red-500" : "border-stone-300", unico && "hover:border-stone-900")}>
      <Linha bloco={bloco} participante={casa} placar={bloco.aggregate?.home} jogos={jogos} compacto={compacto} />
      <div className="border-t border-stone-100" />
      <Linha bloco={bloco} participante={fora} placar={bloco.aggregate?.away} jogos={jogos} compacto={compacto} />
    </div>
  );
  return unico ? <Link to={`/partidas/${unico}`}>{caixa}</Link> : caixa;
}

/** Cada jogo da final em separado (ida e volta), com data e placar, e o campeão pelo agregado. */
function Final({ bloco, jogos }: { bloco: BracketBlock; jogos: Jogos }) {
  const partidas = bloco.events.map((id) => jogos?.get(id)).filter((m): m is MatchListItem => m !== undefined);
  const campeao = bloco.finished ? bloco.participants.find((p) => p.winner) : undefined;
  return (
    <div className="w-full max-w-xl space-y-3">
      {partidas.map((m, i) => (
        <Link key={m.id} to={`/partidas/${m.id}`} className="block border border-stone-300 bg-paper px-4 py-3 hover:border-stone-900">
          <p className="mb-2 flex justify-between text-[10px] font-bold tracking-widest text-stone-400 uppercase">
            <span>{partidas.length > 1 ? (ROTULO[i] ?? `Jogo ${i + 1}`) : "Jogo único"}</span>
            <span>{formatDataBR(m.date)}</span>
          </p>
          <div className="flex items-center gap-3 text-sm">
            <TeamLogo name={m.home_team_name} logoUrl={m.home_team_logo ?? undefined} size={24} />
            <span className="min-w-0 flex-1 truncate font-semibold text-stone-900">{m.home_team_name}</span>
            <span className="font-mono text-lg font-bold tabular-nums">{m.status === "scheduled" ? "–" : m.home_score}</span>
            <span className="text-stone-300">x</span>
            <span className="font-mono text-lg font-bold tabular-nums">{m.status === "scheduled" ? "–" : m.away_score}</span>
            <span className="min-w-0 flex-1 truncate text-right font-semibold text-stone-900">{m.away_team_name}</span>
            <TeamLogo name={m.away_team_name} logoUrl={m.away_team_logo ?? undefined} size={24} />
          </div>
        </Link>
      ))}
      {campeao && (
        <p className="flex items-center gap-2 border-t border-stone-300 pt-3 text-sm text-stone-600">
          <TeamLogo name={campeao.name} logoUrl={campeao.logo ?? undefined} size={20} />
          <span>
            <strong className="text-stone-900">{campeao.name}</strong> venceu
            {bloco.legs > 1 && bloco.aggregate ? ` (agregado ${bloco.aggregate.home}–${bloco.aggregate.away})` : ""}
          </span>
        </p>
      )}
    </div>
  );
}

/** A chave só ganha conectores quando cada fase tem metade dos confrontos da anterior (potências de dois). */
function conectavel(fases: BracketRound[]) {
  return fases.length > 1 && fases.every((f, i) => i === 0 || f.blocks.length * 2 === fases[i - 1].blocks.length);
}

function Arvore({ arvore, jogos }: { arvore: BracketTree; jogos: Jogos }) {
  const fases = arvore.rounds.filter((r) => r.blocks.length > 0);
  const ultima = fases[fases.length - 1];
  const disputaFinal = Boolean(ultima) && ultima.blocks.length === 1 && /^final$/i.test(ultima.name);
  const aoLado = disputaFinal ? fases.slice(0, -1) : fases;

  // Ao arrastar para a direita e revelar a 4ª fase visível, a primeira some e o resto fica mais compacto;
  // ao voltar ao início da rolagem, tudo volta ao normal.
  const [ocultas, setOcultas] = useState(0);
  const rolagem = useRef<HTMLDivElement>(null);
  const colunas = useRef<(HTMLElement | null)[]>([]);
  const ajuste = useRef<number | null>(null);
  const ultimoX = useRef(0);
  const maxOcultas = Math.max(0, aoLado.length - 3);
  const compacto = ocultas > 0;
  const visiveis = aoLado.slice(ocultas);
  const larguraColuna = compacto ? 192 : 224;

  useLayoutEffect(() => {
    const el = rolagem.current;
    if (el && ajuste.current !== null) {
      el.scrollLeft = ajuste.current;
      ultimoX.current = el.scrollLeft;
      ajuste.current = null;
    }
  }, [ocultas]);

  function restaurar() {
    if (ocultas === 0) return;
    ajuste.current = 0;
    setOcultas(0);
  }

  function aoRolar() {
    const el = rolagem.current;
    if (!el) return;
    const x = el.scrollLeft;
    const delta = x - ultimoX.current;
    ultimoX.current = x;
    const borda = el.getBoundingClientRect().left;
    let ultimaVisivel = ocultas;
    colunas.current.forEach((coluna, k) => {
      if (coluna && k >= ocultas && coluna.getBoundingClientRect().left - borda + 48 < el.clientWidth) ultimaVisivel = k;
    });
    if (x > 8 && ultimaVisivel - ocultas >= 3 && ocultas < maxOcultas) {
      ajuste.current = Math.max(0, x - (larguraColuna + GAP) + 36);
      setOcultas(ocultas + 1);
    } else if (ocultas > 0 && x <= 8 && delta < 0) {
      restaurar();
    }
  }

  if (fases.length === 0) return null;
  const ligada = conectavel(visiveis);
  const slotBase = compacto ? SLOT_COMPACTO : SLOT;
  const altura = (ligada ? visiveis[0].blocks.length : Math.max(...visiveis.map((f) => f.blocks.length), 0)) * slotBase;

  return (
    <div className="space-y-8">
      {aoLado.length > 0 && (
        <div
          ref={rolagem}
          onScroll={aoRolar}
          onWheel={(e) => {
            if (ocultas > 0 && e.deltaX < 0 && (rolagem.current?.scrollLeft ?? 0) <= 0) restaurar();
          }}
          className="-mx-4 overflow-x-auto px-4 pb-4 sm:mx-0 sm:px-0"
        >
          <div className="flex min-w-max" style={{ gap: GAP }}>
            {compacto && (
              <button
                type="button"
                onClick={restaurar}
                title="Mostrar as primeiras fases"
                className="w-7 shrink-0 self-stretch border border-stone-200 text-[10px] font-bold tracking-widest text-stone-400 uppercase hover:border-stone-900 hover:text-stone-900"
              >
                <span className="[writing-mode:vertical-rl]">‹ {aoLado.slice(0, ocultas).map((f) => f.name).join(" · ")}</span>
              </button>
            )}
            {visiveis.map((fase, coluna) => {
              const slot = ligada ? slotBase * 2 ** coluna : altura / fase.blocks.length;
              return (
                <section
                  key={fase.id}
                  aria-label={fase.name}
                  className="shrink-0"
                  ref={(el) => {
                    colunas.current[ocultas + coluna] = el;
                  }}
                >
                  <h4 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">
                    {fase.name} <span className="font-normal text-stone-400">· {fase.blocks.length} {fase.blocks.length === 1 ? "confronto" : "confrontos"}</span>
                  </h4>
                  <div className="flex flex-col" style={{ height: altura }}>
                    {fase.blocks.map((bloco, i) => (
                      <div key={bloco.id ?? bloco.order} className="relative flex items-center" style={{ height: slot }}>
                        <Confronto bloco={bloco} jogos={jogos} compacto={compacto} />
                        {ligada && coluna > 0 && <span aria-hidden className="absolute top-1/2 border-t border-stone-300" style={{ left: -GAP / 2, width: GAP / 2 }} />}
                        {ligada && coluna < visiveis.length - 1 && (
                          <>
                            <span aria-hidden className="absolute top-1/2 border-t border-stone-300" style={{ right: -GAP / 2, width: GAP / 2 }} />
                            <span
                              aria-hidden
                              className="absolute border-l border-stone-300"
                              style={{ right: -GAP / 2, height: "50%", ...(i % 2 === 0 ? { top: "50%" } : { bottom: "50%" }) }}
                            />
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        </div>
      )}
      {disputaFinal && (
        <section aria-label="Final">
          {aoLado.length > 0 && <h4 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">Final</h4>}
          <Final bloco={ultima.blocks[0]} jogos={jogos} />
        </section>
      )}
    </div>
  );
}

/** Chaveamento: uma ou mais chaves (ex.: mata-mata e playoffs de acesso), em árvore com conectores; a final mostra cada jogo. */
export function KnockoutBracket({ bracket, jogos }: { bracket: Bracket; jogos?: Map<string, MatchListItem> }) {
  const arvores = (bracket.trees?.length ? bracket.trees : [{ name: bracket.name, title: "", rounds: bracket.rounds }]).filter((t) => t.rounds.some((r) => r.blocks.length > 0));
  if (arvores.length === 0) return <p className="py-8 text-center text-stone-400">A chave ainda não foi definida.</p>;
  return (
    <div className="space-y-10">
      {arvores.map((arvore) => (
        <section key={arvore.name || arvore.title}>
          {(arvores.length > 1 || arvore.title) && <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">{arvore.title || arvore.name}</h3>}
          <Arvore arvore={arvore} jogos={jogos} />
        </section>
      ))}
    </div>
  );
}
