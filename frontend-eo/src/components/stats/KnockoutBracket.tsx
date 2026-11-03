import { clsx } from "clsx";
import { createContext, useContext, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { formatDataBR } from "@/lib/format";
import type { Bracket, BracketBlock, BracketParticipant, BracketRound, BracketTree, MatchListItem } from "@/types/catalog";

type Jogos = Map<string, MatchListItem> | undefined;

const SLOT = 120; // altura (px) do espaço de um confronto na primeira coluna; cada coluna seguinte dobra
const SLOT_COMPACTO = SLOT; // preserva a mesma altura ao navegar entre fases
const GAP = 28; // espaço entre colunas, onde passam os conectores
const LARGURA = 344;
const LARGURA_COMPACTA = LARGURA; // todos os confrontos têm o mesmo tamanho
const ANIMACAO_MS = 320;
const TRANSICAO = `${ANIMACAO_MS}ms cubic-bezier(0.4, 0, 0.2, 1)`;
const ROTULO = ["Ida", "Volta"];

/** Time sob o mouse: todas as aparições dele na chave ganham destaque. */
const DestaqueContext = createContext<{ id: string | null; definir: (id: string | null) => void }>({ id: null, definir: () => {} });

/** Placar de um time em cada jogo do confronto (na ordem ida, volta). */
function placaresPorJogo(bloco: BracketBlock, participante: BracketParticipant | undefined, jogos: Jogos) {
  return Array.from({ length: bloco.legs > 1 ? Math.max(bloco.legs, bloco.events.length) : 0 }, (_, i) => {
    const id = bloco.events[i];
    const partida = id ? jogos?.get(id) : undefined;
    return { id, gols: !participante || !partida || partida.status === "scheduled" ? null : partida.home_team === participante.team_id ? partida.home_score : partida.away_score };
  });
}

/** Pênaltis de um time, se o confronto foi decidido nessa disputa. */
function penaltisDoTime(bloco: BracketBlock, participante: BracketParticipant | undefined, jogos: Jogos): number | null {
  if (!participante || !jogos) return null;
  for (const id of bloco.events) {
    const m = jogos.get(id);
    if (m && m.home_penalties != null && m.away_penalties != null) return m.home_team === participante.team_id ? m.home_penalties : m.away_penalties;
  }
  return null;
}

function Linha({ bloco, participante, placar, jogos }: { bloco: BracketBlock; participante: BracketParticipant | undefined; placar: number | null | undefined; jogos: Jogos }) {
  const { id: destaque, definir } = useContext(DestaqueContext);
  const altura = 38;
  if (!participante) return <div className="flex items-center gap-2.5 px-3 text-xs text-stone-400" style={{ height: altura }}><span className="h-5 w-5 rounded-full border border-dashed border-stone-300" />A definir</div>;
  const decidido = bloco.finished && bloco.participants.some(p => p.winner);
  const venceu = decidido && participante.winner;
  const perdeu = decidido && !participante.winner;
  const jogosDoTime = bloco.legs > 1 ? placaresPorJogo(bloco, participante, jogos) : [];
  const penaltis = penaltisDoTime(bloco, participante, jogos);
  // Sem agregado vindo da chave, soma os jogos já disputados (só quando todos têm placar).
  const soma = jogosDoTime.length > 0 && jogosDoTime.every((j) => j.gols !== null) ? jogosDoTime.reduce((total, j) => total + (j.gols ?? 0), 0) : null;
  const total = placar ?? soma;
  const marcado = destaque !== null && participante.team_id === destaque;
  return (
    <div
      onMouseEnter={() => definir(participante.team_id)}
      onMouseLeave={() => definir(null)}
      className={clsx("relative flex items-center gap-3 px-3 text-sm transition-colors", marcado ? "bg-stone-100" : venceu && "bg-stone-50", venceu ? "font-semibold text-stone-900" : perdeu ? "text-stone-500" : "text-stone-700")}
      style={{ height: altura, transition: "height 320ms cubic-bezier(0.4, 0, 0.2, 1), background-color 120ms" }}
    >
      {venceu && <span aria-hidden="true" className="absolute inset-y-1 left-0 w-0.5 rounded-r bg-emerald-600" />}
      <span className="flex min-w-0 flex-1 items-center gap-2"><span className="shrink-0"><TeamLogo name={participante.name} logoUrl={participante.logo ?? undefined} size={22} /></span><span className="truncate" title={participante.name}>{participante.name}</span></span>
      <span className="flex shrink-0 items-center gap-2">
      {jogosDoTime.map((j, i) => (
        j.id ? <Link key={j.id} to={`/partidas/${j.id}`} aria-label={`${participante.name}, ${ROTULO[i] ?? `jogo ${i + 1}`}: ${j.gols ?? "a disputar"}`} title={ROTULO[i] ?? `Jogo ${i + 1}`} className="w-8 shrink-0 rounded py-1 text-center font-mono text-[13px] font-normal text-stone-500 tabular-nums hover:bg-stone-200 hover:text-stone-900 focus-visible:outline-2 focus-visible:outline-stone-500">{j.gols ?? "–"}</Link> : <span key={i} className="w-8 shrink-0 text-center font-mono text-[13px] font-normal text-stone-300">–</span>
      ))}
      <span title={bloco.legs > 1 ? "Placar agregado" : "Placar"} className="flex w-12 shrink-0 justify-center border-l border-stone-200 pl-2"><span className={clsx("flex h-7 w-8 items-center justify-center rounded-md font-mono text-base tabular-nums", venceu ? "bg-stone-900 font-bold text-paper" : "bg-stone-100 text-stone-600")}>{total ?? "–"}</span></span>
      <span title={penaltis != null ? "Pênaltis" : undefined} aria-label={penaltis != null ? `${penaltis} pênaltis` : undefined} aria-hidden={penaltis == null} className="w-10 shrink-0 text-center font-mono text-xs font-normal text-stone-500 tabular-nums">{penaltis != null ? `(${penaltis})` : ""}</span>
      </span>
    </div>
  );
}

/** Confronto compacto: dois times, o placar de cada jogo (ida e volta) em cinza, o agregado em destaque e os pênaltis, se houve. */
function Confronto({ bloco, jogos, compacto }: { bloco: BracketBlock; jogos: Jogos; compacto: boolean }) {
  const [casa, fora] = bloco.participants;
  const unico = bloco.legs === 1 && bloco.events.length === 1 ? bloco.events[0] : null;
  const temPenaltis = penaltisDoTime(bloco, casa, jogos) !== null;
  const pernas = bloco.legs > 1 ? Math.max(bloco.legs, bloco.events.length) : 0;
  const caixa = (
    <div className={clsx("overflow-hidden rounded-xl border bg-paper shadow-[0_2px_6px_-3px_rgb(0_0_0/0.18)] transition-colors", bloco.in_progress ? "border-red-400" : "border-stone-200", unico && "hover:border-stone-400 hover:shadow-sm")} style={{ width: compacto ? LARGURA_COMPACTA : LARGURA, transition: `width ${TRANSICAO}` }}>
      <div className="flex h-7 items-center gap-3 border-b border-stone-100 px-3 text-[10px] font-medium uppercase tracking-wide text-stone-500">
        <span className={clsx("flex min-w-0 flex-1 items-center gap-1", bloco.in_progress && "text-red-600")}>
          {bloco.in_progress && <span aria-hidden="true" className="live-clock-pulse h-1 w-1 rounded-full bg-red-500" />}
          {bloco.in_progress ? "Ao vivo" : bloco.finished ? "Encerrado" : bloco.starts_at ? formatDataBR(bloco.starts_at) : "A disputar"}
        </span>
        <span className="flex shrink-0 items-center gap-2 text-[11px] tracking-normal">
          {Array.from({ length: pernas }, (_, i) => <span key={i} className="w-8 shrink-0 text-center">{ROTULO[i] ?? i + 1}</span>)}
          <span className="w-12 shrink-0 border-l border-stone-200 pl-2 text-center font-semibold text-stone-600">{pernas ? "Total" : "Placar"}</span>
          <span aria-hidden={!temPenaltis} className="w-10 shrink-0 text-center text-[10px]">{temPenaltis ? "Pên." : ""}</span>
        </span>
      </div>
      <Linha bloco={bloco} participante={casa} placar={bloco.aggregate?.home} jogos={jogos} />
      <div className="mx-3 border-t border-stone-100" />
      <Linha bloco={bloco} participante={fora} placar={bloco.aggregate?.away} jogos={jogos} />
    </div>
  );
  return unico ? <Link to={`/partidas/${unico}`} className="rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-stone-500" aria-label={`${casa?.name ?? "A definir"} contra ${fora?.name ?? "A definir"}`}>{caixa}</Link> : caixa;
}

/** Cada jogo da final em separado (ida e volta), com data, placar e pênaltis, e o campeão. */
function Final({ bloco, jogos }: { bloco: BracketBlock; jogos: Jogos }) {
  const partidas = bloco.events.map((id) => jogos?.get(id)).filter((m): m is MatchListItem => m !== undefined);
  const campeao = bloco.finished ? bloco.participants.find((p) => p.winner) : undefined;
  const decididaNosPenaltis = partidas.some((m) => m.home_penalties != null && m.away_penalties != null);
  return (
    <div className="w-full max-w-xl space-y-3">
      {partidas.map((m, i) => (
        <Link key={m.id} to={`/partidas/${m.id}`} className="block rounded-xl border border-stone-200 bg-paper px-4 py-3 shadow-[0_2px_6px_-3px_rgb(0_0_0/0.18)] transition-colors hover:border-stone-400">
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
          <p aria-hidden={m.home_penalties == null || m.away_penalties == null} className="mt-1 min-h-4 text-center text-xs text-stone-500">
            {m.home_penalties != null && m.away_penalties != null ? `Pênaltis: (${m.home_penalties}) x (${m.away_penalties})` : ""}
          </p>
        </Link>
      ))}
      {campeao && (
        <p className="flex items-center gap-2 border-t border-stone-300 pt-3 text-sm text-stone-600">
          <TeamLogo name={campeao.name} logoUrl={campeao.logo ?? undefined} size={20} />
          <span>
            <strong className="text-stone-900">{campeao.name}</strong> venceu
            {!decididaNosPenaltis && bloco.legs > 1 && bloco.aggregate ? ` (agregado ${bloco.aggregate.home}–${bloco.aggregate.away})` : ""}
            {decididaNosPenaltis ? " nos pênaltis" : ""}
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

  // Ao arrastar para a direita e revelar a 4ª fase visível, a primeira encolhe até sumir e o resto fica mais compacto;
  // ao voltar ao início da rolagem, tudo volta ao normal. As colunas continuam no DOM: só mudam largura, altura e opacidade
  // (transições de CSS), e a rolagem acompanha a coluna-âncora para o conteúdo não pular.
  const [ocultas, setOcultas] = useState(0);
  const rolagem = useRef<HTMLDivElement>(null);
  const cabecalho = useRef<HTMLDivElement>(null);
  const finalRef = useRef<HTMLElement>(null);
  const colunas = useRef<(HTMLElement | null)[]>([]);
  const animando = useRef(false);
  const pendente = useRef(false);
  const ultimoX = useRef(0);
  const maxOcultas = Math.max(0, aoLado.length - 3);
  const compacto = ocultas > 0;

  function travar(ms: number) {
    animando.current = true;
    window.setTimeout(() => {
      animando.current = false;
      if (rolagem.current) ultimoX.current = rolagem.current.scrollLeft;
    }, ms);
  }

  /** Mantém a coluna-âncora parada na tela enquanto as colunas ocultas encolhem. */
  function acompanhar(ancora: number, esquerda: number) {
    const el = rolagem.current;
    if (!el) return;
    animando.current = true;
    const inicio = performance.now();
    const passo = () => {
      const coluna = colunas.current[ancora];
      if (coluna) el.scrollLeft += coluna.getBoundingClientRect().left - el.getBoundingClientRect().left - esquerda;
      if (performance.now() - inicio < ANIMACAO_MS + 60) {
        requestAnimationFrame(passo);
      } else {
        animando.current = false;
        ultimoX.current = el.scrollLeft;
      }
    };
    requestAnimationFrame(passo);
  }

  function mudar(novas: number) {
    const el = rolagem.current;
    if (!el || novas === ocultas) return;
    const ancora = Math.max(ocultas, novas);
    const coluna = colunas.current[ancora];
    const esquerda = coluna ? coluna.getBoundingClientRect().left - el.getBoundingClientRect().left : 0;
    setOcultas(novas);
    if (novas > ocultas) acompanhar(ancora, esquerda);
    else {
      travar(ANIMACAO_MS + 60);
      el.scrollTo({ left: 0, behavior: "smooth" });
    }
  }

  /** Navegação por fase: oculta o que for preciso e leva a fase escolhida para o começo da área visível. */
  function irPara(k: number) {
    const el = rolagem.current;
    if (!el) return;
    const alvo = Math.min(Math.max(k - 2, 0), maxOcultas);
    const espera = alvo !== ocultas ? ANIMACAO_MS + 80 : 0;
    travar(espera + 700);
    if (alvo !== ocultas) {
      setOcultas(alvo);
    }
    window.setTimeout(() => {
      const coluna = colunas.current[k];
      if (!coluna || !rolagem.current) return;
      const base = rolagem.current;
      const esquerda = coluna.getBoundingClientRect().left - base.getBoundingClientRect().left + base.scrollLeft;
      base.scrollTo({ left: Math.max(0, esquerda - (alvo > 0 ? 36 : 0) - 16), behavior: "smooth" });
    }, espera);
  }

  function aoRolar() {
    // o cabeçalho fixo acompanha a rolagem horizontal a cada evento (barato)
    if (cabecalho.current && rolagem.current) cabecalho.current.style.transform = `translateX(${-rolagem.current.scrollLeft}px)`;
    // o resto roda uma vez por quadro, só medindo a 4ª coluna visível (sem forçar layout em todas)
    if (pendente.current || animando.current) return;
    pendente.current = true;
    requestAnimationFrame(() => {
      pendente.current = false;
      const el = rolagem.current;
      if (!el || animando.current) return;
      const x = el.scrollLeft;
      const delta = x - ultimoX.current;
      ultimoX.current = x;
      const quarta = colunas.current[ocultas + 3];
      if (ocultas < maxOcultas && x > 8 && quarta && quarta.getBoundingClientRect().left - el.getBoundingClientRect().left + 48 < el.clientWidth) {
        mudar(ocultas + 1);
      } else if (ocultas > 0 && x <= 8 && delta < 0) {
        mudar(0);
      }
    });
  }

  if (fases.length === 0) return null;
  const visiveis = aoLado.slice(ocultas);
  const ligada = conectavel(visiveis);
  const slotBase = compacto ? SLOT_COMPACTO : SLOT;
  const altura = (ligada ? visiveis[0].blocks.length : Math.max(...visiveis.map((f) => f.blocks.length), 0)) * slotBase;
  const largura = compacto ? LARGURA_COMPACTA : LARGURA;
  const estiloColuna = (oculta: boolean) => ({
    width: oculta ? 0 : largura,
    marginRight: oculta ? -GAP : 0,
    opacity: oculta ? 0 : 1,
    transition: `width ${TRANSICAO}, margin-right ${TRANSICAO}, opacity ${TRANSICAO}`,
  });

  return (
    <div className="space-y-8">
      {aoLado.length > 0 && (
        <div>
          {(aoLado.length > 1 || disputaFinal) && (
            <nav aria-label="Ir para a fase" className="mb-3 flex flex-wrap gap-1.5">
              {aoLado.map((fase, k) => (
                <button key={fase.id} type="button" onClick={() => irPara(k)} className="border border-stone-200 px-2.5 py-1 text-xs font-semibold text-stone-600 hover:border-stone-800 hover:text-stone-900">
                  {fase.name}
                </button>
              ))}
              {disputaFinal && (
                <button type="button" onClick={() => finalRef.current?.scrollIntoView({ behavior: "smooth", block: "center" })} className="border border-stone-200 px-2.5 py-1 text-xs font-semibold text-stone-600 hover:border-stone-800 hover:text-stone-900">
                  Final
                </button>
              )}
            </nav>
          )}

          {/* Títulos das fases: ficam fixos no topo ao rolar a página e acompanham a rolagem horizontal. */}
          <div className="sticky top-0 z-20 overflow-hidden border-b border-stone-200 bg-paper">
            <div ref={cabecalho} className="will-change-transform">
              <div className="flex min-w-max" style={{ gap: GAP, paddingLeft: compacto ? 36 : 0, transition: `padding-left ${TRANSICAO}` }}>
                {aoLado.map((fase, k) => (
                  <div key={fase.id} className="shrink-0 overflow-hidden py-2" style={estiloColuna(k < ocultas)}>
                    <h4 className="text-xs font-bold tracking-widest whitespace-nowrap text-stone-500 uppercase">{fase.name}</h4>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="relative">
            <button
              type="button"
              onClick={() => mudar(0)}
              title="Mostrar as primeiras fases"
              aria-hidden={!compacto}
              tabIndex={compacto ? 0 : -1}
              className="absolute top-3 bottom-4 left-0 z-10 w-7 border border-stone-200 bg-paper text-[10px] font-bold tracking-widest text-stone-400 uppercase hover:border-stone-900 hover:text-stone-900"
              style={{ opacity: compacto ? 1 : 0, pointerEvents: compacto ? "auto" : "none", transition: `opacity ${TRANSICAO}` }}
            >
              <span className="[writing-mode:vertical-rl]">‹ {aoLado.slice(0, ocultas).map((f) => f.name).join(" · ")}</span>
            </button>
            <div
              ref={rolagem}
              onScroll={aoRolar}
              onWheel={(e) => {
                if (ocultas > 0 && e.deltaX < 0 && (rolagem.current?.scrollLeft ?? 0) <= 0) mudar(0);
              }}
              className="overflow-x-auto pt-3 pb-4"
              style={{ scrollbarWidth: "thin" }}
            >
              <div className="flex min-w-max" style={{ gap: GAP, paddingLeft: compacto ? 36 : 0, transition: `padding-left ${TRANSICAO}` }}>
                {aoLado.map((fase, k) => {
                  const oculta = k < ocultas;
                  const coluna = k - ocultas;
                  const slot = oculta ? slotBase : ligada ? slotBase * 2 ** coluna : altura / fase.blocks.length;
                  return (
                    <section
                      key={fase.id}
                      aria-label={fase.name}
                      aria-hidden={oculta}
                      className={clsx("shrink-0", oculta && "overflow-hidden")}
                      ref={(el) => {
                        colunas.current[k] = el;
                      }}
                      style={{ ...estiloColuna(oculta), height: oculta ? altura : undefined }}
                    >
                      <div className="flex flex-col" style={{ height: altura, transition: `height ${TRANSICAO}` }}>
                        {fase.blocks.map((bloco, i) => (
                          <div key={bloco.id ?? bloco.order} className="relative flex items-center" style={{ height: slot, transition: `height ${TRANSICAO}` }}>
                            <Confronto bloco={bloco} jogos={jogos} compacto={compacto} />
                            {ligada && coluna > 0 && <span aria-hidden className="absolute top-1/2 border-t border-stone-300" style={{ left: -GAP / 2, width: GAP / 2 }} />}
                            {ligada && !oculta && coluna < visiveis.length - 1 && (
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
          </div>
        </div>
      )}
      {disputaFinal && (
        <section aria-label="Final" ref={finalRef}>
          {aoLado.length > 0 && <h4 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">Final</h4>}
          <Final bloco={ultima.blocks[0]} jogos={jogos} />
        </section>
      )}
    </div>
  );
}

/** Chaveamento: uma ou mais chaves (ex.: mata-mata e playoffs), em árvore com conectores; a final mostra cada jogo. */
export function KnockoutBracket({ bracket, jogos }: { bracket: Bracket; jogos?: Map<string, MatchListItem> }) {
  const [destaque, definir] = useState<string | null>(null);
  const arvores = (bracket.trees?.length ? bracket.trees : [{ name: bracket.name, title: "", rounds: bracket.rounds }]).filter((t) => t.rounds.some((r) => r.blocks.length > 0));
  if (arvores.length === 0) return <p className="py-8 text-center text-stone-400">A chave ainda não foi definida.</p>;
  return (
    <DestaqueContext.Provider value={{ id: destaque, definir }}>
      <div className="space-y-10">
        {arvores.map((arvore) => (
          <section key={arvore.name || arvore.title}>
            {(arvores.length > 1 || arvore.title) && <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">{arvore.title || arvore.name}</h3>}
            <Arvore arvore={arvore} jogos={jogos} />
          </section>
        ))}
      </div>
    </DestaqueContext.Provider>
  );
}
