import { clsx } from "clsx";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useDeleteOpportunity } from "@/hooks/useAdminOdds";
import { useBettingOpportunities } from "@/hooks/useOdds";
import { formatShortDate } from "@/lib/format";
import type { BettingOpportunityStatus } from "@/types/odds";

const STATUS_TABS: { id: BettingOpportunityStatus | "todos"; label: string }[] = [
  { id: "todos", label: "Todas" },
  { id: "pending", label: "Pendentes" },
  { id: "active", label: "Ativas" },
  { id: "won", label: "Acertadas" },
  { id: "lost", label: "Erradas" },
  { id: "void", label: "Anuladas" },
];

const STATUS_BADGE: Record<BettingOpportunityStatus, string> = {
  pending: "bg-stone-100 text-stone-600",
  active: "bg-blue-100 text-blue-800",
  won: "bg-emerald-100 text-emerald-800",
  lost: "bg-red-100 text-red-800",
  void: "bg-amber-100 text-amber-800",
};

/** Lista de oportunidades de valor do painel administrativo — filtro client-side por status (o volume de dados não justifica paginação/filtro no servidor ainda), exclusão com confirmação. */
export default function AdminOdds() {
  const [aba, setAba] = useState<BettingOpportunityStatus | "todos">("todos");
  const { data: oportunidades, isLoading } = useBettingOpportunities();
  const excluir = useDeleteOpportunity();

  const filtradas = (oportunidades ?? []).filter((o) => aba === "todos" || o.status === aba);

  function handleExcluir(id: string, label: string) {
    if (!window.confirm(`Excluir a oportunidade "${label}"? Essa ação não pode ser desfeita.`)) return;
    excluir.mutate(id);
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Odds & Oportunidades</h2>
          <p className="text-sm text-stone-500">Oportunidades de valor publicadas na página Odds.</p>
        </div>
        <Link
          to="/admin/odds/nova"
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" />
          Nova Oportunidade
        </Link>
      </div>

      <div className="mb-6 flex flex-wrap gap-1 border-b border-stone-200">
        {STATUS_TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setAba(tab.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === tab.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <LoadingState />
      ) : filtradas.length === 0 ? (
        <EmptyState title="Nenhuma oportunidade encontrada" description="Cadastre a primeira pelo botão acima." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Partida</th>
                <th className="py-2 text-left">Aposta</th>
                <th className="w-16 py-2 text-center">Odd</th>
                <th className="w-16 py-2 text-center">EV</th>
                <th className="py-2 text-left">Status</th>
                <th className="py-2 text-left">Data</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {filtradas.map((o) => (
                <tr key={o.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 pr-2">
                    <Link to={`/admin/odds/${o.id}`} className="font-semibold text-stone-900 hover:underline">
                      {o.home_team} vs {o.away_team}
                    </Link>
                    <p className="text-xs text-stone-400">{o.competition}</p>
                  </td>
                  <td className="py-2.5 text-stone-700">{o.bet_label}</td>
                  <td className="py-2.5 text-center font-mono text-stone-900">{Number(o.odds).toFixed(2)}</td>
                  <td className={`py-2.5 text-center font-mono font-bold ${Number(o.ev) >= 0 ? "text-emerald-700" : "text-red-700"}`}>
                    {Number(o.ev) > 0 ? "+" : ""}
                    {Number(o.ev).toFixed(1)}%
                  </td>
                  <td className="py-2.5">
                    <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_BADGE[o.status]}`}>{o.status}</span>
                  </td>
                  <td className="py-2.5 text-stone-500">{o.match_date ? formatShortDate(o.match_date) : "—"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(o.id, o.bet_label)} className="text-stone-400 hover:text-red-600" title="Excluir">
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
