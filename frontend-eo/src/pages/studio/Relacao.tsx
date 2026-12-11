import { LineChart } from "lucide-react";
import { useState } from "react";

import { api } from "@/lib/api";
import type { Choice } from "@/hooks/useStudio";
import {
  METRICAS_RANKING_JOGADOR, METRICAS_RANKING_TIME, corPerfil, formatarDataAte, formatarNumero, useRunner,
  type Config, type Profile, type RelacaoPerfil, type RelacaoResultado,
} from "./shared";
import { Aviso, ComoLer, Segmentado, Seletor, botao } from "./ui";

const DERIVADAS: Choice[] = [{ id: "points", name: "Pontos no jogo" }, { id: "goal_diff", name: "Saldo de gols" }];
const FORMAS = ["circle", "square", "triangle", "diamond"] as const;
const W = 520, H = 300, M = { l: 46, r: 10, t: 8, b: 40 };

const fmt = (v: number | null | undefined) => (v === null || v === undefined ? "—" : formatarNumero(v, 2));
const faixa = (ci: [number, number] | null) => (ci ? `${fmt(ci[0])} a ${fmt(ci[1])}` : "—");

function Marca({ x, y, forma, cor, raio = 5, titulo, vazado }: { x: number; y: number; forma: string; cor: string; raio?: number; titulo: string; vazado?: boolean }) {
  const p = { fill: vazado ? "none" : cor, stroke: cor, strokeWidth: 1.8, fillOpacity: 0.85 };
  return (
    <g>
      <title>{titulo}</title>
      {forma === "square" ? <rect x={x - raio} y={y - raio} width={raio * 2} height={raio * 2} {...p} />
        : forma === "triangle" ? <polygon points={`${x},${y - raio - 1} ${x + raio + 1},${y + raio} ${x - raio - 1},${y + raio}`} {...p} />
        : forma === "diamond" ? <polygon points={`${x},${y - raio - 1} ${x + raio + 1},${y} ${x},${y + raio + 1} ${x - raio - 1},${y}`} {...p} />
        : <circle cx={x} cy={y} r={raio} {...p} />}
    </g>
  );
}

interface Serie { nome: string; cor: string; forma: string; pontos: { x: number; y: number; rotulo: string; destaque?: boolean }[]; reta: { a: number; b: number; x0: number; x1: number } | null }

function Dispersao({ series, rx, ry }: { series: Serie[]; rx: string; ry: string }) {
  const todos = series.flatMap((s) => s.pontos);
  if (!todos.length) return <p className="text-sm text-stone-600">Nenhum jogo com as duas métricas neste recorte.</p>;
  const xs = todos.map((p) => p.x), ys = todos.map((p) => p.y);
  const lim = (v: number[]) => { const a = Math.min(...v), b = Math.max(...v), p = (b - a) * 0.08 || 1; return [a - p, b + p] as const; };
  const [x0, x1] = lim(xs), [y0, y1] = lim(ys);
  const sx = (v: number) => M.l + ((v - x0) / (x1 - x0)) * (W - M.l - M.r);
  const sy = (v: number) => H - M.b - ((v - y0) / (y1 - y0)) * (H - M.t - M.b);
  const marcas = (a: number, b: number) => Array.from({ length: 5 }, (_, i) => a + ((b - a) * i) / 4);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`Dispersão: ${rx} por ${ry}`}>
      {marcas(y0, y1).map((v) => (
        <g key={`y${v}`}>
          <line x1={M.l} x2={W - M.r} y1={sy(v)} y2={sy(v)} stroke="#e7e5e4" />
          <text x={M.l - 6} y={sy(v) + 4} textAnchor="end" fontSize="13" fill="#44403c">{formatarNumero(v, 1)}</text>
        </g>
      ))}
      {marcas(x0, x1).map((v) => (
        <text key={`x${v}`} x={sx(v)} y={H - M.b + 18} textAnchor="middle" fontSize="13" fill="#44403c">{formatarNumero(v, 1)}</text>
      ))}
      <line x1={M.l} x2={M.l} y1={M.t} y2={H - M.b} stroke="#a8a29e" />
      <line x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} stroke="#a8a29e" />
      <text x={(M.l + W - M.r) / 2} y={H - 4} textAnchor="middle" fontSize="13" fontWeight="600" fill="#1c1917">{rx}</text>
      <text transform={`translate(12 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle" fontSize="13" fontWeight="600" fill="#1c1917">{ry}</text>
      {series.map((s) => s.reta && (
        <line key={`r${s.nome}`} x1={sx(s.reta.x0)} y1={sy(s.reta.a + s.reta.b * s.reta.x0)} x2={sx(s.reta.x1)} y2={sy(s.reta.a + s.reta.b * s.reta.x1)}
          stroke={s.cor} strokeWidth="2" strokeDasharray="6 4" />
      ))}
      {series.map((s) => s.pontos.map((p, i) => (
        <Marca key={`${s.nome}${i}`} x={sx(p.x)} y={sy(p.y)} forma={s.forma} cor={s.cor} raio={p.destaque === false ? 3.5 : 5} vazado={false} titulo={`${p.rotulo} — ${rx}: ${fmt(p.x)}; ${ry}: ${fmt(p.y)}`} />
      )))}
    </svg>
  );
}

const BANDAS = [{ ate: 0.2, nome: "muito fraca" }, { ate: 0.4, nome: "fraca" }, { ate: 0.6, nome: "moderada" }, { ate: 0.8, nome: "forte" }, { ate: 1.01, nome: "muito forte" }];
const banda = (v: number) => BANDAS.findIndex((b) => Math.abs(v) < b.ate);

/** Frase de intensidade com a regra de incerteza (H49): IC95% com o zero = "sem relação clara"; IC em duas ou mais faixas = "intensidade incerta, de X a Y"; só numa faixa = adjetivo único. */
export function fraseRelacao(r: number, ci: [number, number] | null): string {
  if (!ci) return "Sem relação clara";
  const [lo, hi] = ci;
  if (lo <= 0 && hi >= 0) return "Sem relação clara";
  const sinal = r > 0 ? "positiva" : "negativa";
  const [b1, b2] = [banda(lo), banda(hi)].sort((a, b) => a - b);
  return b1 === b2 ? `Relação ${BANDAS[b1].nome} e ${sinal}` : `Relação ${sinal}, de intensidade incerta, de ${BANDAS[b1].nome} a ${BANDAS[b2].nome}`;
}

type Estat = { pearson: number | null; spearman: number | null; pearson_ci: [number, number] | null; spearman_ci: [number, number] | null; status: string; reason: string | null; n: number; low_precision: boolean; divergence: boolean };

/** Frase de intensidade e, logo abaixo, Pearson e Spearman com a faixa plausível (IC95%) numa mini-tabela. */
function Coeficientes({ r }: { r: Estat }) {
  if (r.status !== "ok" || r.pearson === null) return <p className="text-sm text-stone-700">Relação: <strong>—</strong>. {r.reason}</p>;
  return (
    <div>
      <p className="text-sm font-semibold">{fraseRelacao(r.pearson, r.pearson_ci)}</p>
      <table className="my-1 w-full text-sm">
        <tbody>
          <tr>
            <td className="h-7 border-b border-stone-200 pr-2" title="Mede o quanto as duas métricas sobem e descem juntas em linha reta (de −1 a +1).">Pearson (linha reta)</td>
            <td className="h-7 border-b border-stone-200 px-2 text-right font-semibold tabular-nums">{fmt(r.pearson)}</td>
            <td className="h-7 border-b border-stone-200 pl-2 text-[13px] text-stone-600 tabular-nums" title="Faixa plausível do valor verdadeiro, dado o tamanho da amostra (IC95%).">{faixa(r.pearson_ci)}</td>
          </tr>
          <tr>
            <td className="h-7 border-b border-stone-200 pr-2" title="Compara só a ordem dos valores; aguenta melhor valores extremos (de −1 a +1).">Spearman (ordem)</td>
            <td className="h-7 border-b border-stone-200 px-2 text-right font-semibold tabular-nums">{fmt(r.spearman)}</td>
            <td className="h-7 border-b border-stone-200 pl-2 text-[13px] text-stone-600 tabular-nums" title="Faixa plausível do valor verdadeiro, dado o tamanho da amostra (IC95%).">{faixa(r.spearman_ci)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function Avisos({ r, minimo }: { r: { status: string; n: number; low_precision: boolean; divergence: boolean }; minimo: number }) {
  return (
    <>
      {r.status === "poucos_pares" && <p className="text-[13px] font-semibold text-red-700">⚠ Apenas {r.n} pares: com menos de {minimo} a correlação não é calculada. O gráfico mostra os pontos.</p>}
      {r.status === "ok" && r.low_precision && <p className="text-[13px] text-amber-800">⚠ Baixa precisão: só {r.n} pares (menos de 30). Veja a faixa plausível.</p>}
      {r.status === "ok" && r.divergence && <p className="text-[13px] text-amber-800">⚠ Pearson e Spearman diferem em mais de 0,20: valores extremos estão puxando a conta.</p>}
    </>
  );
}

export function Relacao({ config, perfis, permitido }: { config: Config; perfis: Profile[]; permitido: boolean }) {
  const jogadores = config.kind === "players";
  const metricas: Choice[] = jogadores ? METRICAS_RANKING_JOGADOR : [...DERIVADAS, ...METRICAS_RANKING_TIME];
  const { busy, error, run } = useRunner();
  const [x, setX] = useState(jogadores ? "totalShots" : "expectedGoals");
  const [y, setY] = useState(jogadores ? "goals" : "goals_for");
  const [modo, setModo] = useState<"game" | "teams">("game");
  const [dados, setDados] = useState<RelacaoResultado | null>(null);
  const invalida = () => setDados(null);

  const calcular = () =>
    run(async () => {
      const corpo = { ...config, x_metric: x, y_metric: y, mode: modo };
      setDados((await api.post<RelacaoResultado>("/studio/correlation/", corpo)).data);
    });

  const series: Serie[] = !dados ? [] : dados.mode === "game"
    ? dados.profiles.map((p, k) => ({ nome: p.name, cor: corPerfil(k), forma: FORMAS[k % 4], pontos: p.points.map((pt) => ({ x: pt.x, y: pt.y, rotulo: pt.label })), reta: p.line }))
    : dados.league ? [
      { nome: "Outros times", cor: "#a8a29e", forma: "circle", pontos: dados.league.points.filter((p) => !p.selected).map((p) => ({ x: p.x, y: p.y, rotulo: p.label, destaque: false })), reta: dados.league.line },
      ...perfis.map((p, k) => ({ nome: p.name, cor: corPerfil(k), forma: FORMAS[k % 4], pontos: dados.league!.points.filter((pt) => pt.id === p.id).map((pt) => ({ x: pt.x, y: pt.y, rotulo: pt.label })), reta: null })),
    ] : [];
  const mecanica = dados?.mechanical ? dados.notes[1] : null;

  return (
    <section className="space-y-2 border-t border-stone-200 pt-3" aria-label="Relação entre métricas">
      <div className="flex flex-wrap items-end gap-x-3 gap-y-1">
        <h2 className="mr-2 text-base font-semibold">Relação entre métricas</h2>
        <div className="w-44"><Seletor rotulo="X (horizontal)" value={x} vazio="Escolha…" choices={metricas} onChange={(v) => { setX(v || x); invalida(); }} /></div>
        <div className="w-44"><Seletor rotulo="Y (vertical)" value={y} vazio="Escolha…" choices={metricas} onChange={(v) => { setY(v || y); invalida(); }} /></div>
        {!jogadores && (
          <div className="w-52"><Segmentado rotulo="Cada ponto é" value={modo} opcoes={[{ id: "game", nome: "Um jogo" }, { id: "teams", nome: "Um time" }]} onChange={(v) => { setModo(v); invalida(); }} /></div>
        )}
        <button className={botao} disabled={busy || !permitido || x === y || (modo === "teams" && !config.competition)} onClick={calcular}>
          <LineChart size={13} /> {busy ? "Calculando…" : "Calcular"}
        </button>
        {x === y && <span className="text-[13px] text-stone-600">Escolha duas métricas diferentes.</span>}
        {modo === "teams" && !config.competition && <span className="text-[13px] text-stone-600">“Um time” (média) precisa do campeonato escolhido nos filtros.</span>}
      </div>
      {error && <Aviso tipo="erro">{error}</Aviso>}

      {dados && (
        <div data-bloco="rel">
          <p className="text-[13px] text-stone-600" title="O Studio só enxerga o que já foi coletado.">
            {dados.x.label} × {dados.y.label} · {dados.mode === "game" ? "cada ponto é um jogo" : "cada ponto é a média de um time"} · dados até {formatarDataAte(dados.data_until)}
          </p>
          <div className="grid items-start gap-x-6 gap-y-2 md:grid-cols-[minmax(0,520px)_1fr]">
            <div>
              <Dispersao series={series} rx={dados.x.label} ry={dados.y.label} />
              <div className="flex flex-wrap gap-x-4 gap-y-0.5 text-[13px]">
                {series.filter((s) => s.pontos.length).map((s) => (
                  <span key={s.nome} className="inline-flex items-center gap-1.5">
                    <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden><Marca x={8} y={8} forma={s.forma} cor={s.cor} raio={5} titulo={s.nome} /></svg>{s.nome}
                  </span>
                ))}
                <span className="text-stone-600">– – reta de ajuste</span>
              </div>
            </div>
            <div className="space-y-2">
              {dados.mode === "game" ? dados.profiles.map((p: RelacaoPerfil, k) => (
                <div key={p.id} className={k > 0 ? "border-t border-stone-200 pt-2" : ""}>
                  {dados.profiles.length > 1 && <h3 className="text-sm font-semibold"><span style={{ color: corPerfil(k) }}>●</span> {p.name}</h3>}
                  <Coeficientes r={p} />
                  <p className="text-[13px] text-stone-600">
                    {p.pairs} jogos usados de {p.games}
                    {p.discarded > 0 && <span title={`${dados.x.label} em ${p.x_games} de ${p.games} jogos; ${dados.y.label} em ${p.y_games} de ${p.games}`}> · {p.discarded} descartados por falta de dado ({dados.x.label} em {p.x_games} de {p.games})</span>}
                    {p.status === "ok" && " · faixa = IC95%"}
                  </p>
                  <Avisos r={p} minimo={dados.min_pairs} />
                </div>
              )) : dados.league && (
                <div>
                  <Coeficientes r={dados.league} />
                  <p className="text-[13px] text-stone-600">
                    {dados.league.pairs} times usados de {dados.league.teams}
                    {dados.league.discarded > 0 && ` · ${dados.league.discarded} sem a métrica ou com menos de 5 jogos`}
                    {dados.league.status === "ok" && " · faixa = IC95%"}
                  </p>
                  <Avisos r={dados.league} minimo={dados.min_pairs} />
                </div>
              )}
              {mecanica && <p className="text-[13px] font-semibold text-red-700">⚠ {mecanica}</p>}
              <p className="text-[13px] text-stone-700">
                Correlação não é causa · testar muitos pares de métricas gera relações por acaso{dados.mode === "game" ? " · jogos seguidos de um time não são independentes" : ""}.
              </p>
              <ComoLer titulo="Como ler">
                {dados.notes.filter((_, i) => !(dados.mechanical && i === 1)).map((n) => <p key={n}>{n}</p>)}
                <p>A faixa plausível (IC95%) mostra onde o valor verdadeiro provavelmente está, dado o tamanho da amostra. Regra da frase: com o zero dentro da faixa, “sem relação clara”; cobrindo duas ou mais faixas de intensidade, “intensidade incerta”; cabendo numa faixa, um adjetivo único.</p>
                <p>Com menos de {dados.min_pairs} pares a correlação não é calculada; abaixo de {dados.low_precision_below}, a precisão é baixa.</p>
              </ComoLer>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
