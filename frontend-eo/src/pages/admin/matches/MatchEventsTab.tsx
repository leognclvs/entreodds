import { Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminMatchEvents, useCreateMatchEvent, useDeleteMatchEvent } from "@/hooks/useAdminMatches";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import { MATCH_EVENT_TYPE_LABEL } from "@/types/catalogAdmin";
import type { MatchEventFormInput, MatchEventType, MatchSide } from "@/types/catalogAdmin";

function valorInicial(): MatchEventFormInput {
  return { type: "goal", minute: 1, team: "home", player_name: "", player: null, assist_player_name: "", description: "" };
}

/** Aba "Eventos": lista minuto a minuto + formulário de adicionar (uma linha por vez — sem importação em lote nesta primeira versão). */
export function MatchEventsTab({ matchId, homeTeamName, awayTeamName }: { matchId: string; homeTeamName: string; awayTeamName: string }) {
  const { data: eventos, isLoading } = useAdminMatchEvents(matchId);
  const criar = useCreateMatchEvent();
  const excluir = useDeleteMatchEvent();

  const [novo, setNovo] = useState<MatchEventFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function atualizarCampo<K extends keyof MatchEventFormInput>(campo: K, valor: MatchEventFormInput[K]) {
    setNovo((n) => ({ ...n, [campo]: valor }));
  }

  async function aoAdicionar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await criar.mutateAsync({ matchId, input: novo });
      setNovo({ ...valorInicial(), minute: novo.minute });
    } catch {
      setErro("Não foi possível adicionar o evento.");
    }
  }

  const ordenados = [...(eventos ?? [])].sort((a, b) => a.minute - b.minute);

  return (
    <div>
      <form onSubmit={aoAdicionar} className="mb-6 grid grid-cols-2 gap-3 border border-stone-200 p-4 sm:grid-cols-6">
        <div>
          <label className={classeLabel}>Min.</label>
          <input
            type="number"
            min={1}
            required
            className={classeInput}
            value={novo.minute}
            onChange={(e) => atualizarCampo("minute", Number(e.target.value))}
          />
        </div>
        <div className="col-span-2 sm:col-span-2">
          <label className={classeLabel}>Tipo</label>
          <select className={classeInput} value={novo.type} onChange={(e) => atualizarCampo("type", e.target.value as MatchEventType)}>
            {Object.entries(MATCH_EVENT_TYPE_LABEL).map(([id, label]) => (
              <option key={id} value={id}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Time</label>
          <select className={classeInput} value={novo.team} onChange={(e) => atualizarCampo("team", e.target.value as MatchSide)}>
            <option value="home">{homeTeamName || "Casa"}</option>
            <option value="away">{awayTeamName || "Visitante"}</option>
          </select>
        </div>
        <div className="col-span-2 sm:col-span-1">
          <label className={classeLabel}>Jogador</label>
          <input required className={classeInput} value={novo.player_name} onChange={(e) => atualizarCampo("player_name", e.target.value)} />
        </div>
        <div className="col-span-2 sm:col-span-1">
          <label className={classeLabel}>Assistência / Substituído</label>
          <input className={classeInput} value={novo.assist_player_name} onChange={(e) => atualizarCampo("assist_player_name", e.target.value)} />
        </div>
        <div className="col-span-2 flex items-end sm:col-span-6">
          <button
            type="submit"
            disabled={criar.isPending}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            Adicionar Evento
          </button>
        </div>
        {erro && <p className="col-span-6 border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
      </form>

      {isLoading ? (
        <LoadingState />
      ) : ordenados.length === 0 ? (
        <EmptyState title="Nenhum evento registrado ainda" />
      ) : (
        <div className="space-y-1">
          {ordenados.map((ev) => (
            <div key={ev.id} className="flex items-center gap-3 border-b border-stone-100 py-2 text-sm">
              <span className="w-10 shrink-0 font-mono text-xs text-stone-400">{ev.minute}'</span>
              <span className="w-32 shrink-0 text-xs text-stone-400 uppercase">{MATCH_EVENT_TYPE_LABEL[ev.type]}</span>
              <span className="w-20 shrink-0 text-xs text-stone-400">{ev.team === "home" ? homeTeamName : awayTeamName}</span>
              <span className="flex-1 font-semibold text-stone-900">
                {ev.player_name}
                {ev.assist_player_name && <span className="font-normal text-stone-400"> — {ev.assist_player_name}</span>}
              </span>
              <button
                onClick={() => excluir.mutate({ id: ev.id, matchId })}
                className="text-stone-400 hover:text-red-600"
                title="Excluir"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
