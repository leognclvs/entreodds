import { clsx } from "clsx";
import { Plus, RefreshCw, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useAdminSofaLeagues,
  useCreateSofaLeague,
  useImportSofaFile,
  useDeleteSofaLeague,
  useRefreshSofaLeague,
  useSofaSearch,
  useSofaStatus,
  useSofaTournamentSeasons,
  useUpdateSofaLeague,
  type SofaLeague,
} from "@/hooks/useSofascore";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import { api } from "@/lib/api";
import { nomePais } from "@/lib/countryNames";

function formatarData(iso: string | null): string {
  if (!iso) return "nunca";
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

/**
 * Ligas (Sofascore) — controla quais campeonatos+temporadas a tela de
 * Estatísticas expõe, lendo do Sofascore via `apps.sofascore` (cache com
 * TTL, atualiza sozinho). Aqui NÃO se cadastra time/jogador/partida: só se
 * escolhe o torneio (por busca — os ids do Sofascore não são documentados)
 * e a temporada; nome, país e escudo vêm da própria API no cadastro.
 */
export default function AdminSofascore() {
  const { data: ligas, isLoading } = useAdminSofaLeagues();
  const { data: status } = useSofaStatus();
  const criar = useCreateSofaLeague();
  const atualizar = useUpdateSofaLeague();
  const excluir = useDeleteSofaLeague();
  const refresh = useRefreshSofaLeague();
  const importar = useImportSofaFile();
  const [msgImport, setMsgImport] = useState<string | null>(null);
  const [testingConnection, setTestingConnection] = useState(false);
  const [connectionResult, setConnectionResult] = useState<string | null>(null);

  async function testConnection() {
    setTestingConnection(true);
    setConnectionResult(null);
    try {
      const { data } = await api.post<{ backend_host: string; accessible: boolean; source_http_status?: number; detail?: string }>("/sofascore/leagues/test-connection/");
      setConnectionResult(`${data.backend_host}: ${data.accessible ? "acesso ao JSON liberado (HTTP 200)" : data.detail || "acesso indisponível"}`);
    } catch (err) {
      setConnectionResult((err as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Não foi possível concluir o teste no backend.");
    } finally {
      setTestingConnection(false);
    }
  }

  async function aoEscolherArquivo(e: React.ChangeEvent<HTMLInputElement>) {
    const arquivo = e.target.files?.[0];
    e.target.value = "";
    if (!arquivo) return;
    setMsgImport(null);
    try {
      const r = await importar.mutateAsync(arquivo);
      const pending = r.catalogo?.failures.length ?? 0;
      setMsgImport(`${r.importados} respostas importadas${r.ignorados.length ? `, ${r.ignorados.length} ignoradas` : ""}.${pending ? ` ${pending} recursos com falha ao gravar no catálogo; confira a resposta da importação.` : ""}`);
    } catch (err) {
      const d = (err as { response?: { data?: { file?: string[] } } })?.response?.data?.file?.[0];
      setMsgImport(d ?? "Falha ao importar o arquivo.");
    }
  }

  const [modalAberto, setModalAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const [tournamentId, setTournamentId] = useState<number | "">("");
  const [tournamentNome, setTournamentNome] = useState("");
  const [seasonId, setSeasonId] = useState<number | "">("");
  const [seasonIds, setSeasonIds] = useState<number[]>([]);
  const [sourceUrl, setSourceUrl] = useState("");
  const [lookupUrl, setLookupUrl] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [slug, setSlug] = useState("");
  const [manual, setManual] = useState(false);
  const [nomeManual, setNomeManual] = useState("");
  const [paisManual, setPaisManual] = useState("");
  const [temporadaManual, setTemporadaManual] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [atualizandoTudo, setAtualizandoTudo] = useState(false);

  const { data: resultadosBusca, isFetching: buscando, error: erroBusca } = useSofaSearch(busca);
  const { data: meta, isFetching: buscandoMeta, error: erroMeta, refetch: refetchMeta } = useSofaTournamentSeasons(tournamentId || undefined, lookupUrl || undefined);

  const ageMap = new Map((status?.leagues ?? []).map((l) => [l.slug, l.caches]));
  const paises = useMemo(() => {
    const grupos = new Map<string, Map<number, { id: number; name: string; temporadas: SofaLeague[] }>>();
    for (const liga of ligas ?? []) {
      const pais = nomePais(liga.country);
      let campeonatos = grupos.get(pais);
      if (!campeonatos) {
        campeonatos = new Map();
        grupos.set(pais, campeonatos);
      }
      let campeonato = campeonatos.get(liga.tournament_id);
      if (!campeonato) {
        campeonato = { id: liga.tournament_id, name: liga.name || `Campeonato #${liga.tournament_id}`, temporadas: [] };
        campeonatos.set(liga.tournament_id, campeonato);
      }
      campeonato.temporadas.push(liga);
    }
    return Array.from(grupos, ([pais, campeonatos]) => ({
      pais,
      campeonatos: Array.from(campeonatos.values())
        .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"))
        .map((campeonato) => ({
          ...campeonato,
          temporadas: campeonato.temporadas.sort((a, b) =>
            (b.season_label || String(b.season_id)).localeCompare(a.season_label || String(a.season_id), "pt-BR", { numeric: true })),
        })),
    })).sort((a, b) => a.pais.localeCompare(b.pais, "pt-BR"));
  }, [ligas]);

  function resetForm() {
    setBusca("");
    setTournamentId("");
    setTournamentNome("");
    setSeasonId("");
    setSeasonIds([]);
    setSourceUrl("");
    setLookupUrl("");
    setSlug("");
    setManual(false);
    setNomeManual("");
    setPaisManual("");
    setTemporadaManual("");
    setErro(null);
  }

  async function aoCriar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    const selectedTournament = manual ? tournamentId : meta?.tournament_id || tournamentId;
    const selectedSeasons = manual ? (seasonId ? [Number(seasonId)] : []) : seasonIds;
    if (!selectedTournament || !selectedSeasons.length) {
      setErro(manual ? "Informe o ID do torneio e o ID da temporada." : "Busque e escolha um torneio e uma temporada.");
      return;
    }
    if (manual && !nomeManual.trim()) {
      setErro("Informe o nome do campeonato.");
      return;
    }
    setSalvando(true);
    const saved: number[] = [];
    try {
      for (const selectedSeason of selectedSeasons) {
        if (ligas?.some((lg) => lg.tournament_id === Number(selectedTournament) && lg.season_id === selectedSeason)) continue;
        await criar.mutateAsync({
        tournament_id: Number(selectedTournament),
        season_id: selectedSeason,
        source_url: sourceUrl.trim() || undefined,
        slug: selectedSeasons.length === 1 ? slug || undefined : undefined,
        ...(manual ? { name: nomeManual.trim(), country: paisManual.trim(), season_label: temporadaManual.trim() } : {}),
      });
        saved.push(selectedSeason);
      }
      setModalAberto(false);
      resetForm();
    } catch (err) {
      const detalhe = (err as { response?: { data?: Record<string, string[]> } })?.response?.data;
      const valor = detalhe && Object.values(detalhe)[0];
      const primeiro = typeof valor === "string" ? valor : valor?.[0];
      setSeasonIds((ids) => ids.filter((id) => !saved.includes(id)));
      setErro(`${saved.length ? `${saved.length} temporadas cadastradas. ` : ""}${primeiro ?? "Não foi possível cadastrar a liga."}`);
    } finally {
      setSalvando(false);
    }
  }

  async function baixarDados(lg: SofaLeague) {
    try {
      const { data } = await api.get(`/sofascore/leagues/${lg.slug}/raw-data/`);
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `${lg.slug}-dados.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setMsgImport("Não foi possível baixar os dados coletados.");
    }
  }

  function handleExcluir(lg: SofaLeague) {
    if (!window.confirm(`Remover "${lg.name}" (${lg.season_label}) da tela de Estatísticas?`)) return;
    excluir.mutate(lg.slug);
  }

  async function atualizarTudo() {
    if (!ligas) return;
    setAtualizandoTudo(true);
    try {
      for (const lg of ligas) await refresh.mutateAsync(lg.slug);
      setMsgImport("Coletas adicionadas à fila do servidor.");
    } catch {
      setMsgImport("Não foi possível enfileirar todas as coletas. Tente novamente.");
    } finally {
      setAtualizandoTudo(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Campeonatos e temporadas</h2>
          <p className="text-sm text-stone-500">
            Você escolhe os campeonatos e temporadas. A coleta usa apenas as ligas cadastradas neste painel.
          </p>
        </div>
        <button
          onClick={() => {
            resetForm();
            setModalAberto(true);
          }}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Adicionar liga
        </button>
      </div>

      <p className="mb-4 border border-stone-200 p-3 text-sm text-stone-600">
        <strong className="mb-1 block">{status?.worker_online ? "Worker do servidor ativo" : "Worker do servidor não detectado"}</strong>
        {status?.database_provider && <span className="mb-1 block text-xs">Banco de dados: {status.database_provider}</span>}
        Dados do JSON autorizado do Sofascore, HTML público, calendário oficial e resultados do arquivo CSV da temporada. Estatísticas ausentes não são preenchidas como se tivessem sido coletadas.
        O worker do servidor precisa estar ativo para executar a fila. Jogos encerrados são revisados novamente após 24 horas.
      </p>

      <div className="mb-5 border border-stone-200 p-4 text-sm text-stone-600">
        <h3 className="mb-2 font-semibold text-stone-900">Acesso direto pelo servidor</h3>
        <p className="mb-3 text-xs">O teste usa a conexão do backend que atende este painel. Para testar o IP de produção, abra o painel conectado ao backend de produção.</p>
        <button type="button" onClick={testConnection} disabled={testingConnection} className="border border-stone-300 px-3 py-2 text-xs font-semibold disabled:opacity-50">{testingConnection ? "Testando..." : "Testar conexão do backend"}</button>
        {connectionResult && <p role="status" className="mt-3 break-words text-xs">{connectionResult}</p>}
      </div>
      <details className="mb-5 border border-stone-200 p-4 text-sm text-stone-600">
        <summary className="cursor-pointer font-semibold text-stone-900">Importar JSON do seu navegador (.har ou .json)</summary>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-xs leading-relaxed">
          <li>Abra uma partida da Premier League 2026/27 no seu navegador e pressione F12.</li>
          <li>Na aba Network (Rede), ative Preserve log (Preservar registro), limpe a lista e recarregue a página.</li>
          <li>Abra Estatísticas e Formações. Clique nos jogadores para carregar os dados individuais e mapas disponíveis.</li>
          <li>Exporte as requisições como HAR com o conteúdo das respostas, preferindo a opção sanitizada do navegador.</li>
          <li>Use “Importar arquivo” abaixo. Somente respostas do Sofascore dentro do escopo autorizado serão aproveitadas; cookies e cabeçalhos não são salvos no catálogo.</li>
        </ol>
        <p className="mt-3 text-xs">Não é necessário colar scripts no console. O importador lê o arquivo sem fazer novas consultas ao Sofascore. Limite: 50 MB por arquivo.</p>
      </details>

      <div className="mb-6 flex items-center justify-end gap-3">
        {atualizar.isError && <span role="alert" className="text-xs text-red-600">Não foi possível salvar a configuração.</span>}
        {refresh.isError && <span role="alert" className="text-xs text-red-600">Falha ao solicitar a coleta.</span>}
        {msgImport && <span className="text-xs text-stone-500">{msgImport}</span>}
        <label className="flex cursor-pointer items-center gap-1.5 border border-stone-300 px-3 py-1.5 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-50">
          {importar.isPending ? "Importando..." : "Importar arquivo"}
          <input type="file" accept=".json,.har,application/json" className="hidden" onChange={aoEscolherArquivo} disabled={importar.isPending} />
        </label>
        <button
          onClick={atualizarTudo}
          disabled={atualizandoTudo || !ligas?.length}
          className="flex items-center gap-1.5 border border-stone-300 px-3 py-1.5 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-50 disabled:opacity-50"
        >
          <RefreshCw className={clsx("h-3.5 w-3.5", atualizandoTudo && "animate-spin")} />
          {atualizandoTudo ? "Atualizando..." : "Atualizar todas"}
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !ligas || ligas.length === 0 ? (
        <EmptyState title="Nenhuma liga cadastrada" description="Adicione uma liga buscando pelo nome." />
      ) : (
        <div className="space-y-3">
          {paises.map(({ pais, campeonatos }) => (
            <details key={pais} className="border border-stone-200">
              <summary className="cursor-pointer px-4 py-3 font-semibold text-stone-900 hover:bg-stone-50 focus-visible:outline-2 focus-visible:outline-offset-2">
                {pais}
                <span className="ml-2 text-xs font-normal text-stone-500">{campeonatos.length} {campeonatos.length === 1 ? "campeonato" : "campeonatos"}</span>
              </summary>
              <div className="space-y-2 border-t border-stone-200 p-3">
                {campeonatos.map((campeonato) => (
                  <details key={campeonato.id} className="border border-stone-200">
                    <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-stone-900 hover:bg-stone-50 focus-visible:outline-2 focus-visible:outline-offset-2">
                      {campeonato.name}
                      <span className="ml-2 text-xs font-normal text-stone-500">{campeonato.temporadas.length} {campeonato.temporadas.length === 1 ? "temporada" : "temporadas"}</span>
                    </summary>
                    <div className="overflow-x-auto border-t border-stone-200 p-3">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Página pública</th>
                <th className="w-20 py-2 text-center">Temporada</th>
                <th className="py-2 text-left">Última atualização</th>
                <th className="w-16 py-2 text-center">Ativa</th>
                <th className="py-2 text-left">Coleta automática</th>
                <th className="py-2 text-left">Progresso e cobertura</th>
                <th className="w-24 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {campeonato.temporadas.map((lg) => {
                const caches = ageMap.get(lg.slug);
                const run = status?.leagues.find((item) => item.slug === lg.slug)?.last_run;
                const catalogo = status?.leagues.find((item) => item.slug === lg.slug)?.catalog;
                const labels = { pending: "Na fila", running: "Coletando", success: "Concluída", partial: "Parcial", failed: "Falhou" };
                return (
                  <tr key={lg.id} className="border-b border-stone-100 hover:bg-stone-50">
                    <td className="py-2.5">
                      <span className="font-mono text-[11px] text-stone-400">/{lg.slug}</span>
                      <input type="url" defaultValue={lg.source_url} aria-label={`Link público de ${lg.name} ${lg.season_label}`}
                        placeholder="Link público do campeonato" className="mt-1 block w-full min-w-48 border border-stone-200 px-2 py-1 text-xs"
                        onBlur={(e) => { if (e.target.validity.valid && e.target.value.trim() !== lg.source_url) atualizar.mutate({ slug: lg.slug, input: { source_url: e.target.value.trim() } }); }} />
                    </td>
                    <td className="py-2.5 text-center text-stone-500">{lg.season_label || lg.season_id}</td>
                    <td className="py-2.5 text-xs text-stone-500">
                      {caches ? `C ${formatarData(caches.standings)} · P ${formatarData(caches.fixtures)} · A ${formatarData(caches.topscorers)}` : "—"}
                    </td>
                    <td className="py-2.5 text-center">
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-stone-900"
                        checked={lg.is_active}
                        onChange={(e) => atualizar.mutate({ slug: lg.slug, input: { is_active: e.target.checked } })}
                      />
                    </td>
                    <td className="px-3 py-2.5 text-xs text-stone-600">
                      <label className="flex items-center gap-2">
                        <input type="checkbox" checked={lg.sync_enabled} aria-label={`Coleta automática de ${lg.name} ${lg.season_label}`}
                          onChange={(e) => atualizar.mutate({ slug: lg.slug, input: { sync_enabled: e.target.checked } })} />
                        Automática
                      </label>
                      <label className="mt-2 flex items-center gap-1">
                        A cada <input type="number" min={5} max={10080} defaultValue={lg.sync_interval_minutes}
                          aria-label={`Intervalo de coleta de ${lg.name} ${lg.season_label}`} className="w-16 border border-stone-300 px-1"
                          onBlur={(e) => { const n = Number(e.target.value); if (Number.isInteger(n) && n >= 5 && n <= 10080 && n !== lg.sync_interval_minutes) atualizar.mutate({ slug: lg.slug, input: { sync_interval_minutes: n } }); }} /> min
                      </label>
                    </td>
                    <td className="max-w-sm px-3 py-2.5 text-xs text-stone-600">
                      {catalogo && <div className="mb-2 border-b border-stone-200 pb-2">
                        <p>Catálogo: {catalogo.teams} times · {catalogo.players} jogadores com vínculo na temporada · {catalogo.matches} partidas</p>
                        {catalogo.admin_url && <a className="underline" href={catalogo.admin_url} target="_blank" rel="noreferrer">Ver temporada no Django Admin</a>}
                      </div>}
                      {run ? <>
                        <span className="font-semibold">{labels[run.status]} · {run.progress}/{run.total} recursos</span>
                        {run.current && <p className="break-all">{run.current}</p>}
                        <p>{formatarData(run.finished_at || run.created_at)}</p>
                        {run.error && <p className="text-red-600">{run.error}</p>}
                        <details className="mt-1">
                          <summary className="cursor-pointer">Ver cobertura</summary>
                          {Object.entries(run.coverage).filter(([key]) => key !== "paginas").map(([key, value]) => (
                            <div key={key} className="mt-2 border-t border-stone-200 pt-1">
                              <strong>{key.replaceAll("_", " ")}</strong>: {value.collected || 0} coletados · {value.unavailable || 0} indisponíveis
                              {value.detail && <p>{value.detail}</p>}
                            </div>
                          ))}
                          <button type="button" className="mt-2 underline" onClick={() => baixarDados(lg)}>Baixar dados completos (JSON)</button>
                        </details>
                      </> : "Ainda não coletado"}
                    </td>
                    <td className="py-2.5">
                      <div className="flex items-center justify-center gap-2">
                        <button
                          onClick={() => refresh.mutate(lg.slug)}
                          disabled={refresh.isPending}
                          className="text-stone-400 hover:text-stone-900 disabled:opacity-40"
                          title="Atualizar agora"
                        >
                          <RefreshCw
                            className={clsx("h-4 w-4", refresh.isPending && refresh.variables === lg.slug && "animate-spin")}
                          />
                        </button>
                        <button onClick={() => handleExcluir(lg)} className="text-stone-400 hover:text-red-600" title="Remover">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-stone-400">C = classificação · P = partidas · A = artilheiros</p>
                    </div>
                  </details>
                ))}
              </div>
            </details>
          ))}
        </div>
      )}

      {modalAberto && (
        <AdminModal title="Adicionar liga" onClose={() => setModalAberto(false)}>
          <form onSubmit={aoCriar} className="space-y-4">
            <div>
              <label className={classeLabel}>Link público do campeonato no Sofascore</label>
              <input type="url" className={classeInput} placeholder="https://www.sofascore.com/football/tournament/brazil/brasileirao-serie-a/325"
                value={sourceUrl} onChange={(e) => { setSourceUrl(e.target.value); setLookupUrl(""); setSeasonIds([]); }} />
              <button type="button" className="mt-2 text-xs font-semibold underline" disabled={!sourceUrl.trim() || buscandoMeta}
                onClick={() => { const url = sourceUrl.trim(); if (lookupUrl === url && !tournamentId) void refetchMeta(); setTournamentId(""); setSeasonIds([]); setLookupUrl(url); }}>
                {buscandoMeta ? "Lendo página..." : "Carregar temporadas pelo link"}
              </button>
              {meta && <p className="mt-1 text-xs text-stone-600">{meta.name} · {meta.country}</p>}
            </div>
            <button type="button" onClick={() => setManual((v) => !v)} className="text-xs font-semibold text-stone-500 underline hover:text-stone-900">
              {manual ? "← Voltar para a busca" : "A busca não funciona? Cadastrar manualmente"}
            </button>

            {manual ? (
              <div className="space-y-4 border border-stone-200 p-3">
                <p className="text-xs leading-relaxed text-stone-500">
                  Use quando o Sofascore estiver bloqueando a busca. O ID do torneio aparece no fim do link do campeonato no site do Sofascore
                  (ex.: .../brasileirao-serie-a/<strong>325</strong>). Para listar as temporadas disponíveis, use o link público acima.
                </p>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className={classeLabel}>ID do torneio</label>
                    <input type="number" className={classeInput} value={tournamentId} onChange={(e) => setTournamentId(e.target.value ? Number(e.target.value) : "")} />
                  </div>
                  <div>
                    <label className={classeLabel}>ID da temporada</label>
                    <input type="number" className={classeInput} value={seasonId} onChange={(e) => setSeasonId(e.target.value ? Number(e.target.value) : "")} />
                  </div>
                </div>
                <div>
                  <label className={classeLabel}>Nome do campeonato</label>
                  <input className={classeInput} placeholder="Ex.: Brasileirão Série A" value={nomeManual} onChange={(e) => setNomeManual(e.target.value)} />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className={classeLabel}>País</label>
                    <input className={classeInput} placeholder="Brasil" value={paisManual} onChange={(e) => setPaisManual(e.target.value)} />
                  </div>
                  <div>
                    <label className={classeLabel}>Temporada</label>
                    <input className={classeInput} placeholder="2026" value={temporadaManual} onChange={(e) => setTemporadaManual(e.target.value)} />
                  </div>
                </div>
              </div>
            ) : (
              <>
            <div>
              <label className={classeLabel}>Buscar campeonato já cadastrado</label>
              <input
                className={classeInput}
                placeholder="Ex.: Brasileirão, Premier League..."
                value={busca}
                onChange={(e) => {
                  setBusca(e.target.value);
                  setTournamentId("");
                  setSeasonId("");
                  setSeasonIds([]);
                  setLookupUrl("");
                  setSourceUrl("");
                }}
              />
              {buscando && <p className="mt-1 text-xs text-stone-400">Buscando…</p>}
              {erroBusca && (
                <p className="mt-1 text-xs text-red-600">
                  {(erroBusca as { response?: { status?: number; data?: { detail?: string } } })?.response?.status === 401
                    ? "Sessão expirada — saia e entre de novo."
                    : (erroBusca as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "Falha ao buscar. Tente de novo."}
                </p>
              )}
              {!buscando && !erroBusca && busca.trim().length >= 3 && (!resultadosBusca || resultadosBusca.length === 0) && !tournamentId && (
                <p className="mt-1 text-xs text-stone-400">Nenhum campeonato já cadastrado para "{busca}". Para consultar outro campeonato, use o link público acima.</p>
              )}
              {resultadosBusca && resultadosBusca.length > 0 && !tournamentId && (
                <ul className="mt-1 max-h-40 divide-y divide-stone-100 overflow-y-auto border border-stone-200">
                  {resultadosBusca.map((r) => (
                    <li key={r.tournament_id}>
                      <button
                        type="button"
                        onClick={() => {
                          setTournamentId(r.tournament_id);
                          setTournamentNome(r.name);
                          setSeasonId("");
                          setSeasonIds([]);
                        }}
                        className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-stone-50"
                      >
                        <span className="font-semibold text-stone-900">{r.name}</span>
                        <span className="text-xs text-stone-400">{r.country}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {tournamentId && (
                <p className="mt-1 flex items-center justify-between text-xs text-stone-600">
                  <span>Selecionado: <strong>{tournamentNome}</strong></span>
                  <button type="button" onClick={() => { setTournamentId(""); setSeasonId(""); }} className="text-stone-400 underline">
                    trocar
                  </button>
                </p>
              )}
            </div>

            <div>
              <label className={classeLabel}>Temporadas</label>
              <div className="max-h-48 overflow-y-auto border border-stone-200 p-2">
                {!meta && <p className="text-xs text-stone-500">Carregue o link ou selecione um campeonato cadastrado.</p>}
                {(meta?.seasons ?? []).map((s) => {
                  const exists = ligas?.some((lg) => lg.tournament_id === meta?.tournament_id && lg.season_id === s.id);
                  return <label key={s.id} className="flex items-center gap-2 py-1 text-sm">
                    <input type="checkbox" disabled={exists || salvando} checked={Boolean(exists || seasonIds.includes(s.id))}
                      onChange={(e) => setSeasonIds((ids) => e.target.checked ? [...ids, s.id] : ids.filter((id) => id !== s.id))} />
                    {s.name}{exists ? " · cadastrada" : ""}
                  </label>;
                })}
              </div>
              <p className="mt-1 text-xs text-stone-500">Selecione várias temporadas. Cada uma terá acompanhamento próprio; a presença na lista não garante que seus dados sejam entregues no HTML.</p>
              {erroMeta && <p role="alert" className="mt-1 text-xs text-red-600">{(erroMeta as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Não foi possível carregar as temporadas deste torneio."}</p>}
            </div>

              </>
            )}

            <div>
              <label className={classeLabel}>Slug (opcional — URL /estatisticas/&lt;slug&gt;)</label>
              <input
                className={classeInput}
                placeholder="deixe em branco para gerar do nome"
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
              />
            </div>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button
                type="submit"
                disabled={salvando || (!manual && (!meta || !seasonIds.length))}
                className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
              >
                {salvando ? "Salvando..." : "Adicionar temporadas"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
