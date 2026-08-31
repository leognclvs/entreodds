import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useBetJournal, useCreateBetJournalEntry, useDeleteBetJournalEntry, useUpdateBetJournalEntry } from "@/hooks/useTools";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { BetJournalFormInput, ResultadoAposta } from "@/types/tools";

const RESULT_LABEL: Record<ResultadoAposta, string> = { pendente: "Pendente", ganhou: "Ganhou", perdeu: "Perdeu", anulada: "Anulada" };
const RESULT_CLASSES: Record<ResultadoAposta, string> = {
  pendente: "bg-stone-100 text-stone-600",
  ganhou: "bg-emerald-100 text-emerald-800",
  perdeu: "bg-red-100 text-red-800",
  anulada: "bg-amber-100 text-amber-800",
};

/** `profit` sugerido a partir de resultado/odds/stake — o campo continua editável manualmente (ex.: cash-out parcial), isto é só um ponto de partida. */
function sugerirLucro(result: ResultadoAposta, odds: number, stake: number): number | null {
  if (result === "ganhou") return Math.round(stake * (odds - 1) * 100) / 100;
  if (result === "perdeu") return -stake;
  return null;
}

function valorInicial(): BetJournalFormInput {
  return {
    event_description: "",
    market: "",
    odds: 2,
    stake: 10,
    result: "pendente",
    profit: null,
    notes: "",
    placed_at: new Date().toISOString().slice(0, 16),
  };
}

export function BetJournalTab() {
  const { data: entradas, isLoading } = useBetJournal();
  const criar = useCreateBetJournalEntry();
  const atualizar = useUpdateBetJournalEntry();
  const excluir = useDeleteBetJournalEntry();

  const [formAberto, setFormAberto] = useState(false);
  const [form, setForm] = useState<BetJournalFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function atualizarCampo<K extends keyof BetJournalFormInput>(campo: K, valor: BetJournalFormInput[K]) {
    setForm((f) => {
      const proximo = { ...f, [campo]: valor };
      if (campo === "result" || campo === "odds" || campo === "stake") {
        proximo.profit = sugerirLucro(proximo.result, proximo.odds, proximo.stake);
      }
      return proximo;
    });
  }

  async function aoAdicionar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await criar.mutateAsync({ ...form, placed_at: new Date(form.placed_at).toISOString() });
      setForm(valorInicial());
      setFormAberto(false);
    } catch {
      setErro("Não foi possível registrar a aposta.");
    }
  }

  function mudarResultado(id: string, odds: number, stake: number, result: ResultadoAposta) {
    atualizar.mutate({ id, input: { result, profit: sugerirLucro(result, odds, stake) } });
  }

  const lista = entradas ?? [];
  const totalApostado = lista.reduce((s, e) => s + Number(e.stake), 0);
  const lucroTotal = lista.reduce((s, e) => s + Number(e.profit ?? 0), 0);
  const resolvidas = lista.filter((e) => e.result === "ganhou" || e.result === "perdeu");
  const taxaAcerto = resolvidas.length > 0 ? (lista.filter((e) => e.result === "ganhou").length / resolvidas.length) * 100 : null;

  return (
    <div>
      {lista.length > 0 && (
        <div className="mb-6 grid grid-cols-3 gap-4 border border-stone-200 p-4 text-center">
          <div>
            <p className="font-mono text-lg font-bold text-stone-900">R$ {totalApostado.toFixed(2)}</p>
            <p className="text-[10px] tracking-wider text-stone-400 uppercase">Total Apostado</p>
          </div>
          <div>
            <p className={`font-mono text-lg font-bold ${lucroTotal >= 0 ? "text-emerald-700" : "text-red-700"}`}>
              {lucroTotal >= 0 ? "+" : ""}R$ {lucroTotal.toFixed(2)}
            </p>
            <p className="text-[10px] tracking-wider text-stone-400 uppercase">Lucro/Prejuízo</p>
          </div>
          <div>
            <p className="font-mono text-lg font-bold text-stone-900">{taxaAcerto != null ? `${taxaAcerto.toFixed(0)}%` : "—"}</p>
            <p className="text-[10px] tracking-wider text-stone-400 uppercase">Taxa de Acerto</p>
          </div>
        </div>
      )}

      <div className="mb-4 flex justify-end">
        <button
          onClick={() => setFormAberto((v) => !v)}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Registrar Aposta
        </button>
      </div>

      {formAberto && (
        <form onSubmit={aoAdicionar} className="mb-6 space-y-4 border border-stone-200 p-4">
          <div>
            <label className={classeLabel}>Evento</label>
            <input
              required
              placeholder="Ex.: Flamengo x Palmeiras"
              className={classeInput}
              value={form.event_description}
              onChange={(e) => atualizarCampo("event_description", e.target.value)}
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className={classeLabel}>Mercado</label>
              <input placeholder="Ex.: Vencedor" className={classeInput} value={form.market} onChange={(e) => atualizarCampo("market", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Data</label>
              <input type="datetime-local" className={classeInput} value={form.placed_at} onChange={(e) => atualizarCampo("placed_at", e.target.value)} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className={classeLabel}>Odd</label>
              <input type="number" step="0.01" min={1.01} required className={classeInput} value={form.odds} onChange={(e) => atualizarCampo("odds", Number(e.target.value))} />
            </div>
            <div>
              <label className={classeLabel}>Stake (R$)</label>
              <input type="number" step="0.01" min={0} required className={classeInput} value={form.stake} onChange={(e) => atualizarCampo("stake", Number(e.target.value))} />
            </div>
            <div>
              <label className={classeLabel}>Resultado</label>
              <select className={classeInput} value={form.result} onChange={(e) => atualizarCampo("result", e.target.value as ResultadoAposta)}>
                {Object.entries(RESULT_LABEL).map(([id, label]) => (
                  <option key={id} value={id}>{label}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className={classeLabel}>Notas (opcional)</label>
            <textarea className={classeInput} rows={2} value={form.notes} onChange={(e) => atualizarCampo("notes", e.target.value)} />
          </div>
          {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
          <button
            type="submit"
            disabled={criar.isPending}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {criar.isPending ? "Salvando..." : "Registrar"}
          </button>
        </form>
      )}

      {isLoading ? (
        <LoadingState />
      ) : lista.length === 0 ? (
        <EmptyState title="Nenhuma aposta registrada" description="Use o botão acima para começar a registrar suas apostas." />
      ) : (
        <div className="space-y-1">
          {lista.map((e) => (
            <div key={e.id} className="flex items-center gap-3 border-b border-stone-100 py-2.5 text-sm">
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-stone-900">{e.event_description}</p>
                <p className="text-xs text-stone-400">
                  {e.market && `${e.market} · `}odd {Number(e.odds).toFixed(2)} · R$ {Number(e.stake).toFixed(2)}
                </p>
              </div>
              {e.profit != null && (
                <span className={`font-mono text-xs font-bold ${Number(e.profit) >= 0 ? "text-emerald-700" : "text-red-700"}`}>
                  {Number(e.profit) >= 0 ? "+" : ""}R$ {Number(e.profit).toFixed(2)}
                </span>
              )}
              <select
                className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${RESULT_CLASSES[e.result]}`}
                value={e.result}
                onChange={(ev) => mudarResultado(e.id, Number(e.odds), Number(e.stake), ev.target.value as ResultadoAposta)}
              >
                {Object.entries(RESULT_LABEL).map(([id, label]) => (
                  <option key={id} value={id}>{label}</option>
                ))}
              </select>
              <button onClick={() => excluir.mutate(e.id)} className="text-stone-400 hover:text-red-600" title="Excluir">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
