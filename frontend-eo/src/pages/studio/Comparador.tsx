import { useQueryClient } from "@tanstack/react-query";
import { BarChart3, ChevronDown, Download, Save, Search, X } from "lucide-react";
import { useState } from "react";

import { api } from "@/lib/api";
import { useStudioOptions, type Choice } from "@/hooks/useStudio";
import {
  INITIAL, MAX_PERFIS, METRICAS_JOGADOR, METRICAS_TIME, PALETTE, formatarNumero, nomeMetrica, useRunner,
  type AnalysisResult, type Config, type Profile,
} from "./shared";
import { Aviso, Campo, Segmentado, Seletor, Vazio, botao, botaoPrimario, controle } from "./ui";

/** Gráfico das médias móveis de todos os perfis, no mesmo eixo, com os valores de cada jogo ao fundo. */
function GraficoSerie({ profiles, rotulo }: { profiles: Profile[]; rotulo: string }) {
  const largura = 600, altura = 220, esq = 44, dir = 12, topo = 12, base = 28;
  const valores = profiles.flatMap((p) => p.series.flatMap((s) => [s.value, s.moving_average])).filter((v): v is number => v !== null);
  if (!valores.length) return <p className="text-sm text-stone-500">Sem observações para esta métrica.</p>;
  const minimo = Math.min(0, ...valores);
  const maximo = Math.max(...valores, minimo + 1);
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
              <circle key={i} cx={x(i)} cy={y(s.value)} r="2.5" fill={PALETTE[k]} opacity="0.3">
                <title>{`${p.name} · ${new Date(s.date).toLocaleDateString("pt-BR")}: ${formatarNumero(s.value)}`}</title>
              </circle>
            ))}
            <path
              fill="none"
              stroke={PALETTE[k]}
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
            <span className="inline-block h-0.5 w-4" style={{ background: PALETTE[k] }} />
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
  const chaves = Array.from(new Map(profiles.flatMap((p) => p.metrics).map((m) => [m.key, m.label])).entries());
  return (
    <div className="overflow-x-auto border border-stone-200">
      <table className="w-full text-sm">
        <thead className="bg-stone-50 text-[10px] tracking-wider text-stone-500 uppercase">
          <tr>
            <th className="px-3 py-2 text-left">Métrica (média por jogo)</th>
            {profiles.map((p, k) => (
              <th key={p.id} className="px-3 py-2 text-right">
                <span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: PALETTE[k] }} />
                {p.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {chaves.map(([key, label]) => {
            const medias = profiles.map((p) => p.metrics.find((m) => m.key === key)?.average ?? null);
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
  const opcoes = useStudioOptions(config.kind, busca);
  const adversarios = useStudioOptions("teams", buscaAdversario);
  const jogadores = config.kind === "players";
  const metricas = jogadores ? METRICAS_JOGADOR : METRICAS_TIME;

  const atualizar = (patch: Partial<Config>) => {
    setConfig({ ...config, ...patch });
    setResultado(null);
  };
  const alternar = (e: Choice) => {
    if (config.entities.includes(e.id)) atualizar({ entities: config.entities.filter((id) => id !== e.id) });
    else if (config.entities.length < MAX_PERFIS) {
      setNames((n) => ({ ...n, [e.id]: e.name }));
      atualizar({ entities: [...config.entities, e.id] });
    }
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
          value={config.kind as "teams" | "players"}
          opcoes={[{ id: "teams", nome: "Times" }, { id: "players", nome: "Jogadores" }]}
          onChange={(kind) => { setConfig({ ...INITIAL, kind, metric: kind === "teams" ? "goals_for" : "rating" }); setResultado(null); setBusca(""); }}
        />

        <div>
          <span className="mb-1 block text-[10px] font-semibold tracking-wider text-stone-500 uppercase">
            Perfis · {config.entities.length}/{MAX_PERFIS}
          </span>
          {config.entities.length > 0 && (
            <ul className="mb-2 flex flex-wrap gap-1.5">
              {config.entities.map((id, k) => (
                <li key={id}>
                  <button
                    onClick={() => atualizar({ entities: config.entities.filter((v) => v !== id) })}
                    aria-label={`Remover ${names[id] ?? "perfil"}`}
                    className="inline-flex items-center gap-1.5 border px-2 py-1 text-xs font-semibold hover:bg-stone-100"
                    style={{ borderColor: PALETTE[k], color: PALETTE[k] }}
                  >
                    {names[id] ?? id.slice(0, 8)} <X size={12} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="relative">
            <Search size={14} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-stone-400" />
            <input className={`${controle} pl-9`} value={busca} onChange={(e) => setBusca(e.target.value)} placeholder={`Buscar ${jogadores ? "jogador" : "time"}`} aria-label="Buscar perfil" />
          </div>
          <ul className="mt-1 max-h-44 overflow-y-auto border border-stone-200">
            {(opcoes.data?.entities ?? []).map((e) => {
              const marcado = config.entities.includes(e.id);
              return (
                <li key={e.id}>
                  <button
                    onClick={() => alternar(e)}
                    disabled={!marcado && config.entities.length >= MAX_PERFIS}
                    className={`flex w-full items-center justify-between px-3 py-1.5 text-left text-sm transition-colors hover:bg-stone-50 disabled:opacity-40 ${marcado ? "bg-stone-100 font-semibold" : ""}`}
                  >
                    {e.name}
                    {marcado && <span className="text-xs text-emerald-600">✓</span>}
                  </button>
                </li>
              );
            })}
            {opcoes.isLoading && <li className="px-3 py-2 text-xs text-stone-400">Carregando…</li>}
            {!opcoes.isLoading && !opcoes.data?.entities.length && <li className="px-3 py-2 text-xs text-stone-400">Nenhum resultado.</li>}
          </ul>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <Seletor rotulo="Campeonato" value={config.competition ?? ""} onChange={(v) => atualizar({ competition: v || undefined })} choices={opcoes.data?.competitions ?? []} />
          <Seletor rotulo="Temporada" value={config.season ?? ""} onChange={(v) => atualizar({ season: v || undefined })} choices={opcoes.data?.seasons ?? []} />
        </div>
        <Segmentado
          rotulo="Mando"
          value={config.venue as "all" | "home" | "away"}
          opcoes={[{ id: "all", nome: "Todos" }, { id: "home", nome: "Casa" }, { id: "away", nome: "Fora" }]}
          onChange={(venue) => atualizar({ venue })}
        />
        <div className="grid grid-cols-2 gap-3">
          <Campo rotulo="Últimos jogos">
            <input className={controle} type="number" min="1" max="100" value={config.last_matches} onChange={(e) => atualizar({ last_matches: +e.target.value })} />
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
              disabled={jogadores}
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
            <Campo rotulo="Contra o adversário">
              <input className={`${controle} mb-1`} value={buscaAdversario} onChange={(e) => setBuscaAdversario(e.target.value)} placeholder="Buscar time (opcional)" />
              <select className={controle} value={config.opponent ?? ""} onChange={(e) => atualizar({ opponent: e.target.value || undefined })}>
                <option value="">Qualquer adversário</option>
                {(adversarios.data?.entities ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
            </Campo>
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
          <Vazio titulo="Escolha até 4 perfis e compare">
            Selecione {jogadores ? "jogadores" : "times"} ao lado, ajuste os filtros e clique em comparar. Você verá a tabela lado a lado, o gráfico de tendência e poderá salvar, exportar ou acompanhar o perfil.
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
                  <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: PALETTE[k] }} />
                  <strong>{p.name}</strong> <span className="text-stone-500">· {p.matches} jogos no recorte</span>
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
