import { AlertTriangle, ArrowLeft, CheckCircle2, ExternalLink, Link2, Radar, RefreshCw, Save, Search, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { DEFAULT_SCRAPER_URL, SCRAPER_API_KEY_STORAGE_KEY, SCRAPER_URL_STORAGE_KEY, scraperApi } from "@/lib/scraperApi";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

interface OddspediaStatus {
  connected: boolean;
  error?: string;
}

interface Competition {
  id: string;
  name: string;
  country: string | null;
  oddspedia_url: string | null;
}

interface TeamRow {
  id: string;
  name: string;
  short_name: string | null;
  oddspedia_team_id: number | null;
  oddspedia_team_name: string | null;
}

interface TeamOption {
  id: number;
  name: string;
  abbr: string | null;
}

interface RoundMatch {
  id: string;
  home_team_name: string | null;
  away_team_name: string | null;
  date: string;
  oddspedia_url: string | null;
}

/** Uma URL de partida encontrada no Oddspedia, casada (ou não) contra uma partida do EntreOdds por nome dos times — ver `oddspedia/discovery.js#linkCompetitionMatches`. Nunca casamento aproximado: `matchedMatchId` só vem preenchido quando os dois nomes bateram exatamente (via vínculo de time confirmado ou texto estrito). */
interface DiscoverResultRow {
  oddspediaUrl: string;
  oddspediaMatchKey: string | null;
  homeTeamGuess: string | null;
  awayTeamGuess: string | null;
  matchedMatchId: string | null;
  matchedHomeTeamName: string | null;
  matchedAwayTeamName: string | null;
}

interface ImportJob {
  id: string;
  kind: "discover" | "collect";
  state: "running" | "completed" | "failed" | "cancelled";
  error: string | null;
  progress?: { phase?: "rounds" | "matches"; done: number; total: number } | null;
  results?: DiscoverResultRow[] | null;
  summary?: { matchesCollected: number; matchesFailed: number; oddsWritten: number } | null;
  createdAt: string;
}

const DISCOVER_PHASE_LABEL: Record<string, string> = {
  rounds: "Listando rodadas",
  matches: "Abrindo cada partida",
};

const JOB_LABEL: Record<ImportJob["state"], string> = {
  running: "Em andamento",
  completed: "Concluído",
  failed: "Falhou",
  cancelled: "Cancelado",
};

const JOB_BADGE: Record<ImportJob["state"], string> = {
  running: "bg-blue-100 text-blue-800",
  completed: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
  cancelled: "bg-stone-200 text-stone-600",
};

export default function AdminOddspedia() {
  const [scraperUrl, setScraperUrl] = useState(() => window.localStorage.getItem(SCRAPER_URL_STORAGE_KEY) || DEFAULT_SCRAPER_URL);
  const [apiKey, setApiKey] = useState(() => window.localStorage.getItem(SCRAPER_API_KEY_STORAGE_KEY) || "");
  const [status, setStatus] = useState<OddspediaStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(false);
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [loadingCompetitions, setLoadingCompetitions] = useState(false);
  const [selectedCompetitionId, setSelectedCompetitionId] = useState("");
  const [competitionUrl, setCompetitionUrl] = useState("");
  const [savingUrl, setSavingUrl] = useState(false);
  const [teams, setTeams] = useState<TeamRow[]>([]);
  const [teamOptions, setTeamOptions] = useState<TeamOption[]>([]);
  const [loadingTeams, setLoadingTeams] = useState(false);
  const [matchday, setMatchday] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [matches, setMatches] = useState<RoundMatch[]>([]);
  const [matchUrlDrafts, setMatchUrlDrafts] = useState<Record<string, string>>({});
  const [selectedMatches, setSelectedMatches] = useState<Set<string>>(new Set());
  const [loadingMatches, setLoadingMatches] = useState(false);
  const [jobs, setJobs] = useState<ImportJob[]>([]);
  const [busyTeamId, setBusyTeamId] = useState("");
  const [error, setError] = useState("");
  const [oddspediaRoundLabel, setOddspediaRoundLabel] = useState("");
  const [temporadaInteira, setTemporadaInteira] = useState(false);
  const [discoverJobId, setDiscoverJobId] = useState<string | null>(null);
  const [unmatchedResults, setUnmatchedResults] = useState<DiscoverResultRow[]>([]);

  useEffect(() => {
    window.localStorage.setItem(SCRAPER_URL_STORAGE_KEY, scraperUrl.trim() || DEFAULT_SCRAPER_URL);
  }, [scraperUrl]);

  useEffect(() => {
    if (apiKey.trim()) window.localStorage.setItem(SCRAPER_API_KEY_STORAGE_KEY, apiKey.trim());
    else window.localStorage.removeItem(SCRAPER_API_KEY_STORAGE_KEY);
  }, [apiKey]);

  async function refreshStatus() {
    setLoadingStatus(true);
    try {
      const { data } = await scraperApi.get<OddspediaStatus>("/oddspedia/status");
      setStatus(data);
    } catch (err) {
      setStatus({ connected: false, error: err instanceof Error ? err.message : "Falha ao verificar." });
    } finally {
      setLoadingStatus(false);
    }
  }

  async function loadCompetitions() {
    setLoadingCompetitions(true);
    try {
      const { data } = await scraperApi.get<Competition[]>("/oddspedia/competitions");
      setCompetitions(Array.isArray(data) ? data : []);
    } catch {
      setCompetitions([]);
    } finally {
      setLoadingCompetitions(false);
    }
  }

  async function loadJobs() {
    try {
      const { data } = await scraperApi.get<ImportJob[]>("/oddspedia/imports");
      setJobs(Array.isArray(data) ? data : []);
    } catch {
      setJobs([]);
    }
  }

  useEffect(() => {
    refreshStatus();
    loadCompetitions();
    loadJobs();
    const timer = window.setInterval(() => {
      refreshStatus();
      loadJobs();
    }, 15000);
    return () => window.clearInterval(timer);
  }, []);

  // Enquanto uma busca automática de URLs está rodando, some a espera de 15s por um poll bem
  // mais curto — é uma ação que o admin disparou agora e está esperando ver o resultado, não uma
  // atualização passiva de fundo (mesmo espírito do `refetchInterval: 3_000` de
  // `AdminColetaAutomatica.tsx`).
  useEffect(() => {
    if (!discoverJobId) return;
    loadJobs();
    const timer = window.setInterval(loadJobs, 3000);
    return () => window.clearInterval(timer);
  }, [discoverJobId]);

  // Quando o job de descoberta em andamento termina, aplica os pares casados automaticamente
  // (`matchedMatchId` preenchido) nos rascunhos de URL da rodada carregada — nunca sobrescreve
  // uma URL que o admin já tinha colado à mão. As não-casadas ficam à parte, só pra referência
  // (nomes "adivinhados" pelo título da página do Oddspedia, nunca gravados sem confirmação).
  useEffect(() => {
    if (!discoverJobId) return;
    const job = jobs.find((j) => j.id === discoverJobId);
    if (!job || job.state === "running") return;

    if (job.state === "completed" && job.results) {
      const casadas = job.results.filter((r) => r.matchedMatchId);
      const naoCasadas = job.results.filter((r) => !r.matchedMatchId);
      setMatchUrlDrafts((prev) => {
        const next = { ...prev };
        for (const r of casadas) {
          if (r.matchedMatchId && !next[r.matchedMatchId]?.trim()) next[r.matchedMatchId] = r.oddspediaUrl;
        }
        return next;
      });
      setSelectedMatches((prev) => {
        const next = new Set(prev);
        for (const r of casadas) if (r.matchedMatchId) next.add(r.matchedMatchId);
        return next;
      });
      setUnmatchedResults(naoCasadas);
    } else if (job.state === "failed") {
      setError(job.error ?? "Falha ao buscar URLs no Oddspedia.");
    }
    setDiscoverJobId(null);
  }, [jobs, discoverJobId]);

  async function handleDiscoverUrls() {
    if (!selectedCompetitionId || !competitionUrl.trim()) {
      setError("Salve a URL do campeonato no Oddspedia antes de buscar automaticamente.");
      return;
    }
    setError("");
    setUnmatchedResults([]);
    try {
      const competitionName = competitions.find((c) => c.id === selectedCompetitionId)?.name ?? "";
      const { data } = await scraperApi.post<ImportJob>("/oddspedia/discover", {
        competitionId: selectedCompetitionId,
        competitionName,
        competitionUrl: competitionUrl.trim(),
        roundLabel: temporadaInteira ? "all" : oddspediaRoundLabel.trim() || undefined,
      });
      setDiscoverJobId(data.id);
      loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao iniciar a busca automática.");
    }
  }

  function handleSelectCompetition(id: string) {
    setSelectedCompetitionId(id);
    const competition = competitions.find((item) => item.id === id);
    setCompetitionUrl(competition?.oddspedia_url ?? "");
    setTeams([]);
    setTeamOptions([]);
    setMatches([]);
    setMatchUrlDrafts({});
    setSelectedMatches(new Set());
    setUnmatchedResults([]);
    setDiscoverJobId(null);
    setError("");
  }

  async function handleSaveCompetitionUrl() {
    if (!selectedCompetitionId) return;
    setSavingUrl(true);
    setError("");
    try {
      await scraperApi.post(`/oddspedia/competitions/${selectedCompetitionId}/url`, { url: competitionUrl.trim() });
      setCompetitions((prev) =>
        prev.map((item) => (item.id === selectedCompetitionId ? { ...item, oddspedia_url: competitionUrl.trim() || null } : item)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao salvar a URL do campeonato.");
    } finally {
      setSavingUrl(false);
    }
  }

  async function handleLoadTeams() {
    if (!selectedCompetitionId) return;
    setLoadingTeams(true);
    setError("");
    try {
      const { data } = await scraperApi.get<{ entreOddsTeams: TeamRow[]; oddspediaTeams: TeamOption[] }>(
        `/oddspedia/competitions/${selectedCompetitionId}/teams`,
      );
      setTeams(data.entreOddsTeams ?? []);
      setTeamOptions(data.oddspediaTeams ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao buscar times.");
    } finally {
      setLoadingTeams(false);
    }
  }

  async function handleLinkTeam(teamId: string, oddspediaTeamId: number, oddspediaTeamName: string) {
    setBusyTeamId(teamId);
    setError("");
    try {
      await scraperApi.post(`/oddspedia/teams/${teamId}/link`, { oddspediaTeamId, oddspediaTeamName });
      setTeams((prev) =>
        prev.map((team) => (team.id === teamId ? { ...team, oddspedia_team_id: oddspediaTeamId, oddspedia_team_name: oddspediaTeamName } : team)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao salvar o vínculo do time.");
    } finally {
      setBusyTeamId("");
    }
  }

  async function handleLoadMatches() {
    if (!selectedCompetitionId) return;
    const matchdayNum = Number(matchday);
    const hasMatchday = matchday.trim() !== "" && Number.isFinite(matchdayNum) && matchdayNum > 0;
    const hasDateRange = Boolean(dateFrom && dateTo);
    if (!hasMatchday && !hasDateRange) {
      setError("Informe uma rodada ou um intervalo de datas.");
      return;
    }

    setLoadingMatches(true);
    setError("");
    try {
      const params = hasMatchday ? { matchday: matchdayNum } : { dateFrom, dateTo };
      const { data } = await scraperApi.get<RoundMatch[]>(`/oddspedia/competitions/${selectedCompetitionId}/matches`, { params });
      setMatches(data ?? []);
      setMatchUrlDrafts(Object.fromEntries((data ?? []).map((match) => [match.id, match.oddspedia_url ?? ""])));
      setSelectedMatches(new Set((data ?? []).filter((match) => match.oddspedia_url).map((match) => match.id)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao buscar partidas.");
    } finally {
      setLoadingMatches(false);
    }
  }

  function toggleMatch(matchId: string, checked: boolean) {
    setSelectedMatches((prev) => {
      const next = new Set(prev);
      if (checked) next.add(matchId);
      else next.delete(matchId);
      return next;
    });
  }

  async function handleCollect() {
    const pairs = matches
      .filter((match) => selectedMatches.has(match.id) && matchUrlDrafts[match.id]?.trim())
      .map((match) => ({ matchId: match.id, oddspediaUrl: matchUrlDrafts[match.id].trim() }));

    if (pairs.length === 0) {
      setError("Selecione ao menos uma partida com a URL do Oddspedia preenchida.");
      return;
    }

    setError("");
    try {
      await scraperApi.post("/oddspedia/collect", { pairs });
      await loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao iniciar a coleta.");
    }
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <Link to="/admin/coleta" className="mb-1 flex items-center gap-1 text-xs font-semibold text-stone-500 hover:text-stone-900">
            <ArrowLeft className="h-3.5 w-3.5" /> Voltar para Coleta de Dados
          </Link>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Oddspedia</h2>
          <p className="text-sm text-stone-500">Vincule times e colete odds via o servidor do scraper.</p>
        </div>
        <span className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold ${status?.connected ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}`}>
          {status?.connected ? <CheckCircle2 className="h-3.5 w-3.5" /> : <AlertTriangle className="h-3.5 w-3.5" />}
          {loadingStatus ? "Verificando..." : status?.connected ? "Chrome conectado" : "Chrome desconectado"}
        </span>
      </div>

      <div className="mb-6 grid grid-cols-1 gap-3 border border-stone-200 bg-stone-50 p-4 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>URL do servidor do scraper</label>
          <input className={classeInput} value={scraperUrl} onChange={(e) => setScraperUrl(e.target.value)} placeholder={DEFAULT_SCRAPER_URL} />
        </div>
        <div>
          <label className={classeLabel}>Chave da API do scraper</label>
          <input className={classeInput} value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="Opcional" />
        </div>
      </div>

      {error && <p className="mb-4 border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}

      <div className="mb-6 border border-stone-200 p-4">
        <div className="mb-3 flex items-center justify-between gap-2">
          <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">Campeonato</p>
          <button onClick={() => { refreshStatus(); loadCompetitions(); loadJobs(); }} className="flex items-center gap-1 text-xs font-semibold text-stone-500 hover:text-stone-900">
            <RefreshCw className="h-3.5 w-3.5" /> Atualizar
          </button>
        </div>
        {loadingCompetitions ? (
          <LoadingState />
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={classeLabel}>Competição</label>
              <select className={classeInput} value={selectedCompetitionId} onChange={(e) => handleSelectCompetition(e.target.value)}>
                <option value="">Selecione...</option>
                {competitions.map((competition) => (
                  <option key={competition.id} value={competition.id}>{competition.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={classeLabel}>URL do campeonato no Oddspedia</label>
              <div className="flex gap-2">
                <input className={classeInput} value={competitionUrl} onChange={(e) => setCompetitionUrl(e.target.value)} placeholder="https://oddspedia.com/..." disabled={!selectedCompetitionId} />
                <button onClick={handleSaveCompetitionUrl} disabled={!selectedCompetitionId || savingUrl} className="flex items-center gap-1.5 bg-stone-900 px-3 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40">
                  <Save className="h-3.5 w-3.5" /> Salvar
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="mb-6 border border-stone-200 p-4">
        <div className="mb-3 flex items-center justify-between gap-2">
          <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">Vínculo de times</p>
          <button onClick={handleLoadTeams} disabled={!selectedCompetitionId || !status?.connected || loadingTeams} className="flex items-center gap-1.5 border border-stone-300 px-3 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-40">
            <Users className="h-3.5 w-3.5" /> {loadingTeams ? "Buscando..." : "Carregar times"}
          </button>
        </div>
        {teams.length === 0 ? (
          <EmptyState title="Nenhum vínculo carregado" description="Selecione um campeonato e carregue os times do Oddspedia." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="py-2 text-left">Time EntreOdds</th>
                  <th className="py-2 text-left">Time Oddspedia</th>
                </tr>
              </thead>
              <tbody>
                {teams.map((team) => (
                  <tr key={team.id} className="border-b border-stone-100">
                    <td className="py-2.5 pr-2 font-medium text-stone-900">{team.name}</td>
                    <td className="py-2.5">
                      <select
                        className={classeInput}
                        value={team.oddspedia_team_id ?? ""}
                        disabled={busyTeamId === team.id}
                        onChange={(e) => {
                          const option = teamOptions.find((item) => String(item.id) === e.target.value);
                          if (option) handleLinkTeam(team.id, option.id, option.name);
                        }}
                      >
                        <option value="">Selecione...</option>
                        {teamOptions.map((option) => (
                          <option key={option.id} value={option.id}>{option.name}{option.abbr ? ` (${option.abbr})` : ""}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="mb-6 border border-stone-200 p-4">
        <p className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Coleta por rodada</p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label className={classeLabel}>Rodada</label>
            <input className={classeInput} value={matchday} onChange={(e) => setMatchday(e.target.value)} placeholder="Ex.: 24" />
          </div>
          <div>
            <label className={classeLabel}>Data inicial</label>
            <input type="date" className={classeInput} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Data final</label>
            <input type="date" className={classeInput} value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
        </div>
        <div className="mt-3 flex gap-2">
          <button onClick={handleLoadMatches} disabled={!selectedCompetitionId || loadingMatches} className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40">
            <Search className="h-3.5 w-3.5" /> {loadingMatches ? "Buscando..." : "Buscar partidas"}
          </button>
          <button onClick={handleCollect} disabled={selectedMatches.size === 0 || !status?.connected} className="flex items-center gap-1.5 border border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-40">
            <Link2 className="h-3.5 w-3.5" /> Coletar selecionadas
          </button>
        </div>

        {/* ── Buscar URLs automaticamente ── Preenche `matchUrlDrafts` sozinho, navegando o
            Oddspedia via CDP e casando cada partida encontrada por nome dos times (nunca
            aproximado — ver docstring de `linkCompetitionMatches` no scraper). Não sobrescreve
            uma URL já colada à mão. */}
        <div className="mt-4 border-t border-stone-200 pt-4">
          <p className="mb-2 text-xs font-bold tracking-wide text-stone-500 uppercase">Buscar URLs automaticamente no Oddspedia</p>
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[16rem] flex-1">
              <label className={classeLabel}>Rodada no Oddspedia (opcional)</label>
              <input
                className={classeInput}
                value={oddspediaRoundLabel}
                onChange={(e) => setOddspediaRoundLabel(e.target.value)}
                disabled={temporadaInteira}
                placeholder='Não é uma URL — copie o texto exato do seletor de rodada no Oddspedia (ex.: "Round 24" ou "Rodada 24"). Em branco = usa a rodada que já está aberta na página.'
              />
            </div>
            <label className="flex items-center gap-1.5 pb-2 text-xs font-semibold text-stone-600">
              <input type="checkbox" checked={temporadaInteira} onChange={(e) => setTemporadaInteira(e.target.checked)} />
              Temporada inteira (mais lento — 1 navegação por partida)
            </label>
            <button
              onClick={handleDiscoverUrls}
              disabled={!selectedCompetitionId || !competitionUrl.trim() || !status?.connected || Boolean(discoverJobId)}
              className="flex items-center gap-1.5 border border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-40"
              title={status?.connected ? undefined : "Conecte o Chrome primeiro"}
            >
              <Radar className="h-3.5 w-3.5" /> {discoverJobId ? "Buscando..." : "Buscar URLs"}
            </button>
          </div>

          {discoverJobId && (() => {
            const job = jobs.find((j) => j.id === discoverJobId);
            const progresso = job?.progress;
            return (
              <p className="mt-2 text-xs text-stone-500">
                {progresso
                  ? `${DISCOVER_PHASE_LABEL[progresso.phase ?? ""] ?? "Buscando"}: ${progresso.done}/${progresso.total}`
                  : "Iniciando..."}
              </p>
            );
          })()}

          {unmatchedResults.length > 0 && (
            <div className="mt-3 border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <p className="mb-1.5 font-bold uppercase tracking-wide">{unmatchedResults.length} partida(s) do Oddspedia não casaram automaticamente</p>
              <p className="mb-2 text-amber-700">Nomes divergem demais entre as duas fontes, ou a partida ainda não existe no catálogo. Cole a URL manualmente na tabela abaixo, se for uma delas:</p>
              <ul className="space-y-0.5">
                {unmatchedResults.map((r) => (
                  <li key={r.oddspediaUrl} className="flex items-center gap-2">
                    <span className="font-medium">{r.homeTeamGuess ?? "?"} vs {r.awayTeamGuess ?? "?"}</span>
                    <a href={r.oddspediaUrl} target="_blank" rel="noreferrer" className="text-amber-700 underline hover:text-amber-900">abrir</a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {matches.length > 0 && (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="py-2 text-left">Sel.</th>
                  <th className="py-2 text-left">Partida</th>
                  <th className="py-2 text-left">Data</th>
                  <th className="py-2 text-left">URL Oddspedia</th>
                </tr>
              </thead>
              <tbody>
                {matches.map((match) => (
                  <tr key={match.id} className="border-b border-stone-100">
                    <td className="py-2.5 pr-2">
                      <input
                        type="checkbox"
                        checked={selectedMatches.has(match.id)}
                        disabled={!matchUrlDrafts[match.id]?.trim()}
                        onChange={(e) => toggleMatch(match.id, e.target.checked)}
                      />
                    </td>
                    <td className="py-2.5 pr-2 font-medium text-stone-900">{match.home_team_name} vs {match.away_team_name}</td>
                    <td className="py-2.5 pr-2 text-stone-500">{new Date(match.date).toLocaleDateString("pt-BR")}</td>
                    <td className="py-2.5">
                      <div className="flex gap-2">
                        <input
                          className={classeInput}
                          value={matchUrlDrafts[match.id] ?? ""}
                          onChange={(e) => {
                            const value = e.target.value;
                            setMatchUrlDrafts((prev) => ({ ...prev, [match.id]: value }));
                            if (!value.trim()) toggleMatch(match.id, false);
                          }}
                          placeholder="Cole a URL da partida no Oddspedia..."
                        />
                        {matchUrlDrafts[match.id]?.trim() && (
                          <a href={matchUrlDrafts[match.id]} target="_blank" rel="noreferrer" className="flex items-center text-stone-400 hover:text-stone-900">
                            <ExternalLink className="h-4 w-4" />
                          </a>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div>
        <p className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Jobs recentes</p>
        {jobs.length === 0 ? (
          <EmptyState title="Nenhum job ainda" description="As coletas do Oddspedia aparecerão aqui." />
        ) : (
          <div className="space-y-2">
            {jobs.map((job) => (
              <div key={job.id} className="border border-stone-200 p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-medium text-stone-900">{job.kind === "collect" ? "Coleta" : "Descoberta"} · {new Date(job.createdAt).toLocaleString("pt-BR")}</p>
                  <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${JOB_BADGE[job.state]}`}>{JOB_LABEL[job.state]}</span>
                </div>
                <p className="mt-1 text-xs text-stone-500">
                  {job.error ?? (job.summary ? `${job.summary.matchesCollected} partida(s), ${job.summary.oddsWritten} odd(s) gravada(s)` : "Sem detalhes adicionais.")}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
