import { Database, Plus, Radar, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useAdminCompetitions } from "@/hooks/useAdminCatalog";
import { useAdminMatches, useDeleteMatch } from "@/hooks/useAdminMatches";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import type { MatchStatus } from "@/types/catalogAdmin";

const STATUS_LABEL: Record<MatchStatus, string> = { scheduled: "Agendada", live: "Ao vivo", finished: "Encerrada" };
const STATUS_BADGE: Record<MatchStatus, string> = {
  scheduled: "bg-blue-100 text-blue-800",
  live: "bg-red-100 text-red-800",
  finished: "bg-stone-200 text-stone-600",
};

/**
 * "Coleta de Dados" — gestão de partidas (placar, estatísticas, eventos,
 * escalação com estatística por jogador). O scraper de verdade (Sofascore,
 * via um script externo Node/Playwright) roda FORA deste site e escreve
 * nestes MESMOS endpoints REST autenticado como staff — esta tela é o
 * caminho manual: cadastrar uma partida agendada, corrigir um número que
 * veio errado, ou preencher tudo à mão enquanto não há coleta automática
 * rodando.
 */
export default function AdminColeta() {
  const [competicaoFiltro, setCompeticaoFiltro] = useState("");
  const [statusFiltro, setStatusFiltro] = useState<MatchStatus | "todos">("todos");

  const { data: competicoes } = useAdminCompetitions();
  const { data: partidas, isLoading } = useAdminMatches({
    competition: competicaoFiltro || undefined,
    status: statusFiltro === "todos" ? undefined : statusFiltro,
  });
  const excluir = useDeleteMatch();

  function handleExcluir(id: string, label: string) {
    if (!window.confirm(`Excluir a partida "${label}"? Eventos e estatísticas de jogador vinculados também são apagados.`)) return;
    excluir.mutate(id);
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Coleta de Dados</h2>
          <p className="text-sm text-stone-500">Partidas, estatísticas, eventos e escalações.</p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/admin/coleta/automatica"
            className="flex items-center gap-1.5 border border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-stone-100"
          >
            <Radar className="h-3.5 w-3.5" /> Coleta Automática
          </Link>
          <Link
            to="/admin/coleta/nova"
            className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
          >
            <Plus className="h-3.5 w-3.5" /> Nova Partida
          </Link>
        </div>
      </div>

      <div className="mb-6 flex items-start gap-3 border border-stone-200 bg-stone-50 p-3">
        <Database className="mt-0.5 h-4 w-4 shrink-0 text-stone-400" />
        <p className="text-xs leading-relaxed text-stone-500">
          A coleta automática (Sofascore) roda como um processo separado e escreve direto nestes mesmos dados. Esta tela é para
          cadastrar partidas agendadas, corrigir um número específico ou preencher manualmente enquanto não há coleta automática
          configurada.
        </p>
      </div>

      <div className="mb-6 flex flex-wrap gap-3">
        <select
          className="border border-stone-300 bg-paper px-3 py-1.5 text-sm text-stone-700"
          value={competicaoFiltro}
          onChange={(e) => setCompeticaoFiltro(e.target.value)}
        >
          <option value="">Todas as competições</option>
          {(competicoes ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select
          className="border border-stone-300 bg-paper px-3 py-1.5 text-sm text-stone-700"
          value={statusFiltro}
          onChange={(e) => setStatusFiltro(e.target.value as MatchStatus | "todos")}
        >
          <option value="todos">Todos os status</option>
          <option value="scheduled">Agendadas</option>
          <option value="live">Ao vivo</option>
          <option value="finished">Encerradas</option>
        </select>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !partidas || partidas.length === 0 ? (
        <EmptyState title="Nenhuma partida encontrada" description="Cadastre a primeira pelo botão acima." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Partida</th>
                <th className="py-2 text-left">Competição</th>
                <th className="py-2 text-left">Data</th>
                <th className="py-2 text-left">Status</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {partidas.map((m) => (
                <tr key={m.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 pr-2">
                    <Link to={`/admin/coleta/${m.id}`} className="font-semibold text-stone-900 hover:underline">
                      {m.home_team_name || "?"} {m.status === "scheduled" ? "vs" : `${m.home_score} - ${m.away_score}`}{" "}
                      {m.away_team_name || "?"}
                    </Link>
                  </td>
                  <td className="py-2.5 text-stone-500">{m.competition_name || "—"}</td>
                  <td className="py-2.5 text-stone-500">{new Date(m.date).toLocaleDateString("pt-BR")}</td>
                  <td className="py-2.5">
                    <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_BADGE[m.status]}`}>{STATUS_LABEL[m.status]}</span>
                  </td>
                  <td className="py-2.5 text-center">
                    <button
                      onClick={() => handleExcluir(m.id, `${m.home_team_name} vs ${m.away_team_name}`)}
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
  );
}
