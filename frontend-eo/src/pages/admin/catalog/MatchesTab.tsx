import { Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminCompetitions, useAdminSeasons } from "@/hooks/useAdminCatalog";
import { useAdminMatches, useBulkDeleteMatches, useDeleteMatch } from "@/hooks/useAdminMatches";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { MatchStatus } from "@/types/catalogAdmin";

const STATUS_LABEL: Record<MatchStatus, string> = {
  scheduled: "Agendada",
  live: "Ao vivo",
  finished: "Encerrada",
};

const STATUS_BADGE: Record<MatchStatus, string> = {
  scheduled: "bg-stone-100 text-stone-600",
  live: "bg-blue-100 text-blue-800",
  finished: "bg-green-100 text-green-800",
};

/**
 * "Partidas" — navegar/apagar partidas de UMA competição+temporada por vez
 * (o volume por competição facilmente passa de uma centena, então listar
 * "tudo" sem filtro não seria útil). Criação/edição campo a campo continua
 * em "Coleta de Dados" (`AdminColeta.tsx`/`AdminMatchForm.tsx`) — aqui é
 * sobre ENXERGAR o que já foi coletado por competição/temporada e limpar
 * de uma vez quando uma recoleta for necessária (ex.: dados errados de uma
 * rodada inteira).
 */
export function MatchesTab() {
  const { data: competicoes } = useAdminCompetitions();
  const { data: temporadas } = useAdminSeasons();
  const [competitionId, setCompetitionId] = useState("");
  const [seasonId, setSeasonId] = useState("");

  const temporadasDaCompeticao = useMemo(
    () => (temporadas ?? []).filter((s) => s.competition === competitionId),
    [temporadas, competitionId],
  );

  const { data: partidas, isLoading } = useAdminMatches(
    competitionId ? { competition: competitionId, season: seasonId || undefined } : {},
  );
  const excluir = useDeleteMatch();
  const apagarTudo = useBulkDeleteMatches();

  function handleExcluir(id: string, resumo: string) {
    if (!window.confirm(`Excluir a partida "${resumo}"? Eventos e estatísticas de jogador dessa partida somem junto.`)) return;
    excluir.mutate(id);
  }

  function handleApagarTudo() {
    if (!competitionId) return;
    const escopo = seasonId
      ? temporadasDaCompeticao.find((s) => s.id === seasonId)?.name ?? "temporada selecionada"
      : "TODAS as temporadas";
    const quantidade = partidas?.length ?? 0;
    if (
      !window.confirm(
        `Apagar TODAS as ${quantidade} partida(s) de "${competicoes?.find((c) => c.id === competitionId)?.name}" (${escopo})? ` +
          "Isso inclui eventos e estatísticas de jogador de cada uma. Não pode ser desfeito.",
      )
    ) {
      return;
    }
    apagarTudo.mutate({ competitionId, seasonId: seasonId || undefined });
  }

  return (
    <div>
      <div className="mb-6 grid grid-cols-1 gap-3 border border-stone-200 bg-stone-50 p-4 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>Competição</label>
          <select
            className={classeInput}
            value={competitionId}
            onChange={(e) => {
              setCompetitionId(e.target.value);
              setSeasonId("");
            }}
          >
            <option value="">Selecione uma competição...</option>
            {(competicoes ?? []).map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Temporada (opcional — em branco = todas)</label>
          <select className={classeInput} value={seasonId} onChange={(e) => setSeasonId(e.target.value)} disabled={!competitionId}>
            <option value="">Todas as temporadas</option>
            {temporadasDaCompeticao.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </div>
      </div>

      {!competitionId ? (
        <EmptyState title="Selecione uma competição" description="Escolha acima para ver e gerenciar as partidas coletadas." />
      ) : isLoading ? (
        <LoadingState />
      ) : (
        <div>
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm text-stone-500">{partidas?.length ?? 0} partida(s).</p>
            <button
              onClick={handleApagarTudo}
              disabled={!partidas || partidas.length === 0 || apagarTudo.isPending}
              className="flex items-center gap-1.5 border border-red-300 px-3 py-1.5 text-xs font-bold tracking-wide text-red-700 uppercase hover:bg-red-50 disabled:opacity-40"
            >
              <Trash2 className="h-3.5 w-3.5" /> {apagarTudo.isPending ? "Apagando..." : "Apagar todas"}
            </button>
          </div>

          {!partidas || partidas.length === 0 ? (
            <EmptyState title="Nenhuma partida encontrada" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                    <th className="py-2 text-left">Rodada</th>
                    <th className="py-2 text-left">Partida</th>
                    <th className="py-2 text-left">Data</th>
                    <th className="py-2 text-left">Status</th>
                    <th className="w-10 py-2 text-center">Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {partidas.map((m) => (
                    <tr key={m.id} className="border-b border-stone-100 hover:bg-stone-50">
                      <td className="py-2.5 text-stone-500">{m.matchday}</td>
                      <td className="py-2.5">
                        <Link to={`/admin/coleta/${m.id}`} className="font-semibold text-stone-900 hover:underline">
                          {m.home_team_name} {m.status === "finished" ? `${m.home_score}-${m.away_score}` : "x"} {m.away_team_name}
                        </Link>
                      </td>
                      <td className="py-2.5 text-stone-500">{new Date(m.date).toLocaleDateString("pt-BR")}</td>
                      <td className="py-2.5">
                        <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_BADGE[m.status]}`}>{STATUS_LABEL[m.status]}</span>
                      </td>
                      <td className="py-2.5 text-center">
                        <button
                          onClick={() => handleExcluir(m.id, `${m.home_team_name} x ${m.away_team_name}`)}
                          className="text-stone-400 hover:text-red-600"
                          title="Excluir"
                        >
                          <Trash2 className="mx-auto h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
