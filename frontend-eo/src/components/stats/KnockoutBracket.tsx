import { clsx } from "clsx";
import { createContext, useContext, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { formatDataBR } from "@/lib/format";
import type { Bracket, BracketBlock, BracketParticipant, BracketRound, BracketTree, MatchListItem } from "@/types/catalog";

type Jogos = Map<string, MatchListItem> | undefined;

const SLOT = 68; // altura (px) do espaço de um confronto na primeira coluna; cada coluna seguinte dobra
const SLOT_COMPACTO = 54; // idem, quando as primeiras fases foram ocultadas
const GAP = 28; // espaço entre colunas, onde passam os conectores
const LARGURA = 224; // card normal
const LARGURA_COMPACTA = 192; // card compacto
const ANIMACAO_MS = 320;
const TRANSICAO = `${ANIMACAO_MS}ms cubic-bezier(0.4, 0, 0.2, 1)`;
const ROTULO = ["Ida", "Volta"];

/** Time sob o mouse: todas as aparições dele na chave ganham destaque. */
const DestaqueContext = createContext<{ id: string | null; definir: (id: string | null) => void }>({ id: null, definir: () => {} });

/** Placar de um time em cada jogo do confronto (na ordem ida, volta). */
function placaresPorJogo(bloco: BracketBlock, participante: BracketParticipant | undefined, jogos: Jogos) {
  if (!participante || !jogos) return [];
  return bloco.events
    .map((id) => jogos.get(id))
    .filter((m): m is MatchListItem => m !== undefined && m.status !== "scheduled")
    .map((m) => ({ id: m.id, gols: m.home_team === participante.team_id ? m.home_score : m.away_score }));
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

function Linha({ bloco, participante, placar, jogos, compacto, temPenaltis }: { bloco: BracketBlock; participante: BracketParticipant | undefined; placar: number | null | undefined; jogos: Jogos; compacto: boolean; temPenaltis: boolean }) {
  const { id: destaque, definir } = useContext(DestaqueContext);
  const altura = compacto ? 24 : 28;
  if (!participante) return <div className="flex items-center px-2 text-xs text-stone-400 italic" style={{ height: altura }}>A definir</div>;
  const venceu = bloco.finished && participante.winner;
  const perdeu = bloco.finished && !participante.winner;
  const jogosDoTime = bloco.legs > 1 ? placaresPorJogo(bloco, participante, jogos) : [];
  const penaltis = penaltisDoTime(bloco, participante, jogos);
  const marcado = destaque !== null && participante.team_id === destaque;
  return (
    <div
      onMouseEnter={() => definir(participante.team_id)}
      onMouseLeave={() => definir(null)}
      className={clsx("flex items-center gap-1.5 px-2 text-[13px] transition-colors", marcado && "bg-amber-100", venceu ? "font-bold text-stone-900" : perdeu ? "text-stone-400" : "text-stone-800")}
      style={{ height: altura, transition: "height 320ms cubic-bezier(0.4, 0, 0.2, 1), background-color 120ms" }}
    >
      <TeamLogo name={participante.name} logoUrl={participante.logo ?? undefined} size={16} />
      <span className="min-w-0 flex-1 truncate">{participante.name}</span>
      {jogosDoTime.map((j, i) => (
        <Link key={j.id} to={`/partidas/${j.id}`} title={ROTULO[i] ?? `Jogo ${i + 1}`} className="w-3 text-center font-mono text-[11px] font-normal text-stone-400 tabular-nums hover:text-stone-900">
          {j.gols}
        </Link>
      ))}
      <span className="w-5 text-right font-mono tabular-nums">{placar ?? ""}</span>
      {temPenaltis && (
        <span title="Pênaltis" className="w-6 text-left font-mono text-[10px] font-normal text-stone-500 tabular-nums">
          {penaltis != null ? `(${penaltis})` : ""}
        </span>
      )}
    </div>
  );
}

/** Confronto compacto: dois times, o placar de cada jogo (ida e volta) em cinza, o agregado em destaque e os pênaltis, se houve. */
function Confronto({ bloco, jogos, compacto }: { bloco: BracketBlock; jogos: Jogos; compacto: boolean }) {
  const [casa, fora] = bloco.participants;
  const unico = bloco.events.length === 1 ? bloco.events[0] : null;
  const temPenaltis = penaltisDoTime(bloco, casa, jogos) !== null;
  const caixa = (
    <div className={clsx("border bg-paper", bloco.in_progress ? "border-red-500" : "border-stone-300", unico && "hover:border-stone-900")} style={{ width: compacto ? LARGURA_COMPACTA : LARGURA, transition: `width ${TRANSICAO}` }}>
      <Linha bloco={bloco} participante={casa} placar={bloco.aggregate?.home} jogos={jogos} compacto={compacto} temPenaltis={temPenaltis} />
      <div className="border-t border-stone-100" />
      <Linha bloco={bloco} participante={fora} placar={bloco.aggregate?.away} jogos={jogos} compacto={compacto} temPenaltis={temPenaltis} />
    </div>
  );
  return unico ? <Link to={`/partidas/${unico}`}>{caixa}</Link> : caixa;
}

/** Cada jogo da final em separado (ida e volta), com data, placar e pênaltis, e o campeão. */
function Final({ bloco, jogos }: { bloco: BracketBlock; jogos: Jogos }) {
  const partidas = bloco.events.map((id) => jogos?.get(id)).filter((m): m is MatchListItem => m !== undefined);
  const campeao = bloco.finished ? bloco.participants.find((p) => p.winner) : undefined;
  const decididaNosPenaltis = partidas.some((m) => m.home_penalties != null && m.away_penalties != null);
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
          {m.home_penalties != null && m.away_penalties != null && (
            <p className="mt-1 text-center text-xs text-stone-500">
              Pênaltis: {m.home_penalties} x {m.away_penalties}
            </p>
          )}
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
