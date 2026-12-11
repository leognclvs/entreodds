import { useQueryClient } from "@tanstack/react-query";
import { BarChart3, Download, Save, Search, X } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { useStudioOptions, type Choice } from "@/hooks/useStudio";
import {
  INITIAL, METRICAS_CAMPEONATO, METRICAS_JOGADOR, METRICAS_TIME, corPerfil, metricaInicial, formatarNumero, formatarDataAte, nomeMetrica, useRunner,
  type AnalysisResult, type Config, type MetricaComparada, type Profile,
} from "./shared";
import { TabelaSequencias } from "./Destaques";
import { Relacao } from "./Relacao";
import { Aviso, Campo, ComoLer, Grupo, Segmentado, Seletor, Vazio, botao, botaoPrimario, controle } from "./ui";

/** Gráfico das médias móveis de todos os perfis, no mesmo eixo, com os valores de cada jogo ao fundo. */
function GraficoSerie({ profiles, rotulo }: { profiles: Profile[]; rotulo: string }) {
  const largura = 600, altura = 220, esq = 44, dir = 12, topo = 12, base = 28;
  const valores = profiles.flatMap((p) => p.series.flatMap((s) => [s.value, s.moving_average])).filter((v): v is number => v !== null);
  if (!valores.length) return <p className="text-sm text-stone-600">Sem observações para esta métrica.</p>;
  const minimo = valores.reduce((min, value) => Math.min(min, value), 0);
  const maximo = valores.reduce((max, value) => Math.max(max, value), minimo + 1);
  const jogos = Math.max(...profiles.map((p) => p.series.length), 1);
  const x = (i: number) => esq + ((largura - esq - dir) * i) / Math.max(1, jogos - 1);
  const y = (v: number) => topo + (altura - topo - base) * (1 - (v - minimo) / (maximo - minimo));
  const marcas = [0, 0.25, 0.5, 0.75, 1].map((f) => minimo + (maximo - minimo) * f);

  return (
    <figure>
      <svg viewBox={`0 0 ${largura} ${altura}`} className="w-full" role="img" aria-label={`Média móvel de ${rotulo} por jogo, comparando ${profiles.map((p) => p.name).join(", ")}`}>
        {marcas.map((m) => (
          <g key={m}>
            <line x1={esq} x2={largura - dir} y1={y(m)} y2={y(m)} stroke="currentColor" className="text-stone-200" strokeDasharray={m === minimo ? undefined : "3 3"} />
            <text x={esq - 6} y={y(m) + 3} textAnchor="end" fontSize="13" fill="currentColor" className="text-stone-600">{formatarNumero(m, 1)}</text>
          </g>
        ))}
        {profiles.map((p, k) => (
          <g key={p.id}>
            {p.series.map((s, i) => s.value !== null && (
              <circle key={i} cx={x(i)} cy={y(s.value)} r="2.5" fill={corPerfil(k)} opacity="0.3">
                <title>{`${p.name} · ${new Date(s.date).toLocaleDateString("pt-BR")}: ${formatarNumero(s.value)}`}</title>
              </circle>
            ))}
            <path
              fill="none"
              stroke={corPerfil(k)}
              strokeWidth="2.5"
              strokeLinejoin="round"
              d={p.series.reduce((d, s, i) => {
                if (s.moving_average === null) return d;
                const anterior = i > 0 && p.series[i - 1].moving_average !== null;
                return `${d}${anterior ? "L" : "M"}${x(i).toFixed(1)} ${y(s.moving_average).toFixed(1)}`;
              }, "")}
            />
          </g>
        ))}
        <text x={esq} y={altura - 8} fontSize="13" fill="currentColor" className="text-stone-600">jogo mais antigo</text>
        <text x={largura - dir} y={altura - 8} textAnchor="end" fontSize="13" fill="currentColor" className="text-stone-600">mais recente</text>
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-stone-600">
        {profiles.map((p, k) => (
          <span key={p.id} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4" style={{ background: corPerfil(k) }} />
            {p.name}
          </span>
        ))}
        <span>Linha: média móvel · Pontos: valor em cada jogo</span>
      </figcaption>
    </figure>
  );
}

const sinal = (valor: number) => `${valor > 0 ? "+" : ""}${formatarNumero(valor, 2)}`;

/** Posição entre os pares, em português: "o melhor de 20 times", "2º melhor de 20", "empatado em 7º"; métrica neutra: "3º de 20 times" (do maior para o menor). */
function textoPosicao(m: MetricaComparada, rotuloPares: string): string {
  const n = m.peers ?? 0;
  const pos = m.position ?? 0;
  if (m.tie) return `empatado em ${pos}º`;
  if (m.direction === "neutral") return `${pos}º de ${n} ${rotuloPares}`;
  return pos === 1 ? `o melhor de ${n} ${rotuloPares}` : `${pos}º melhor de ${n}`;
}

/** Tom da posição: terço de cima, terço de baixo ou neutro. A cor sempre vem com símbolo (▲ ▼ ●) e texto. */
function tomPosicao(m: MetricaComparada): "bom" | "fraco" | "neutro" {
  if (m.direction === "neutral" || !m.position || !m.peers) return "neutro";
  return m.position <= m.peers / 3 ? "bom" : m.position > (2 * m.peers) / 3 ? "fraco" : "neutro";
}
const TOM_TEXTO = { bom: "text-emerald-800", fraco: "text-red-700", neutro: "text-stone-700" } as const;
const TOM_SIMBOLO = { bom: "▲", fraco: "▼", neutro: "●" } as const;

/** Detalhes técnicos da comparação (média da liga, σ, z, percentil, IC95%, base): ao passar o mouse. */
function dicaComparacao(m: MetricaComparada, rotuloPares: string): string {
  const cobertura = m.absent_rule === "zero" ? `${m.samples} de ${m.games} jogos com estatísticas (contagem ausente = 0)` : `${m.samples} de ${m.games} jogos com esta métrica`;
  if (m.status !== "ok") return cobertura;
  return [
    `Média dos ${rotuloPares} da liga: ${formatarNumero(m.peer_mean, 2)}`,
    `Variação típica entre eles (σ): ${formatarNumero(m.peer_sd, 2)}`,
    m.z === null || m.z === undefined ? "Distância da média (z): indisponível (os pares têm o mesmo valor)" : `Distância da média (z): ${sinal(m.z)} desvios, ${m.z > 0 ? "acima" : "abaixo"} da média`,
    `Percentil: ${formatarNumero(m.percentile, 1)} (posição de 0 a 100; empate conta meio)`,
    m.ci95 ? `Faixa plausível da média (IC95%): ${formatarNumero(m.ci95[0], 2)} a ${formatarNumero(m.ci95[1], 2)}` : "",
    m.direction === "lower" ? "Nesta métrica, menos é melhor: a posição conta do menor valor." : m.direction === "neutral" ? "Métrica sem “melhor”: a posição vai do maior para o menor valor." : "",
    `Base: ${cobertura}`,
  ].filter(Boolean).join("\n");
}

/** Texto curto para quando não há comparação confiável. */
const MOTIVO: Record<string, string> = { amostra_insuficiente: "poucos jogos", cobertura_baixa: "dado em poucos jogos", grupo_pequeno: "grupo pequeno", sem_variacao: "sem variação" };

const th = "border-b border-stone-900 px-2 py-1.5 text-left text-[13px] font-semibold text-stone-600";
const td = "h-8 border-b border-stone-200 px-2 whitespace-nowrap tabular-nums";

/** Tabela única: valor e posição entre os pares por perfil. Detalhes técnicos ao passar o mouse. */
function TabelaComparativa({ profiles, kind }: { profiles: Profile[]; kind: string }) {
  const [modo, setModo] = useState<"average" | "total" | "liga">("liga");
  const chaves = Array.from(new Map(profiles.flatMap((p) => p.metrics).map((m) => [m.key, m])).entries());
  const liga = modo === "liga";
  const valorModo = modo === "total" ? "total" : "average";
  const rotuloPares = kind === "players" ? "jogadores" : kind === "competitions" ? "campeonatos" : "times";
  const grupo = profiles.find((p) => p.comparison?.available);
  const indisponiveis = profiles.filter((p) => p.comparison && !p.comparison.available);
  const nPares = grupo?.comparison?.metrics ? Object.values(grupo.comparison.metrics).find((m) => m.peers)?.peers : undefined;
  return (
    <div className="space-y-1" data-bloco="tabela">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-base font-semibold">{liga ? "Comparação com a liga" : "Valores por perfil"}</h2>
        <span className="flex-1" />
        <div className="w-56">
          <Segmentado rotulo="" value={modo} opcoes={[{ id: "average", nome: "Média" }, { id: "total", nome: "Total" }, { id: "liga", nome: "Liga" }]} onChange={setModo} />
        </div>
      </div>
      <p className="text-[13px] text-stone-600">
        {liga
          ? `Posição entre ${nPares ? `os ${nPares}` : "os"} ${rotuloPares} do mesmo recorte · ▲ terço de cima · ▼ terço de baixo · onde menos é melhor, conta do menor valor · detalhes ao passar o mouse`
          : modo === "total" ? "Total no recorte, por perfil." : "Média por jogo, por perfil."}
      </p>
      {indisponiveis.map((p) => <p key={p.id} className="text-[13px] text-amber-800">{p.name}: {p.comparison?.reason}</p>)}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>Métrica</th>
              {profiles.map((p, k) => (
                <th key={p.id} className={th} colSpan={liga ? 2 : 1} title={p.context}>
                  <span style={{ color: corPerfil(k) }}>●</span> {p.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {chaves.map(([key, m0]) => {
              const medias = profiles.map((p) => p.metrics.find((m) => m.key === key)?.[valorModo] ?? null);
              const maior = !liga && profiles.length > 1 ? Math.max(...medias.filter((v): v is number => v !== null)) : null;
              const unidade = m0.unit === "%" || m0.label.includes("(%)") ? (m0.label.includes("(%)") ? "" : "%") : modo === "total" ? "no recorte" : "por jogo";
              return (
                <tr key={key}>
                  <td className={td}>{m0.label} {unidade && <span className="text-[13px] text-stone-600">{unidade}</span>}</td>
                  {liga
                    ? profiles.map((p) => {
                        const m = p.comparison?.available ? p.comparison.metrics[key] : undefined;
                        if (!m) return [<td key={`${p.id}v`} className={`${td} text-right text-stone-600`}>—</td>, <td key={`${p.id}p`} className={td} />];
                        if (m.status !== "ok") {
                          return [
                            <td key={`${p.id}v`} className={`${td} text-right text-stone-600`} title={dicaComparacao(m, rotuloPares)}>—</td>,
                            <td key={`${p.id}p`} className={`${td} text-[13px] text-stone-600`} title={dicaComparacao(m, rotuloPares)}>{MOTIVO[m.status] ?? m.status}</td>,
                          ];
                        }
                        const tom = tomPosicao(m);
                        const dica = dicaComparacao(m, rotuloPares);
                        return [
                          <td key={`${p.id}v`} className={`${td} text-right font-semibold`} title={dica}>{formatarNumero(m.value, 2)}</td>,
                          <td key={`${p.id}p`} className={`${td} ${TOM_TEXTO[tom]}`} title={dica}>
                            {TOM_SIMBOLO[tom]} {textoPosicao(m, rotuloPares)}
                            {m.small_sample && <span className="ml-1 text-[13px] text-amber-800" title="Menos de 10 jogos com esta métrica: a média é instável.">(amostra pequena)</span>}
                          </td>,
                        ];
                      })
                    : medias.map((v, i) => (
                        <td key={i} className={`${td} ${v !== null && v === maior ? "font-semibold text-stone-900" : "text-stone-700"}`}>{formatarNumero(v)}</td>
                      ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

interface Props {
  config: Config;
  setConfig: (c: Config) => void;
  names: Record<string, string>;
  setNames: (fn: (n: Record<string, string>) => Record<string, string>) => void;
  can: (key: string) => boolean;
  owner: unknown;
}

export function Comparador({ config, setConfig, names, setNames, can, owner }: Props) {
  const client = useQueryClient();
  const { busy, error, message, setMessage, run } = useRunner();
  const [busca, setBusca] = useState("");

  const [resultado, setResultado] = useState<AnalysisResult | null>(null);
  const [titulo, setTitulo] = useState("");
  const [buscaAdversario, setBuscaAdversario] = useState("");
  const filtros = { competition: config.competition, season: config.season, competition_type: config.competition_type };
  const catalogo = useStudioOptions(config.kind, "", "", "", filtros);
  const opcoes = useStudioOptions(config.kind, busca, "", "", filtros);
  const adversarios = useStudioOptions("teams", buscaAdversario, "", "", filtros);
  const jogadores = config.kind === "players";
  const campeonatos = config.kind === "competitions";
  const metricas = campeonatos ? METRICAS_CAMPEONATO : jogadores ? METRICAS_JOGADOR : METRICAS_TIME;
  const nomePerfil = campeonatos ? "campeonato" : jogadores ? "jogador" : "time";
  useEffect(() => {
    if (config.competition && catalogo.data?.selected_competition === null) {
      setConfig({ ...config, competition: undefined });
      setResultado(null);
    }
  }, [catalogo.data, config, setConfig]);

  const atualizar = (patch: Partial<Config>) => {
    setConfig({ ...config, ...patch });
    setResultado(null);
  };
  const limparFiltros = () => {
    setConfig({ ...INITIAL, kind: config.kind, entities: config.entities, entity_scopes: config.entity_scopes, metric: metricaInicial(config.kind) });
    setResultado(null);
    setBusca("");
    setBuscaAdversario("");
  };
  const alternar = (e: Choice) => {
    if (config.entities.includes(e.id)) atualizar({ entities: config.entities.filter((id) => id !== e.id) });
    else adicionar([e]);
  };
  const adicionar = (choices: Choice[]) => {
    const novos = choices.filter(e => !config.entities.includes(e.id));
    const label = [catalogo.data?.selected_season ?? config.season ?? "Todas as temporadas", campeonatos ? "" : catalogo.data?.competitions.find(c => c.id === config.competition)?.name ?? "Todos os campeonatos"].filter(Boolean).join(" · ");
    const scope = { competition: campeonatos ? null : config.competition ?? null, season: catalogo.data?.selected_season ?? config.season ?? null, competition_type: config.competition_type ?? null, label };
    setNames(n => ({ ...n, ...Object.fromEntries(novos.map(e => [e.id, e.name])) }));
    atualizar({ entities: [...config.entities, ...novos.map(e => e.id)], entity_scopes: { ...config.entity_scopes, ...Object.fromEntries(novos.map(e => [e.id, scope])) } });
  };

  const comparar = () => run(async () => setResultado((await api.post("/studio/analysis/", config)).data));
  const baixar = (formato: "csv" | "html") =>
    run(async () => {
      const { data } = await api.post("/studio/report/", config, { params: { export: formato }, responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `estudo-entreodds.${formato}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      if (formato === "html") setMessage("Relatório baixado. Abra o arquivo e use “Imprimir / salvar PDF”.");
    });
  const salvar = () =>
    run(async () => {
      await api.post("/studio/studies/", { title: titulo, config });
      await client.invalidateQueries({ queryKey: ["studio-owned", owner] });
      setTitulo("");
      setMessage("Painel salvo com os perfis favoritos e filtros.");
    });

  const link = "text-[13px] text-stone-700 underline hover:text-stone-900 disabled:opacity-40";
  const recorteTexto = resultado ? [resultado.profiles[0]?.context, config.last_matches === null ? "temporada inteira" : `últimos ${config.last_matches} jogos`].filter(Boolean).join(" · ") : "";

  return (
    <div className="grid gap-6 lg:grid-cols-[232px_1fr]">
      {/* ── Filtros (compactos, seções recolhíveis) ───── */}
      <aside className="space-y-1.5 border-stone-200 lg:sticky lg:top-4 lg:self-start lg:border-r lg:pr-4">
        <Segmentado
          rotulo="O que comparar"
          value={config.kind as "teams" | "players" | "competitions"}
          opcoes={[{ id: "teams", nome: "Times" }, { id: "players", nome: "Jogadores" }, { id: "competitions", nome: "Campeonatos" }]}
          onChange={(kind) => { setConfig({ ...INITIAL, kind, metric: metricaInicial(kind) }); setResultado(null); setBusca(""); }}
        />

        <Grupo titulo="Recorte" aberto>
          <Seletor rotulo="Tipo" value={config.competition_type ?? ""} vazio="Todos" choices={[{ id: "liga", name: "Liga (pontos corridos)" }, { id: "copa", name: "Copa (mata-mata)" }, { id: "misto", name: "Grupos + mata-mata" }]} onChange={(v) => atualizar({ competition_type: v || undefined, competition: undefined, opponent: undefined })} />
          <Seletor rotulo="Temporada" value={catalogo.data?.selected_season ?? config.season ?? ""} disabled={catalogo.isLoading} vazio={catalogo.isLoading ? "Carregando…" : "Todas"} onChange={(v) => atualizar({ season: v || undefined, opponent: undefined })} choices={catalogo.data?.seasons ?? []} />
          {!campeonatos && <Seletor rotulo="Campeonato" value={config.competition ?? ""} vazio="Todos" onChange={(v) => atualizar({ competition: v || undefined, opponent: undefined })} choices={catalogo.data?.competitions ?? []} />}
          <button type="button" className={link} onClick={limparFiltros}>Limpar filtros</button>
        </Grupo>

        <Grupo titulo={`Perfis · ${config.entities.length}`} aberto>
          {config.entities.length > 0 && (
            <ul className="flex max-h-28 flex-wrap gap-1 overflow-y-auto">
              {config.entities.map((id, k) => (
                <li key={id}>
                  <button
                    onClick={() => atualizar({ entities: config.entities.filter((v) => v !== id) })}
                    aria-label={`Remover ${names[id] ?? "perfil"}`}
                    className="inline-flex items-center gap-1 border px-1.5 text-[13px] hover:bg-stone-100"
                    title={config.entity_scopes?.[id]?.label}
                    style={{ borderColor: corPerfil(k), color: corPerfil(k) }}
                  >
                    {names[id] ?? id.slice(0, 8)} <X size={11} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="relative">
            <Search size={13} className="pointer-events-none absolute top-1/2 left-2 -translate-y-1/2 text-stone-600" />
            <input className={`${controle} pl-7`} value={busca} onChange={(e) => setBusca(e.target.value)} placeholder={`Buscar ${nomePerfil}`} aria-label="Buscar perfil" />
          </div>
          <ul className="max-h-28 overflow-y-auto border border-stone-200">
            {(opcoes.data?.entities ?? []).map((e) => {
              const marcado = config.entities.includes(e.id);
              return (
                <li key={e.id}>
                  <button onClick={() => alternar(e)} className={`flex w-full items-center justify-between px-2 py-0.5 text-left text-[13px] hover:bg-stone-50 ${marcado ? "bg-stone-100 font-semibold" : ""}`}>
                    {e.name}
                    {marcado && <span className="text-emerald-700">✓</span>}
                  </button>
                </li>
              );
            })}
            {opcoes.isLoading && <li className="px-2 py-1 text-[13px] text-stone-600">Carregando…</li>}
            {opcoes.isError && <li className="px-2 py-1 text-[13px] text-red-700">Não foi possível carregar os perfis e filtros.</li>}
            {!opcoes.isLoading && !opcoes.data?.entities.length && <li className="px-2 py-1 text-[13px] text-stone-600">Nenhum resultado.</li>}
          </ul>
          <div className="flex flex-wrap gap-x-3">
            <button type="button" className={link} disabled={catalogo.isFetching || !catalogo.data?.entities.length} onClick={() => adicionar(catalogo.data?.entities ?? [])}>Selecionar todos ({catalogo.data?.entities.length ?? 0})</button>
            <button type="button" className={link} disabled={!config.entities.length} onClick={() => atualizar({ entities: [], entity_scopes: {} })}>Limpar</button>
          </div>
        </Grupo>

        <Grupo titulo="Jogos" aberto>
          {!campeonatos && <Segmentado rotulo="Mando" value={config.venue as "all" | "home" | "away"} opcoes={[{ id: "all", nome: "Todos" }, { id: "home", nome: "Casa" }, { id: "away", nome: "Fora" }]} onChange={(venue) => atualizar({ venue })} />}
          <Segmentado rotulo="Amostra" value={config.last_matches === null ? "all" : "recent"} opcoes={[{ id: "recent", nome: "Últimos" }, { id: "all", nome: "Temporada" }]} onChange={(v) => atualizar({ last_matches: v === "all" ? null : 20 })} />
          <div className="grid grid-cols-2 gap-2">
            <Campo rotulo="Últimos jogos">
              <input className={controle} type="number" disabled={config.last_matches === null} min="1" max="100" value={config.last_matches ?? ""} placeholder="Todos" onChange={(e) => atualizar({ last_matches: +e.target.value })} />
            </Campo>
            <Campo rotulo="Média móvel">
              <input className={controle} type="number" min="2" max="20" value={config.rolling_window} onChange={(e) => atualizar({ rolling_window: +e.target.value })} />
            </Campo>
          </div>
          <Seletor rotulo="Métrica do gráfico" value={config.metric} onChange={(v) => atualizar({ metric: v || config.metric })} choices={metricas} vazio={config.metric && !metricas.some((m) => m.id === config.metric) ? config.metric : "Escolha…"} />
        </Grupo>

        <Grupo titulo="Avançado">
          <Segmentado rotulo="Período do jogo" disabled={jogadores || campeonatos} value={config.period as "ALL" | "1ST" | "2ND"} opcoes={[{ id: "ALL", nome: "Completo" }, { id: "1ST", nome: "1º T" }, { id: "2ND", nome: "2º T" }]} onChange={(period) => atualizar({ period })} />
          <div className="grid grid-cols-2 gap-2">
            <Campo rotulo="Desde"><input className={controle} type="date" value={config.date_from ?? ""} onChange={(e) => atualizar({ date_from: e.target.value || undefined })} /></Campo>
            <Campo rotulo="Até"><input className={controle} type="date" value={config.date_to ?? ""} onChange={(e) => atualizar({ date_to: e.target.value || undefined })} /></Campo>
          </div>
          {jogadores && (
            <div className="grid grid-cols-2 gap-2">
              <Campo rotulo="Minutos mín."><input className={controle} type="number" min="0" max="120" value={config.min_minutes} onChange={(e) => atualizar({ min_minutes: +e.target.value })} /></Campo>
              <Seletor rotulo="Posição" value={config.position ?? ""} onChange={(v) => atualizar({ position: v || undefined })} choices={[{ id: "G", name: "Goleiro" }, { id: "D", name: "Defensor" }, { id: "M", name: "Meio-campo" }, { id: "F", name: "Atacante" }]} vazio="Todas" />
            </div>
          )}
          {!campeonatos && (
            <Campo rotulo="Contra o adversário">
              <input className={`${controle} mb-1`} value={buscaAdversario} onChange={(e) => setBuscaAdversario(e.target.value)} placeholder="Buscar time (opcional)" />
              <select className={controle} value={config.opponent ?? ""} onChange={(e) => atualizar({ opponent: e.target.value || undefined })}>
                <option value="">Qualquer adversário</option>
                {(adversarios.data?.entities ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
            </Campo>
          )}
        </Grupo>

        <div className="pt-2">
          <button className={botaoPrimario} disabled={busy || !config.entities.length} onClick={comparar}>
            <BarChart3 size={13} /> {busy ? "Calculando…" : config.entities.length > 1 ? "Comparar" : "Analisar"}
          </button>
        </div>
      </aside>

      {/* ── Resultado ────────────────────────────────── */}
      <div className="min-w-0">
        {error && <Aviso tipo="erro">{error}</Aviso>}
        {message && <Aviso tipo="ok">{message}</Aviso>}
        {!resultado ? (
          <Vazio titulo="Compare times, jogadores ou campeonatos">
            Selecione os perfis ao lado ou adicione todos do recorte. Para a edição completa, escolha a temporada e use “Temporada”. Os perfis adicionados mantêm a temporada e o campeonato do momento; troque os filtros para incluir outros na mesma comparação.
          </Vazio>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1" data-bloco="cabecalho">
              <h2 className="text-base font-semibold">{resultado.profiles.map((p) => p.name).join(" · ")}</h2>
              <span className="text-[13px] text-stone-600" title="O Studio só enxerga o que já foi coletado; jogos posteriores a esta data ainda não estão no banco.">
                {recorteTexto} · dados até {formatarDataAte(resultado.data_until)}
              </span>
              <span className="flex-1" />
              {can("studio_saved") && (
                <>
                  <input className={`${controle} !w-36`} aria-label="Nome do painel" placeholder="Nome do painel" value={titulo} onChange={(e) => setTitulo(e.target.value)} />
                  <button className={botao} disabled={busy || !titulo.trim()} onClick={salvar}><Save size={13} /> Salvar</button>
                </>
              )}
              {can("studio_reports") && (
                <>
                  <button className={botao} disabled={busy} onClick={() => baixar("csv")}><Download size={13} /> CSV</button>
                  <button className={botao} disabled={busy} onClick={() => baixar("html")}><Download size={13} /> PDF</button>
                </>
              )}
            </div>
            <ComoLer>
              <p>{resultado.methodology}</p>
              <p>Posição: lugar do perfil entre os pares, do melhor para o pior (onde menos é melhor, conta do menor valor). Percentil, média da liga, σ, z e IC95% aparecem ao passar o mouse sobre o valor.</p>
              <p>Sequências: só gols e resultado dos jogos encerrados do recorte; adiado, cancelado e em andamento não contam nem quebram a sequência.</p>
              {(resultado.comparison_notes ?? []).map((n) => <p key={n}>{n}</p>)}
            </ComoLer>

            {resultado.profiles.some((p) => p.sequences) && (
              <TabelaSequencias
                perfis={resultado.profiles.filter((p) => p.sequences).map((p) => ({ nome: p.name, cor: corPerfil(resultado.profiles.indexOf(p)), sequencias: p.sequences!, recorte: p.matches }))}
              />
            )}

            <TabelaComparativa profiles={resultado.profiles} kind={config.kind} />

            {can("studio_charts") && (
              <section className="space-y-1 border-t border-stone-200 pt-3">
                <h2 className="text-base font-semibold">Tendência · {nomeMetrica(config.kind, config.metric)}</h2>
                <GraficoSerie profiles={resultado.profiles} rotulo={nomeMetrica(config.kind, config.metric)} />
              </section>
            )}

            {can("studio_charts") && !campeonatos && <Relacao key={`${config.kind}|${config.entities.join(",")}`} config={config} perfis={resultado.profiles} permitido />}
          </div>
        )}
      </div>
    </div>
  );
}
