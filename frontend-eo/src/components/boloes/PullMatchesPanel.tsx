import { Download } from "lucide-react";
import { useMemo, useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { useCompetitionMatches, useCompetitions, useCompetitionSeasons } from "@/hooks/useCatalog";
import { usePullMatchesIntoBolao } from "@/hooks/useBoloes";
import type { BolaoMatch } from "@/types/boloes";

/**
 * Painel staff (mostrado condicionalmente por `BolaoPage.tsx`) pra puxar
 * partidas reais do catálogo pra dentro do bolão — gera odds automaticamente
 * via motor de previsão (`POST .../puxar-partidas/`, ver
 * `apps.boloes.services.pull_matches_into_bolao`). Sem isso, a única forma
 * de povoar um bolão seria criar `BolaoMatch`/`BolaoMatchOdds` na mão pela
 * API/admin.
 */
export function PullMatchesPanel({ bolaoId, partidasJaNoBolao }: { bolaoId: string; partidasJaNoBolao: BolaoMatch[] }) {
  const [competitionId, setCompetitionId] = useState("");
  const [seasonId, setSeasonId] = useState("");
  const [selecionadas, setSelecionadas] = useState<Set<string>>(new Set());

  const { data: competicoes } = useCompetitions();
  const { data: temporadas } = useCompetitionSeasons(competitionId || undefined);
  const { data: partidas, isLoading } = useCompetitionMatches(competitionId || undefined, seasonId || undefined);
  const puxar = usePullMatchesIntoBolao(bolaoId);

  const idsJaPuxados = useMemo(
    () => new Set(partidasJaNoBolao.map((m) => m.source_match).filter((v): v is string => Boolean(v))),
    [partidasJaNoBolao],
  );
  const disponiveis = useMemo(
    () => (partidas ?? []).filter((m) => m.status === "scheduled" && !idsJaPuxados.has(m.id)),
    [partidas, idsJaPuxados],
  );

  function toggle(id: string) {
    setSelecionadas((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function handlePuxar() {
    if (selecionadas.size === 0) return;
    puxar.mutate([...selecionadas], { onSuccess: () => setSelecionadas(new Set()) });
  }

  return (
    <div className="mb-6 border border-dashed border-stone-300 bg-stone-50 p-4">
      <p className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Puxar partidas do catálogo (staff)</p>
      <div className="mb-3 flex flex-wrap gap-3">
        <select
          className="border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-700"
          value={competitionId}
          onChange={(e) => { setCompetitionId(e.target.value); setSeasonId(""); }}
        >
          <option value="">Competição...</option>
          {(competicoes ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select
          className="border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-700"
          value={seasonId}
          onChange={(e) => setSeasonId(e.target.value)}
          disabled={!competitionId}
        >
          <option value="">Temporada...</option>
          {(temporadas ?? []).map((s) => (
            <option key={s.id} value={s.id}>{s.name}</option>
          ))}
        </select>
      </div>

      {isLoading && <LoadingState />}

      {!isLoading && competitionId && seasonId && disponiveis.length === 0 && (
        <p className="text-xs text-stone-400">Nenhuma partida agendada disponível para puxar.</p>
      )}

      {disponiveis.length > 0 && (
        <>
          <div className="mb-3 max-h-56 overflow-y-auto border border-stone-200 bg-paper">
            {disponiveis.map((m) => (
              <label key={m.id} className="flex items-center gap-2 border-b border-stone-100 px-3 py-2 text-sm last:border-0 hover:bg-stone-50">
                <input type="checkbox" checked={selecionadas.has(m.id)} onChange={() => toggle(m.id)} />
                <span className="flex-1">{m.home_team_name} vs {m.away_team_name}</span>
                <span className="text-xs text-stone-400">{new Date(m.date).toLocaleDateString("pt-BR")}</span>
              </label>
            ))}
          </div>
          <button
            onClick={handlePuxar}
            disabled={selecionadas.size === 0 || puxar.isPending}
            className="inline-flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" /> {puxar.isPending ? "Puxando..." : `Puxar ${selecionadas.size} partida(s)`}
          </button>
        </>
      )}

      {puxar.data && (
        <p className="mt-3 text-xs text-stone-500">
          {puxar.data.criadas} criada(s), {puxar.data.ja_existentes} já existente(s)
          {puxar.data.sem_previsao.length > 0 && `, ${puxar.data.sem_previsao.length} sem histórico suficiente para prever`}.
        </p>
      )}
    </div>
  );
}
