import { AlertTriangle, ArrowLeft, Ban, CheckCircle2, LineChart, Radar, Save, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminCompetitions, useAdminSeasons } from "@/hooks/useAdminCatalog";
import { useCancelRun, useCollectBatch, useCollectSingle, useDiscover, useScraperRuns, useScraperStatus } from "@/hooks/useScraper";
import { DEFAULT_SCRAPER_URL, SCRAPER_API_KEY_STORAGE_KEY, SCRAPER_URL_STORAGE_KEY } from "@/lib/scraperApi";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { DiscoveredMatch, RunState, ScraperRun } from "@/types/scraper";

const RUN_STATE_LABEL: Record<RunState, string> = {
  waiting: "Na fila",
  running: "Coletando",
  syncing: "Gravando",
  completed: "Concluída",
  failed: "Falhou",
  skipped: "Pulada",
};

const RUN_STATE_BADGE: Record<RunState, string> = {
  waiting: "bg-stone-100 text-stone-600",
  running: "bg-blue-100 text-blue-800",
  syncing: "bg-blue-100 text-blue-800",
  completed: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
  skipped: "bg-stone-200 text-stone-600",
};

const CANCELABLE_STATES: RunState[] = ["waiting", "running", "syncing"];

const MATCH_STATUS_LABEL: Record<string, string> = {
  not_started: "Agendada",
  in_progress: "Ao vivo",
  finished: "Finalizada",
  postponed: "Adiada",
  canceled: "Cancelada/Anulada",
  interrupted: "Interrompida",
  suspended: "Suspensa",
  abandoned: "Abandonada",
  delayed: "Atrasada",
  unknown: "—",
};

const MATCH_STATUS_ALERTA = new Set(["postponed", "canceled", "interrupted", "suspended", "abandoned"]);

function agruparPartidas(matches: DiscoveredMatch[]) {
  const mapa = new Map<string, DiscoveredMatch[]>();
  for (const match of matches) {
    const chave = match.stage ?? (match.round != null ? `Rodada ${match.round}` : "Sem rodada/fase definida");
    if (!mapa.has(chave)) mapa.set(chave, []);
    mapa.get(chave)?.push(match);
  }
  return [...mapa.entries()].map(([titulo, items]) => ({ titulo, matches: items }));
}

export default function AdminColetaAutomatica() {
  const [tournament, setTournament] = useState("");
  const [season, setSeason] = useState("");
  const [competitionId, setCompetitionId] = useState("");
  const [seasonId, setSeasonId] = useState("");
  const [selectedEventIds, setSelectedEventIds] = useState<Set<number>>(new Set());
  const [singleUrl, setSingleUrl] = useState("");
  const [batchId, setBatchId] = useState<string | undefined>(undefined);
  const [scraperUrl, setScraperUrl] = useState(() => window.localStorage.getItem(SCRAPER_URL_STORAGE_KEY) || DEFAULT_SCRAPER_URL);
  const [scraperApiKey, setScraperApiKey] = useState(() => window.localStorage.getItem(SCRAPER_API_KEY_STORAGE_KEY) || "");

  const status = useScraperStatus();
  const { data: competicoes } = useAdminCompetitions();
  const { data: temporadas } = useAdminSeasons();
  const discover = useDiscover();
  const collectBatch = useCollectBatch();
  const collectSingle = useCollectSingle();
  const cancelRun = useCancelRun();
  const runs = useScraperRuns(batchId);

  const competicaoSelecionada = useMemo(
    () => (competicoes ?? []).find((competition) => competition.id === competitionId) ?? null,
    [competicoes, competitionId],
  );
  const temporadasDaCompeticao = useMemo(
    () => (temporadas ?? []).filter((currentSeason) => !competitionId || currentSeason.competition === competitionId),
    [temporadas, competitionId],
  );
  const grupos = useMemo(() => agruparPartidas(discover.data?.matches ?? []), [discover.data]);
  const podeColetar = Boolean(competicaoSelecionada);

  function handleSalvarConexao() {
    window.localStorage.setItem(SCRAPER_URL_STORAGE_KEY, scraperUrl.trim() || DEFAULT_SCRAPER_URL);
    if (scraperApiKey.trim()) window.localStorage.setItem(SCRAPER_API_KEY_STORAGE_KEY, scraperApiKey.trim());
    else window.localStorage.removeItem(SCRAPER_API_KEY_STORAGE_KEY);
    window.location.reload();
  }

  function handleBuscar() {
    if (!tournament.trim() || !season.trim()) return;
    setSelectedEventIds(new Set());
    discover.mutate({ tournament: tournament.trim(), season: season.trim() });
  }

  function toggleSelecionada(eventId: number) {
    setSelectedEventIds((prev) => {
      const next = new Set(prev);
      if (next.has(eventId)) next.delete(eventId);
      else next.add(eventId);
      return next;
    });
  }

  function alternarConjunto(matches: DiscoveredMatch[], marcar: boolean) {
    setSelectedEventIds((prev) => {
      const next = new Set(prev);
      for (const match of matches) {
        if (match.alreadyImported) continue;
        if (marcar) next.add(match.eventId);
        else next.delete(match.eventId);
      }
      return next;
    });
  }

  function handleColetarSelecionadas() {
    if (!discover.data || !competicaoSelecionada || selectedEventIds.size === 0) return;
    const matches = discover.data.matches
      .filter((match) => selectedEventIds.has(match.eventId))
      .map((match) => ({ url: match.url, eventId: match.eventId, kickoff: match.kickoff, status: match.status }));

    collectBatch.mutate(
      { matches, competitionName: competicaoSelecionada.name, seasonId: seasonId || null },
      { onSuccess: (data) => setBatchId(data.batchId) },
    );
  }

  function handleColetarAvulsa() {
    if (!singleUrl.trim() || !competicaoSelecionada) return;
    collectSingle.mutate(
      { url: singleUrl.trim(), competitionName: competicaoSelecionada.name, seasonId: seasonId || null },
      { onSuccess: () => setSingleUrl("") },
    );
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <Link to="/admin/coleta" className="mb-1 flex items-center gap-1 text-xs font-semibold text-stone-500 hover:text-stone-900">
            <ArrowLeft className="h-3.5 w-3.5" /> Voltar para Coleta de Dados
          </Link>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Coleta Automática</h2>
          <p className="text-sm text-stone-500">Descobre e coleta partidas da Sofascore via o servidor do scraper.</p>
        </div>
        {status.isError ? (
          <span className="flex items-center gap-1.5 bg-red-100 px-3 py-1.5 text-xs font-bold text-red-800">
            <AlertTriangle className="h-3.5 w-3.5" /> Servidor do scraper offline
          </span>
        ) : status.data ? (
          <span className="flex items-center gap-1.5 bg-green-100 px-3 py-1.5 text-xs font-bold text-green-800">
            <CheckCircle2 className="h-3.5 w-3.5" /> Servidor conectado
          </span>
        ) : null}
      </div>

      <div className="mb-6 grid grid-cols-1 gap-3 border border-stone-200 bg-stone-50 p-4 sm:grid-cols-[1fr_1fr_auto]">
        <div>
          <label className={classeLabel}>URL do servidor do scraper</label>
          <input className={classeInput} value={scraperUrl} onChange={(e) => setScraperUrl(e.target.value)} placeholder={DEFAULT_SCRAPER_URL} />
        </div>
        <div>
          <label className={classeLabel}>Chave da API do scraper</label>
          <input className={classeInput} value={scraperApiKey} onChange={(e) => setScraperApiKey(e.target.value)} placeholder="Opcional" />
        </div>
        <div className="flex items-end gap-2">
          <button onClick={handleSalvarConexao} className="flex items-center gap-1.5 border border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-100">
            <Save className="h-3.5 w-3.5" /> Salvar conexão
          </button>
          <Link to="/admin/coleta/oddspedia" className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700">
            <LineChart className="h-3.5 w-3.5" /> Oddspedia
          </Link>
        </div>
      </div>

      <div className="mb-6 grid grid-cols-1 gap-3 border border-stone-200 bg-stone-50 p-4 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>Gravar como competição</label>
          <select
            className={classeInput}
            value={competitionId}
            onChange={(e) => {
              setCompetitionId(e.target.value);
              setSeasonId("");
            }}
          >
            <option value="">Selecione...</option>
            {(competicoes ?? []).map((competition) => (
              <option key={competition.id} value={competition.id}>{competition.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Temporada (opcional)</label>
          <select className={classeInput} value={seasonId} onChange={(e) => setSeasonId(e.target.value)} disabled={!competitionId}>
            <option value="">Sem vínculo</option>
            {temporadasDaCompeticao.map((currentSeason) => (
              <option key={currentSeason.id} value={currentSeason.id}>{currentSeason.name}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="mb-6 border border-stone-200 p-4">
        <p className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Descobrir partidas na Sofascore</p>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[14rem] flex-1">
            <label className={classeLabel}>Campeonato (nome na Sofascore)</label>
            <input className={classeInput} value={tournament} onChange={(e) => setTournament(e.target.value)} placeholder="Ex.: Brasileirão Série A" />
          </div>
          <div className="min-w-[10rem] flex-1">
            <label className={classeLabel}>Temporada</label>
            <input className={classeInput} value={season} onChange={(e) => setSeason(e.target.value)} placeholder="Ex.: 2026" />
          </div>
          <button
            onClick={handleBuscar}
            disabled={discover.isPending || !tournament.trim() || !season.trim()}
            className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40"
          >
            <Search className="h-3.5 w-3.5" /> {discover.isPending ? "Buscando..." : "Buscar"}
          </button>
        </div>
        {discover.isError && <p className="mt-3 text-xs text-red-700">{(discover.error as Error)?.message ?? "Falha ao buscar partidas."}</p>}
      </div>

      {discover.data && (
        <div className="mb-6 border border-stone-200">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 bg-stone-50 p-3">
            <p className="text-sm font-semibold text-stone-900">
              {discover.data.tournament.name} — {discover.data.season.name ?? discover.data.season.year} · {discover.data.matches.length} partida(s) encontrada(s)
            </p>
            <div className="flex items-center gap-2">
              <button onClick={() => alternarConjunto(discover.data!.matches, selectedEventIds.size === 0)} className="text-xs font-semibold text-stone-500 underline underline-offset-2 hover:text-stone-900">
                {selectedEventIds.size === 0 ? "Selecionar tudo" : "Limpar seleção"}
              </button>
              <button
                onClick={handleColetarSelecionadas}
                disabled={!podeColetar || selectedEventIds.size === 0 || collectBatch.isPending}
                className="bg-stone-900 px-3 py-1.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40"
              >
                {collectBatch.isPending ? "Enfileirando..." : `Coletar selecionadas (${selectedEventIds.size})`}
              </button>
            </div>
          </div>
          <div className="max-h-[32rem] overflow-y-auto">
            {grupos.map((grupo) => {
              const selecionaveis = grupo.matches.filter((match) => !match.alreadyImported);
              const todasSelecionadas = selecionaveis.length > 0 && selecionaveis.every((match) => selectedEventIds.has(match.eventId));
              return (
                <div key={grupo.titulo}>
                  <div className="sticky top-0 z-10 flex items-center gap-2 border-y border-stone-200 bg-stone-100 px-3 py-1.5">
                    <input
                      type="checkbox"
                      checked={todasSelecionadas}
                      disabled={selecionaveis.length === 0}
                      onChange={() => alternarConjunto(grupo.matches, !todasSelecionadas)}
                    />
                    <p className="text-xs font-bold tracking-wide text-stone-600 uppercase">{grupo.titulo}</p>
                    <p className="text-[10px] text-stone-400">{grupo.matches.length} partida(s)</p>
                  </div>
                  <table className="w-full text-sm">
                    <tbody>
                      {grupo.matches.map((match) => {
                        const alerta = MATCH_STATUS_ALERTA.has(match.status.type);
                        return (
                          <tr key={match.eventId} className="border-b border-stone-100 hover:bg-stone-50">
                            <td className="w-8 py-2 pl-3">
                              <input
                                type="checkbox"
                                checked={selectedEventIds.has(match.eventId)}
                                disabled={Boolean(match.alreadyImported)}
                                onChange={() => toggleSelecionada(match.eventId)}
                              />
                            </td>
                            <td className="py-2 pr-2 font-medium text-stone-900">{match.homeTeam} vs {match.awayTeam}</td>
                            <td className="py-2 pr-2 text-stone-500">{match.kickoff ? new Date(match.kickoff).toLocaleDateString("pt-BR") : "—"}</td>
                            <td className="py-2 pr-2 text-right">
                              <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${alerta ? "bg-amber-100 text-amber-800" : "bg-stone-100 text-stone-500"}`}>
                                {MATCH_STATUS_LABEL[match.status.type] ?? match.status.description ?? "—"}
                              </span>
                            </td>
                            <td className="py-2 pr-3 text-right">
                              {match.alreadyImported ? (
                                <span className="bg-stone-200 px-1.5 py-0.5 text-[10px] font-bold text-stone-600 uppercase">
                                  Já importada{match.alreadyImported.missingStats ? " · sem stats" : ""}
                                </span>
                              ) : (
                                <span className="text-[10px] font-bold text-stone-400 uppercase">Nova</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="mb-6 border border-stone-200 p-4">
        <p className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Coletar uma URL avulsa</p>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[20rem] flex-1">
            <label className={classeLabel}>URL da partida na Sofascore</label>
            <input className={classeInput} value={singleUrl} onChange={(e) => setSingleUrl(e.target.value)} placeholder="https://www.sofascore.com/football/match/..." />
          </div>
          <button
            onClick={handleColetarAvulsa}
            disabled={!podeColetar || !singleUrl.trim() || collectSingle.isPending}
            className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40"
          >
            <Radar className="h-3.5 w-3.5" /> {collectSingle.isPending ? "Enfileirando..." : "Coletar"}
          </button>
        </div>
      </div>

      <div>
        <div className="mb-3 flex items-center justify-between">
          <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">Coletas {batchId ? "deste lote" : "recentes"}</p>
          {status.data && (
            <p className="flex items-center gap-1.5 text-xs text-stone-400">
              <span className={`h-1.5 w-1.5 rounded-full ${status.data.engine.running ? "animate-pulse bg-emerald-500" : "bg-stone-300"}`} />
              {status.data.engine.running ? `Coletando agora · ${status.data.queue.running} em paralelo` : "Ocioso"}
            </p>
          )}
        </div>
        {runs.data && runs.data.length > 0 && <ProgressoRuns runs={runs.data} />}
        {runs.isLoading ? (
          <LoadingState />
        ) : !runs.data || runs.data.length === 0 ? (
          <EmptyState title="Nenhuma coleta ainda" description="Descubra ou cole uma URL acima para começar." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="py-2 text-left">URL</th>
                  <th className="py-2 text-left">Status</th>
                  <th className="py-2 text-left">Avisos/Erro</th>
                  <th className="w-10 py-2 text-center">Ações</th>
                </tr>
              </thead>
              <tbody>
                {runs.data.map((run) => (
                  <tr key={run.id} className="border-b border-stone-100 hover:bg-stone-50">
                    <td className="max-w-xs truncate py-2.5 pr-2 text-stone-700">{run.url}</td>
                    <td className="py-2.5 pr-2">
                      <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${RUN_STATE_BADGE[run.state]}`}>{RUN_STATE_LABEL[run.state]}</span>
                    </td>
                    <td className="py-2.5 pr-2 text-xs text-stone-500">
                      {run.error ?? (run.warnings.length > 0 ? run.warnings.join(" · ") : run.summary ? `${run.summary.eventsImported} evento(s), ${run.summary.playerStatsImported} jogador(es)` : "—")}
                    </td>
                    <td className="py-2.5 text-center">
                      {CANCELABLE_STATES.includes(run.state) && (
                        <button onClick={() => cancelRun.mutate(run.id)} className="text-stone-400 hover:text-red-600" title="Cancelar">
                          <Ban className="mx-auto h-4 w-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

const PROGRESSO_ORDEM: RunState[] = ["completed", "skipped", "failed", "running", "syncing", "waiting"];
const PROGRESSO_COR: Record<RunState, string> = {
  completed: "bg-green-500",
  skipped: "bg-stone-300",
  failed: "bg-red-500",
  running: "bg-blue-500",
  syncing: "bg-blue-400",
  waiting: "bg-stone-200",
};

function ProgressoRuns({ runs }: { runs: ScraperRun[] }) {
  const contagem = runs.reduce<Record<RunState, number>>(
    (acc, run) => ({ ...acc, [run.state]: (acc[run.state] ?? 0) + 1 }),
    { waiting: 0, running: 0, syncing: 0, completed: 0, failed: 0, skipped: 0 },
  );
  const total = runs.length;
  const terminadas = contagem.completed + contagem.skipped + contagem.failed;

  return (
    <div className="mb-4 border border-stone-200 bg-stone-50 p-3">
      <div className="mb-2 flex h-2.5 w-full overflow-hidden bg-stone-200">
        {PROGRESSO_ORDEM.map((estado) =>
          contagem[estado] > 0 ? (
            <div key={estado} className={PROGRESSO_COR[estado]} style={{ width: `${(contagem[estado] / total) * 100}%` }} title={`${RUN_STATE_LABEL[estado]}: ${contagem[estado]}`} />
          ) : null,
        )}
      </div>
      <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
        <span className="font-bold text-stone-900">{terminadas}/{total} processadas</span>
        {contagem.running + contagem.syncing > 0 && <span className="text-blue-700">{contagem.running + contagem.syncing} em andamento</span>}
        {contagem.waiting > 0 && <span>{contagem.waiting} na fila</span>}
        {contagem.completed > 0 && <span className="text-emerald-700">{contagem.completed} concluídas</span>}
        {contagem.failed > 0 && <span className="text-red-600">{contagem.failed} falharam</span>}
        {contagem.skipped > 0 && <span>{contagem.skipped} puladas</span>}
      </p>
    </div>
  );
}
