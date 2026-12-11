import { clsx } from "clsx";
import { Copy, ExternalLink, Play, Square } from "lucide-react";
import { useEffect, useState } from "react";

import { ScaledStage } from "@/components/broadcast/BroadcastStage";
import { TeamLogo } from "@/components/ui/TeamLogo";
import {
  useBroadcastAction, useBroadcastMatches, useBroadcastOutput, useBroadcastPanel,
  type BroadcastPanel, type BroadcastPeriod, type BroadcastView,
} from "@/hooks/useBroadcast";
import { classeInput, classeLabel } from "./adminFormStyles";

const VIEWS: { id: BroadcastView; label: string; key: string }[] = [
  { id: "placar", label: "Placar", key: "1" },
  { id: "estatisticas", label: "Estatísticas", key: "2" },
  { id: "lances", label: "Lances", key: "3" },
  { id: "finalizacoes", label: "Finalizações", key: "4" },
  { id: "momento", label: "Momento", key: "5" },
  { id: "escalacoes", label: "Escalações", key: "6" },
  { id: "vazio", label: "Limpar tela", key: "0" },
];
const PERIODS: { id: BroadcastPeriod; label: string }[] = [{ id: "ALL", label: "Jogo" }, { id: "1ST", label: "1º tempo" }, { id: "2ND", label: "2º tempo" }];
const RESOURCES: [string, string][] = [["event", "Placar e relógio"], ["statistics", "Estatísticas"], ["incidents", "Lances"], ["shotmap", "Finalizações"], ["momentum", "Momento"], ["lineups", "Escalações"]];
const STATUS_LABEL = { live: "Ao vivo", scheduled: "Próximos", finished: "Encerrados" } as const;
const button = "inline-flex items-center justify-center gap-1.5 border px-3 py-2 text-xs font-semibold uppercase disabled:opacity-40";
const active = "border-stone-900 bg-stone-900 text-paper";
const inactive = "border-stone-300 text-stone-600 hover:border-stone-900";

function seconds(from: string | null | undefined, now: string | undefined) {
  if (!from || !now) return null;
  return Math.max(0, Math.round((Date.parse(now) - Date.parse(from)) / 1000));
}

function age(value: number | null) {
  if (value === null) return "sem dados";
  return value < 90 ? `há ${value} s` : value < 5400 ? `há ${Math.round(value / 60)} min` : `há ${Math.round(value / 3600)} h`;
}

function time(value: string | null | undefined) {
  return value ? new Date(value).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" }) : "";
}

function collectorState(panel: BroadcastPanel) {
  const running = Boolean(panel.control.running);
  if (panel.blocked_until) return { text: `Bloqueada pelo Sofascore até ${time(panel.blocked_until)}`, tone: "red" };
  if (running && !panel.online) return { text: "Iniciando o coletor…", tone: "amber" };
  if (running && panel.status.state === "waiting_collection") return { text: "Aguardando outra coleta terminar", tone: "amber" };
  if (running) return { text: "Coleta ligada", tone: "green" };
  if (panel.status.state === "blocked") return { text: "Desligada após bloqueio", tone: "red" };
  if (panel.status.state === "limit") return { text: "Desligada: limite de tempo ou de pedidos", tone: "amber" };
  return { text: "Coleta desligada", tone: "stone" };
}

export default function AdminTransmissao() {
  const { data: panel, isError, error } = useBroadcastPanel();
  const { data: matches } = useBroadcastMatches();
  const { data: preview } = useBroadcastOutput();
  const action = useBroadcastAction();
  const { mutate } = action;
  const [scope, setScope] = useState<"all" | "on_air">("all");
  const [cadence, setCadence] = useState(30);
  const [hours, setHours] = useState(4);
  const [search, setSearch] = useState("");
  const [copied, setCopied] = useState("");
  const output = panel?.output;
  const match = preview?.match ?? null;

  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (event.ctrlKey || event.metaKey || event.altKey || event.repeat || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      const view = VIEWS.find((item) => item.key === event.key);
      if (view) mutate({ action: "output", changes: { view: view.id } });
      if (event.key.toLowerCase() === "p" && output) {
        const next = PERIODS[(PERIODS.findIndex((p) => p.id === output.period) + 1) % PERIODS.length];
        mutate({ action: "output", changes: { period: next.id } });
      }
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [mutate, output]);

  if (isError) {
    const status = (error as { response?: { status?: number } }).response?.status;
    return <p role="alert" className="border border-stone-300 p-4 text-sm text-stone-600">{status === 401 || status === 403 ? "Sua conta precisa ser da equipe (staff) e estar conectada para controlar a transmissão. Saia e entre novamente." : "Não foi possível falar com o servidor."}</p>;
  }
  if (!panel || !output) return <p role="status" className="py-8 text-sm text-stone-500">Carregando o painel…</p>;

  const state = collectorState(panel);
  const statKeys = match?.periods.find((p) => p.period === "ALL")?.stats ?? [];
  const link = (transparent: boolean) => `${window.location.origin}/transmissao/saida${transparent ? "?fundo=transparente" : ""}`;
  const copy = (transparent: boolean) => void navigator.clipboard.writeText(link(transparent)).then(() => setCopied(transparent ? "transparente" : "normal"));
  const filtered = (matches ?? []).filter((m) => `${m.home} ${m.away} ${m.competition}`.toLowerCase().includes(search.trim().toLowerCase()));
  const toggleStat = (key: string) => mutate({ action: "output", changes: { stats: output.stats.includes(key) ? output.stats.filter((k) => k !== key) : [...output.stats, key] } });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-serif text-2xl font-bold text-stone-900">Transmissão ao vivo</h1>
        <p className="mt-1 text-sm text-stone-500">1. Ligue a coleta. 2. Coloque uma partida no ar. 3. Abra a saída e capture a janela. Atalhos: 0 a 6 trocam o quadro, P troca o período.</p>
      </header>

      <section className="border border-stone-300 p-4" aria-label="Coleta ao vivo">
        <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-2">
          <span className={clsx("inline-flex items-center gap-2 text-sm font-bold", { "text-emerald-700": state.tone === "green", "text-red-600": state.tone === "red", "text-amber-600": state.tone === "amber", "text-stone-500": state.tone === "stone" })}>
            <span aria-hidden="true" className={clsx("h-2.5 w-2.5 rounded-full bg-current", state.tone === "green" && "live-clock-pulse")} />{state.text}
          </span>
          {panel.control.running && <span className="text-xs text-stone-500">{panel.status.requests ?? 0} de {panel.control.max_requests} pedidos · {panel.status.live ?? 0} jogos ao vivo · última resposta {age(seconds(panel.status.last_ok, panel.server_time))} · desliga sozinha às {time(panel.control.expires_at)}</span>}
        </div>
        {panel.status.last_error && <p className="mb-3 text-xs break-words text-red-600">{panel.status.last_error}</p>}
        <div className="flex flex-wrap items-end gap-3">
          <label><span className={classeLabel}>Jogos coletados</span>
            <select className={classeInput} value={panel.control.running ? panel.control.scope : scope} disabled={panel.control.running} onChange={(e) => setScope(e.target.value as "all" | "on_air")}>
              <option value="all">Todas as ligas (o do ar tem prioridade)</option>
              <option value="on_air">Só a partida no ar</option>
            </select></label>
          <label><span className={classeLabel}>Atualizar a cada</span>
            <select className={classeInput} value={panel.control.running ? panel.control.cadence : cadence} disabled={panel.control.running} onChange={(e) => setCadence(Number(e.target.value))}>
              <option value={15}>15 segundos</option><option value={30}>30 segundos</option><option value={60}>60 segundos</option>
            </select></label>
          <label><span className={classeLabel}>Duração máxima</span>
            <select className={classeInput} value={hours} disabled={panel.control.running} onChange={(e) => setHours(Number(e.target.value))}>
              {[1, 2, 3, 4, 6, 8].map((h) => <option key={h} value={h}>{h} h</option>)}
            </select></label>
          {panel.control.running
            ? <button type="button" className={clsx(button, "border-red-600 text-red-600")} disabled={action.isPending} onClick={() => mutate({ action: "stop" })}><Square className="h-3.5 w-3.5" />Desligar coleta</button>
            : <button type="button" className={clsx(button, active)} disabled={action.isPending || Boolean(panel.blocked_until)} onClick={() => mutate({ action: "start", scope, cadence, hours })}><Play className="h-3.5 w-3.5" />Ligar coleta</button>}
        </div>
        {(panel.control.running ? panel.control.scope : scope) === "all" && <p className="mt-3 text-xs text-stone-500">Com todas as ligas são muitos pedidos ao Sofascore: o risco de bloqueio é alto, e um bloqueio interrompe a transmissão por pelo menos 90 minutos. Para uma transmissão importante, use “Só a partida no ar”.</p>}
        {action.isError && <p role="alert" className="mt-3 text-xs text-red-600">{(action.error as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "A ação não foi aceita pelo servidor."}</p>}
      </section>

      <div className="grid gap-6 xl:grid-cols-[22rem_minmax(0,1fr)]">
        <section aria-label="Partidas" className="min-w-0">
          <input type="search" aria-label="Buscar partida" placeholder="Buscar time ou campeonato" className={clsx(classeInput, "mb-3")} value={search} onChange={(e) => setSearch(e.target.value)} />
          <div className="max-h-[44rem] overflow-y-auto border border-stone-200">
            {(["live", "scheduled", "finished"] as const).map((status) => {
              const list = filtered.filter((m) => m.status === status);
              return list.length > 0 && (
                <div key={status}>
                  <h2 className="sticky top-0 border-b border-stone-200 bg-stone-100 px-3 py-1.5 text-[11px] font-bold tracking-widest text-stone-500 uppercase">{STATUS_LABEL[status]} ({list.length})</h2>
                  {list.map((m) => {
                    const onAir = output.event_id === m.event_id;
                    return (
                      <button key={m.event_id} type="button" aria-pressed={onAir} onClick={() => mutate({ action: "output", changes: { event_id: m.event_id } })}
                        className={clsx("block w-full border-b border-l-4 border-b-stone-100 px-3 py-2 text-left hover:bg-stone-50", onAir ? "border-l-red-600 bg-stone-50" : "border-l-transparent")}>
                        <span className="flex justify-between gap-2 text-[10px] text-stone-400 uppercase"><span className="truncate">{m.competition}</span>
                          <span className={clsx("shrink-0 font-bold", m.status === "live" && "text-red-600")}>{onAir && "NO AR · "}{m.status === "live" ? m.clock : m.status === "scheduled" ? time(m.date) : "Fim"}</span></span>
                        {(["home", "away"] as const).map((side) => (
                          <span key={side} className="flex items-center gap-2 text-sm text-stone-900">
                            <TeamLogo name={m[side]} logoUrl={m[`${side}_logo`]} size={16} /><span className="min-w-0 flex-1 truncate">{m[side]}</span><strong className="font-mono">{m[`${side}_score`] ?? ""}</strong>
                          </span>
                        ))}
                      </button>
                    );
                  })}
                </div>
              );
            })}
            {matches && !filtered.length && <p className="p-4 text-sm text-stone-500">Nenhuma partida encontrada nas próximas horas.</p>}
          </div>
        </section>

        <section aria-label="Saída" className="min-w-0 space-y-4">
          <div className="aspect-video w-full border border-stone-900 bg-black"><ScaledStage data={preview} /></div>
          <div className="flex flex-wrap gap-2">
            {VIEWS.map((view) => <button key={view.id} type="button" aria-pressed={output.view === view.id} onClick={() => mutate({ action: "output", changes: { view: view.id } })} className={clsx(button, output.view === view.id ? active : inactive)}><kbd className="font-mono text-[10px] opacity-60">{view.key}</kbd>{view.label}</button>)}
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <div><span className={classeLabel}>Período das estatísticas</span><div className="flex gap-1">{PERIODS.map((p) => <button key={p.id} type="button" aria-pressed={output.period === p.id} onClick={() => mutate({ action: "output", changes: { period: p.id } })} className={clsx(button, output.period === p.id ? active : inactive)}>{p.label}</button>)}</div></div>
            <form className="flex min-w-60 flex-1 items-end gap-2" onSubmit={(e) => { e.preventDefault(); mutate({ action: "output", changes: { title: String(new FormData(e.currentTarget).get("title") ?? "") } }); }}>
              <label className="flex-1"><span className={classeLabel}>Título na tela (opcional)</span><input key={output.title} name="title" maxLength={80} defaultValue={output.title} className={classeInput} placeholder="Ex.: Análise do intervalo" /></label>
              <button type="submit" className={clsx(button, inactive)}>Aplicar</button>
            </form>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <a href="/transmissao/saida" target="_blank" rel="noreferrer" className={clsx(button, active)}><ExternalLink className="h-3.5 w-3.5" />Abrir saída</a>
            <button type="button" className={clsx(button, inactive)} onClick={() => copy(false)}><Copy className="h-3.5 w-3.5" />Copiar endereço</button>
            <button type="button" className={clsx(button, inactive)} onClick={() => copy(true)}><Copy className="h-3.5 w-3.5" />Endereço transparente (OBS)</button>
            {copied && <span role="status" className="text-xs text-emerald-700">Endereço {copied} copiado.</span>}
          </div>
          <p className="text-xs text-stone-500">No OBS, adicione uma fonte “Navegador” com 1920 × 1080 e o endereço copiado. Numa janela comum, dê dois cliques para ocupar a tela inteira.</p>

          <div>
            <span className={classeLabel}>Dados da partida no ar</span>
            {match ? (
              <dl className="grid grid-cols-2 gap-px border border-stone-200 bg-stone-200 sm:grid-cols-3">
                {RESOURCES.map(([key, label]) => {
                  const old = seconds(match.freshness[key], preview?.server_time);
                  const late = match.status === "live" && (old === null || old > (["event", "statistics", "incidents"].includes(key) ? 90 : 240));
                  return <div key={key} className="bg-paper p-2"><dt className="text-[10px] font-bold text-stone-500 uppercase">{label}</dt><dd className={clsx("font-mono text-xs", late ? "font-bold text-red-600" : "text-stone-900")}>{age(old)}{late && " · atrasado"}</dd></div>;
                })}
              </dl>
            ) : <p className="text-sm text-stone-500">Nenhuma partida no ar ou ainda sem dados. Escolha uma na lista.</p>}
          </div>

          {statKeys.length > 0 && (
            <details open>
              <summary className="cursor-pointer text-[11px] font-bold tracking-wide text-stone-500 uppercase">Estatísticas mostradas na tela ({output.stats.length} de 10)</summary>
              <div className="mt-2 grid max-h-64 gap-x-4 overflow-y-auto border border-stone-200 p-3 sm:grid-cols-2">
                {statKeys.map((stat) => {
                  const checked = output.stats.includes(stat.key);
                  return <label key={stat.key} className="flex items-center gap-2 py-1 text-xs text-stone-700">
                    <input type="checkbox" checked={checked} disabled={!checked && output.stats.length >= 10} onChange={() => toggleStat(stat.key)} />
                    <span className="min-w-0 flex-1 truncate">{stat.label}</span><span className="font-mono text-stone-500">{stat.home ?? "—"} × {stat.away ?? "—"}</span>
                  </label>;
                })}
              </div>
              <p className="mt-1 text-[11px] text-stone-400">Aparecem na ordem em que forem marcadas.</p>
            </details>
          )}
        </section>
      </div>
    </div>
  );
}
