import { Plus } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useCreateLigaTemporada, useFormarGrupos, useLigaTemporadas, useProcessarFimTemporada } from "@/hooks/useLiga";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { LigaTemporadaStatus } from "@/types/liga";

const STATUS_LABEL: Record<LigaTemporadaStatus, string> = { planejada: "Planejada", ativa: "Ativa", encerrada: "Encerrada" };

/**
 * Aba "Temporadas" — os dois botões de operação da Liga que só existiam
 * como função de serviço/management command antes (`formar_grupos`/
 * `processar_fim_temporada` — os endpoints DRF já existiam em
 * `LigaTemporadaViewSet`, só faltava o frontend consumir), mais criação de
 * temporada nova.
 */
export function TemporadasTab() {
  const { data: temporadas, isLoading } = useLigaTemporadas();
  const criar = useCreateLigaTemporada();
  const formarGrupos = useFormarGrupos();
  const processarFim = useProcessarFimTemporada();

  const [mostrarForm, setMostrarForm] = useState(false);
  const [numero, setNumero] = useState(1);
  const [dataInicio, setDataInicio] = useState("");
  const [dataFim, setDataFim] = useState("");
  const [duracaoDias, setDuracaoDias] = useState(7);
  const [mensagens, setMensagens] = useState<Record<string, string>>({});

  async function handleCriar(event: React.FormEvent) {
    event.preventDefault();
    await criar.mutateAsync({ numero, data_inicio: dataInicio, data_fim: dataFim, duracao_dias: duracaoDias });
    setMostrarForm(false);
    setNumero((n) => n + 1);
  }

  async function handleFormarGrupos(id: string) {
    const resultado = await formarGrupos.mutateAsync(id);
    setMensagens((m) => ({ ...m, [id]: `${resultado.usuarios_alocados} usuário(s) alocado(s).` }));
  }

  async function handleProcessarFim(id: string) {
    if (!window.confirm("Processar fim de temporada? Promove/rebaixa todo mundo e encerra — não pode ser desfeito.")) return;
    const resultado = await processarFim.mutateAsync(id);
    setMensagens((m) => ({ ...m, [id]: `${resultado.grupos_processados} grupo(s) processado(s), ${resultado.recompensas} recompensa(s) concedida(s).` }));
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{temporadas?.length ?? 0} temporadas.</p>
        <button
          onClick={() => setMostrarForm((v) => !v)}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Nova Temporada
        </button>
      </div>

      {mostrarForm && (
        <form onSubmit={handleCriar} className="mb-6 grid grid-cols-2 gap-3 border border-stone-200 bg-white p-4 sm:grid-cols-4">
          <div>
            <label className={classeLabel}>Número</label>
            <input type="number" min={1} className={classeInput} value={numero} onChange={(e) => setNumero(Number(e.target.value))} />
          </div>
          <div>
            <label className={classeLabel}>Duração (dias)</label>
            <input type="number" min={1} className={classeInput} value={duracaoDias} onChange={(e) => setDuracaoDias(Number(e.target.value))} />
          </div>
          <div>
            <label className={classeLabel}>Início</label>
            <input type="datetime-local" className={classeInput} value={dataInicio} onChange={(e) => setDataInicio(e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Fim</label>
            <input type="datetime-local" className={classeInput} value={dataFim} onChange={(e) => setDataFim(e.target.value)} />
          </div>
          <button
            type="submit"
            disabled={criar.isPending || !dataInicio || !dataFim}
            className="col-span-2 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50 sm:col-span-4"
          >
            {criar.isPending ? "Criando..." : "Criar temporada"}
          </button>
        </form>
      )}

      {isLoading ? (
        <LoadingState />
      ) : !temporadas || temporadas.length === 0 ? (
        <EmptyState title="Nenhuma temporada cadastrada" />
      ) : (
        <div className="space-y-3">
          {temporadas.map((t) => (
            <div key={t.id} className="border border-stone-200 bg-white p-4">
              <div className="mb-2 flex items-center justify-between">
                <div>
                  <span className="font-serif text-base font-bold text-stone-900">Temporada {t.numero}</span>
                  <span className="ml-2 text-xs font-semibold text-stone-500 uppercase">{STATUS_LABEL[t.status]}</span>
                </div>
                <span className="text-xs text-stone-400">
                  {new Date(t.data_inicio).toLocaleDateString("pt-BR")} – {new Date(t.data_fim).toLocaleDateString("pt-BR")}
                </span>
              </div>

              {t.status === "ativa" && (
                <div className="flex flex-wrap items-center gap-3 border-t border-stone-100 pt-3">
                  <button
                    onClick={() => handleFormarGrupos(t.id)}
                    disabled={formarGrupos.isPending}
                    className="border border-stone-300 px-3 py-1.5 text-[11px] font-bold text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-50"
                  >
                    {formarGrupos.isPending ? "Formando..." : "Formar grupos"}
                  </button>
                  <button
                    onClick={() => handleProcessarFim(t.id)}
                    disabled={processarFim.isPending}
                    className="border border-red-300 px-3 py-1.5 text-[11px] font-bold text-red-600 uppercase hover:bg-red-50 disabled:opacity-50"
                  >
                    {processarFim.isPending ? "Processando..." : "Processar fim de temporada"}
                  </button>
                </div>
              )}

              {mensagens[t.id] && <p className="mt-2 text-xs text-emerald-700">{mensagens[t.id]}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
