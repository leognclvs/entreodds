import { useQueryClient } from "@tanstack/react-query";
import { BarChart3, ChevronDown, Download, Save, Search, X } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { useStudioOptions, type Choice } from "@/hooks/useStudio";
import {
  INITIAL, METRICAS_CAMPEONATO, METRICAS_JOGADOR, METRICAS_TIME, corPerfil, metricaInicial, formatarNumero, nomeMetrica, useRunner,
  type AnalysisResult, type Config, type Profile,
} from "./shared";
import { Aviso, Campo, Segmentado, Seletor, Vazio, botao, botaoPrimario, controle } from "./ui";

/** Gráfico das médias móveis de todos os perfis, no mesmo eixo, com os valores de cada jogo ao fundo. */
function GraficoSerie({ profiles, rotulo }: { profiles: Profile[]; rotulo: string }) {
  const largura = 600, altura = 220, esq = 44, dir = 12, topo = 12, base = 28;
  const valores = profiles.flatMap((p) => p.series.flatMap((s) => [s.value, s.moving_average])).filter((v): v is number => v !== null);
  if (!valores.length) return <p className="text-sm text-stone-500">Sem observações para esta métrica.</p>;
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
            <text x={esq - 6} y={y(m) + 3} textAnchor="end" fontSize="10" fill="currentColor" className="text-stone-400">{formatarNumero(m, 1)}</text>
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
        <text x={esq} y={altura - 8} fontSize="10" fill="currentColor" className="text-stone-400">jogo mais antigo</text>
        <text x={largura - dir} y={altura - 8} textAnchor="end" fontSize="10" fill="currentColor" className="text-stone-400">mais recente</text>
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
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

/** Tabela única com todas as métricas lado a lado; o maior valor de cada linha fica em destaque. */
function TabelaComparativa({ profiles }: { profiles: Profile[] }) {
  const [modo, setModo] = useState<"average" | "total">("average");
  const chaves = Array.from(new Map(profiles.flatMap((p) => p.metrics).map((m) => [m.key, m.label])).entries());
  return (
    <div className="space-y-3">
      <Segmentado rotulo="Valores da tabela" value={modo} opcoes={[{ id: "average", nome: "Média por jogo" }, { id: "total", nome: "Total no recorte" }]} onChange={setModo} />
      <div className="overflow-x-auto border border-stone-200">
      <table className="w-full text-sm">
        <thead className="bg-stone-50 text-[10px] tracking-wider text-stone-500 uppercase">
          <tr>
            <th className="min-w-48 px-3 py-2 text-left">Métrica ({modo === "average" ? "média por jogo" : "total no recorte"})</th>
            {profiles.map((p, k) => (
              <th key={p.id} className="px-3 py-2 text-right">
                <span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: corPerfil(k) }} />
                {p.name}
                {p.context && <span className="mt-1 block min-w-40 font-normal normal-case tracking-normal">{p.context}</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {chaves.map(([key, label]) => {
            const medias = profiles.map((p) => p.metrics.find((m) => m.key === key)?.[modo] ?? null);
            const maior = profiles.length > 1 ? Math.max(...medias.filter((v): v is number => v !== null)) : null;
            return (
              <tr key={key} className="border-t border-stone-100">
                <td className="px-3 py-2 text-stone-600">{label}</td>
                {medias.map((v, i) => (
                  <td key={i} className={`px-3 py-2 text-right font-mono ${v !== null && v === maior ? "font-black text-stone-900" : "text-stone-500"}`}>
                    {formatarNumero(v)}
                  </td>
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

  const [avancado, setAvancado] = useState(false);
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

  return (
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
      {/* ── Configuração ─────────────────────────────── */}
      <aside className="space-y-5 border border-stone-200 p-4 lg:sticky lg:top-4 lg:self-start">
        <Segmentado
          rotulo="O que comparar"
          value={config.kind as "teams" | "players" | "competitions"}
          opcoes={[{ id: "teams", nome: "Times" }, { id: "players", nome: "Jogadores" }, { id: "competitions", nome: "Campeonatos" }]}
          onChange={(kind) => { setConfig({ ...INITIAL, kind, metric: metricaInicial(kind) }); setResultado(null); setBusca(""); }}
        />

        <div className="space-y-3 border-b border-stone-200 pb-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-stone-700">Recorte da análise</span>
            <button type="button" className="text-xs text-stone-500 underline hover:text-stone-900" onClick={limparFiltros}>Limpar filtros</button>
          </div>
          <Seletor rotulo="Tipo de campeonato" value={config.competition_type ?? ""} vazio="Todos os tipos" choices={[{ id: "liga", name: "Liga (pontos corridos)" }, { id: "copa", name: "Copa (mata-mata)" }, { id: "misto", name: "Grupos + mata-mata" }]} onChange={(v) => atualizar({ competition_type: v || undefined, competition: undefined, opponent: undefined })} />
          <Seletor rotulo="Temporada" value={catalogo.data?.selected_season ?? config.season ?? ""} disabled={catalogo.isLoading} vazio={catalogo.isLoading ? "Carregando temporadas…" : "Todas as temporadas"} onChange={(v) => atualizar({ season: v || undefined, opponent: undefined })} choices={catalogo.data?.seasons ?? []} />
          {!campeonatos && <Seletor rotulo="Campeonato" value={config.competition ?? ""} vazio="Todos os campeonatos" onChange={(v) => atualizar({ competition: v || undefined, opponent: undefined })} choices={catalogo.data?.competitions ?? []} />}
          <p className="text-xs leading-relaxed text-stone-500">A lista abaixo respeita este recorte. Os perfis adicionados mantêm sua temporada e campeonato; troque os filtros para incluir outros na mesma comparação.</p>
        </div>

        <div>
          <span className="mb-1 block text-[10px] font-semibold tracking-wider text-stone-500 uppercase">
            Perfis · {config.entities.length} selecionados
          </span>
          {config.entities.length > 0 && (
            <ul className="mb-2 flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
              {config.entities.map((id, k) => (
                <li key={id}>
                  <button
                    onClick={() => atualizar({ entities: config.entities.filter((v) => v !== id) })}
                    aria-label={`Remover ${names[id] ?? "perfil"}`}
                    className="inline-flex items-center gap-1.5 border px-2 py-1 text-xs font-semibold hover:bg-stone-100"
                    title={config.entity_scopes?.[id]?.label}
                    style={{ borderColor: corPerfil(k), color: corPerfil(k) }}
                  >
                    {names[id] ?? id.slice(0, 8)} <X size={12} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          {config.entities.length > 0 && <details className="mb-2 text-xs text-stone-500"><summary className="cursor-pointer">Ver recortes selecionados</summary><div className="mt-2 max-h-40 space-y-1 overflow-y-auto">{config.entities.map(id => <p key={id}>{names[id] ?? "Perfil"}: {config.entity_scopes?.[id]?.label ?? "Recorte atual"}</p>)}</div></details>}
          <div className="mb-2 flex flex-wrap gap-x-3 gap-y-1 text-xs">
            <button type="button" className="underline disabled:opacity-40" disabled={catalogo.isFetching || !catalogo.data?.entities.length} onClick={() => adicionar(catalogo.data?.entities ?? [])}>Selecionar todos do recorte</button>
            <button type="button" className="text-stone-500 underline disabled:opacity-40" disabled={!config.entities.length} onClick={() => atualizar({ entities: [], entity_scopes: {} })}>Remover todos</button>
          </div>
          <div className="relative">
            <Search size={14} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-stone-400" />
            <input className={`${controle} pl-9`} value={busca} onChange={(e) => setBusca(e.target.value)} placeholder={`Buscar ${nomePerfil}`} aria-label="Buscar perfil" />
          </div>
          <ul className="mt-1 max-h-44 overflow-y-auto border border-stone-200">
            {(opcoes.data?.entities ?? []).map((e) => {
              const marcado = config.entities.includes(e.id);
              return (
                <li key={e.id}>
                  <button
                    onClick={() => alternar(e)}
                    className={`flex w-full items-center justify-between px-3 py-1.5 text-left text-sm transition-colors hover:bg-stone-50 disabled:opacity-40 ${marcado ? "bg-stone-100 font-semibold" : ""}`}
                  >
                    {e.name}
                    {marcado && <span className="text-xs text-emerald-600">✓</span>}
                  </button>
                </li>
              );
            })}
            {opcoes.isLoading && <li className="px-3 py-2 text-xs text-stone-400">Carregando…</li>}
            {opcoes.isError && <li className="px-3 py-2 text-xs text-red-600">Não foi possível carregar os perfis e filtros.</li>}
            {!opcoes.isLoading && !opcoes.data?.entities.length && <li className="px-3 py-2 text-xs text-stone-400">Nenhum resultado.</li>}
          </ul>
        </div>

        {!campeonatos && <Segmentado
          rotulo="Mando"
          value={config.venue as "all" | "home" | "away"}
          opcoes={[{ id: "all", nome: "Todos" }, { id: "home", nome: "Casa" }, { id: "away", nome: "Fora" }]}
          onChange={(venue) => atualizar({ venue })}
        />}
        <Segmentado rotulo="Amostra" value={config.last_matches === null ? "all" : "recent"} opcoes={[{ id: "recent", nome: "Últimos jogos" }, { id: "all", nome: "Temporada inteira" }]} onChange={(v) => atualizar({ last_matches: v === "all" ? null : 20 })} />
        {config.last_matches === null && <p className="text-xs text-stone-500">Todos os jogos encerrados de cada perfil no recorte selecionado. Sem temporada definida, inclui todas as temporadas disponíveis.</p>}
        <div className="grid grid-cols-2 gap-3">
          <Campo rotulo="Últimos jogos">
            <input className={controle} type="number" disabled={config.last_matches === null} min="1" max="100" value={config.last_matches ?? ""} placeholder="Todos" onChange={(e) => atualizar({ last_matches: +e.target.value })} />
          </Campo>
          <Campo rotulo="Média móvel (jogos)">
            <input className={controle} type="number" min="2" max="20" value={config.rolling_window} onChange={(e) => atualizar({ rolling_window: +e.target.value })} />
          </Campo>
        </div>
        <Seletor rotulo="Métrica do gráfico" value={config.metric} onChange={(v) => atualizar({ metric: v || config.metric })} choices={metricas} vazio={config.metric && !metricas.some((m) => m.id === config.metric) ? config.metric : "Escolha…"} />

        <button type="button" onClick={() => setAvancado(!avancado)} aria-expanded={avancado} className="flex w-full items-center justify-between text-xs font-semibold tracking-wider text-stone-600 uppercase">
          Filtros avançados <ChevronDown size={14} className={`transition-transform ${avancado ? "rotate-180" : ""}`} />
        </button>
        {avancado && (
          <div className="space-y-3">
            <Segmentado
              rotulo="Período do jogo"
              disabled={jogadores || campeonatos}
              value={config.period as "ALL" | "1ST" | "2ND"}
              opcoes={[{ id: "ALL", nome: "Completo" }, { id: "1ST", nome: "1º tempo" }, { id: "2ND", nome: "2º tempo" }]}
              onChange={(period) => atualizar({ period })}
            />
            <div className="grid grid-cols-2 gap-3">
              <Campo rotulo="Desde"><input className={controle} type="date" value={config.date_from ?? ""} onChange={(e) => atualizar({ date_from: e.target.value || undefined })} /></Campo>
              <Campo rotulo="Até"><input className={controle} type="date" value={config.date_to ?? ""} onChange={(e) => atualizar({ date_to: e.target.value || undefined })} /></Campo>
            </div>
            {jogadores && (
              <div className="grid grid-cols-2 gap-3">
                <Campo rotulo="Minutos mínimos"><input className={controle} type="number" min="0" max="120" value={config.min_minutes} onChange={(e) => atualizar({ min_minutes: +e.target.value })} /></Campo>
                <Seletor rotulo="Posição" value={config.position ?? ""} onChange={(v) => atualizar({ position: v || undefined })} choices={[{ id: "G", name: "Goleiro" }, { id: "D", name: "Defensor" }, { id: "M", name: "Meio-campo" }, { id: "F", name: "Atacante" }]} vazio="Todas" />
              </div>
            )}
            {!campeonatos && <Campo rotulo="Contra o adversário">
              <input className={`${controle} mb-1`} value={buscaAdversario} onChange={(e) => setBuscaAdversario(e.target.value)} placeholder="Buscar time (opcional)" />
              <select className={controle} value={config.opponent ?? ""} onChange={(e) => atualizar({ opponent: e.target.value || undefined })}>
                <option value="">Qualquer adversário</option>
                {(adversarios.data?.entities ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
            </Campo>}
          </div>
        )}

        <button className={`${botaoPrimario} w-full`} disabled={busy || !config.entities.length} onClick={comparar}>
          <BarChart3 size={14} /> {busy ? "Calculando…" : config.entities.length > 1 ? "Comparar desempenho" : "Analisar desempenho"}
        </button>
      </aside>

      {/* ── Resultado ────────────────────────────────── */}
      <div className="min-w-0">
        {error && <Aviso tipo="erro">{error}</Aviso>}
        {message && <Aviso tipo="ok">{message}</Aviso>}
        {!resultado ? (
          <Vazio titulo="Compare times, jogadores ou campeonatos">
            Selecione os perfis ao lado ou adicione todos do recorte, sem limite de quantidade. Para comparar a edição completa, escolha a temporada e use “Temporada inteira”. Você também pode reunir perfis de campeonatos diferentes.
          </Vazio>
        ) : (
          <div className="space-y-6">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <p className="max-w-2xl text-xs text-stone-500">{resultado.methodology}</p>
              <div className="flex flex-wrap items-end gap-2">
                {can("studio_saved") && (
                  <>
                    <input className={`${controle} !w-52`} aria-label="Nome do painel" placeholder="Nome do painel" value={titulo} onChange={(e) => setTitulo(e.target.value)} />
                    <button className={botao} disabled={busy || !titulo.trim()} onClick={salvar}><Save size={14} /> Salvar</button>
                  </>
                )}
                {can("studio_reports") && (
                  <>
                    <button className={botao} disabled={busy} onClick={() => baixar("csv")}><Download size={14} /> CSV</button>
                    <button className={botao} disabled={busy} onClick={() => baixar("html")}><Download size={14} /> PDF</button>
                  </>
                )}
              </div>
            </div>

            <div className="flex flex-wrap gap-x-6 gap-y-2">
              {resultado.profiles.map((p, k) => (
                <p key={p.id} className="text-sm">
                  <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: corPerfil(k) }} />
                  <strong>{p.name}</strong> <span className="text-stone-500">· {p.matches} jogos no recorte</span>
                  {p.context && <span className="mt-1 block text-xs text-stone-500">{p.context}</span>}
                </p>
              ))}
            </div>

            <TabelaComparativa profiles={resultado.profiles} />

            {can("studio_charts") && (
              <section className="border border-stone-200 p-4">
                <h2 className="mb-3 font-serif text-lg font-semibold">Tendência · {nomeMetrica(config.kind, config.metric)}</h2>
                <GraficoSerie profiles={resultado.profiles} rotulo={nomeMetrica(config.kind, config.metric)} />
              </section>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
