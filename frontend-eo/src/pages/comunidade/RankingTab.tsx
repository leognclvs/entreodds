import { useState } from "react";
import { legacyGamesEnabled } from "@/config/productFeatures";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useCompetitions } from "@/hooks/useCatalog";
import { useRanking } from "@/hooks/useSocial";
import { RANKING_SCOPE_LABEL, type RankingScope } from "@/types/social";

const ESCOPOS: RankingScope[] = ["geral", "semana", "mes", "temporada", "campeonato", "pais"];

function corReputacao(categoria: string): string {
  const c = categoria.toLowerCase();
  if (c.includes("expert") || c.includes("mestre") || c.includes("lend")) return "text-amber-700";
  if (c.includes("bom") || c.includes("pro")) return "text-emerald-700";
  if (c.includes("ruim") || c.includes("fraco")) return "text-red-600";
  return "text-stone-600";
}

export function RankingTab() {
  const [busca, setBusca] = useState("");
  const [escopo, setEscopo] = useState<RankingScope>("geral");
  const [competitionName, setCompetitionName] = useState("");
  const [country, setCountry] = useState("");

  const { data: competicoes } = useCompetitions();
  const { data: ranking, isLoading } = useRanking({
    search: busca || undefined,
    scope: escopo,
    competition: escopo === "campeonato" ? competitionName || undefined : undefined,
    country: escopo === "pais" ? country || undefined : undefined,
  });

  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-3">
        <select
          className="border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-700 focus:border-stone-900 focus:outline-none"
          value={escopo}
          onChange={(e) => setEscopo(e.target.value as RankingScope)}
        >
          {ESCOPOS.filter(s => legacyGamesEnabled || s === "geral").map((s) => (
            <option key={s} value={s}>{RANKING_SCOPE_LABEL[s]}</option>
          ))}
        </select>

        {escopo === "campeonato" && (
          <select
            className="border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-700 focus:border-stone-900 focus:outline-none"
            value={competitionName}
            onChange={(e) => setCompetitionName(e.target.value)}
          >
            <option value="">Selecione a competição...</option>
            {(competicoes ?? []).map((c) => (
              <option key={c.id} value={c.name}>{c.name}</option>
            ))}
          </select>
        )}

        {escopo === "pais" && (
          <input
            placeholder="País (ex.: Brasil)"
            className="border border-stone-300 bg-paper px-3 py-2 text-sm focus:border-stone-900 focus:outline-none"
            value={country}
            onChange={(e) => setCountry(e.target.value)}
          />
        )}

        <input
          placeholder="Buscar usuário..."
          className="w-full max-w-xs border border-stone-300 bg-paper px-3 py-2 text-sm focus:border-stone-900 focus:outline-none"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !ranking || ranking.length === 0 ? (
        <EmptyState title="Nenhum usuário no ranking ainda" description="O ranking considera quem já fez pelo menos um palpite." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="w-10 py-2 text-center">#</th>
                <th className="py-2 text-left">Usuário</th>
                <th className="py-2 text-left">Categoria</th>
                <th className="w-16 py-2 text-center">Nível</th>
                <th className="w-20 py-2 text-center">Reputação</th>
                <th className="w-16 py-2 text-center">Palpites</th>
                <th className="w-16 py-2 text-center">V/D</th>
                {legacyGamesEnabled && <th className="w-16 py-2 text-center">ROI</th>}
                <th className="w-16 py-2 text-center">Sequência</th>
              </tr>
            </thead>
            <tbody>
              {ranking.map((r, i) => (
                <tr key={r.user_id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2 text-center font-mono text-stone-400">{i + 1}</td>
                  <td className="py-2">
                    <Link to={`/perfil/${r.username}`} className="font-semibold text-stone-900 hover:underline">
                      {r.username}
                    </Link>
                  </td>
                  <td className={`py-2 font-semibold ${corReputacao(r.reputation_category)}`}>{r.reputation_category}</td>
                  <td className="py-2 text-center font-mono text-stone-600">{r.level}</td>
                  <td className="py-2 text-center font-mono font-bold text-stone-900">{Number(r.reputation).toFixed(1)}</td>
                  <td className="py-2 text-center text-stone-600">{r.total_predictions}</td>
                  <td className="py-2 text-center text-stone-600">
                    {r.wins}/{r.losses}
                  </td>
                  {legacyGamesEnabled && <td className={`py-2 text-center font-mono ${Number(r.roi) >= 0 ? "text-emerald-700" : "text-red-700"}`}>
                    {Number(r.roi) >= 0 ? "+" : ""}
                    {(Number(r.roi) * 100).toFixed(1)}%
                  </td>}
                  <td className="py-2 text-center text-stone-600">{r.current_streak}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
