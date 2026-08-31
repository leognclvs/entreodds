import { clsx } from "clsx";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useBoloes, useDeleteBolao, useUpdateBolao } from "@/hooks/useBoloes";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { Bolao, BolaoStatus } from "@/types/boloes";

const STATUS_LABEL: Record<BolaoStatus, string> = { aguardando: "Aguardando início", ativo: "Ativo", finalizado: "Finalizado", pausado: "Pausado" };
const FILTROS: (BolaoStatus | "todos")[] = ["todos", "aguardando", "ativo", "pausado", "finalizado"];

interface EditForm {
  status: BolaoStatus;
  start_date: string;
  end_date: string;
  prize_config_json: string;
}

function paraFormInput(b: Bolao): EditForm {
  return {
    status: b.status,
    start_date: b.start_date.slice(0, 16),
    end_date: b.end_date.slice(0, 16),
    prize_config_json: JSON.stringify(b.prize_config, null, 2),
  };
}

/**
 * Admin de Bolões — descoberta e gestão de TODOS os bolões (não só os que o
 * próprio staff criou), com edição de status/datas/premiação. A gestão fina
 * de cada bolão (puxar partidas, resolver mercados, encerrar) continua na
 * própria página pública `/bolao/:id` (`PullMatchesPanel`/
 * `ResolveMarketPanel`/botão "Encerrar bolão", já staff-gated lá) — esta
 * tela é só o ponto de entrada pra achar o bolão certo e mexer no que é
 * "de cadastro", não "de operação do dia a dia".
 */
export default function AdminBoloes() {
  const [filtro, setFiltro] = useState<BolaoStatus | "todos">("todos");
  const { data: boloes, isLoading } = useBoloes(filtro === "todos" ? undefined : filtro);
  const atualizar = useUpdateBolao();
  const excluir = useDeleteBolao();

  const [editando, setEditando] = useState<Bolao | null>(null);
  const [form, setForm] = useState<EditForm | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  function abrirEdicao(b: Bolao) {
    setEditando(b);
    setForm(paraFormInput(b));
    setErro(null);
  }

  function atualizarCampo<K extends keyof EditForm>(campo: K, valor: EditForm[K]) {
    setForm((f) => (f ? { ...f, [campo]: valor } : f));
  }

  async function aoSubmeter(event: React.FormEvent) {
    event.preventDefault();
    if (!editando || !form) return;
    setErro(null);
    let prize_config;
    try {
      prize_config = JSON.parse(form.prize_config_json);
    } catch {
      setErro('Premiação (JSON) inválida — formato esperado: [{"position": 1, "tackle": 500}, ...]');
      return;
    }
    try {
      await atualizar.mutateAsync({
        id: editando.id,
        input: { status: form.status, start_date: form.start_date, end_date: form.end_date, prize_config },
      });
      setEditando(null);
    } catch {
      setErro("Não foi possível salvar o bolão.");
    }
  }

  function handleExcluir(b: Bolao) {
    if (!window.confirm(`Excluir o bolão "${b.name}"? Todos os palpites e participações são apagados junto.`)) return;
    excluir.mutate(b.id);
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Bolões</h2>
          <p className="text-sm text-stone-500">Gestão de todos os bolões da plataforma.</p>
        </div>
        <Link
          to="/boloes/criar"
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Novo Bolão
        </Link>
      </div>

      <div className="mb-4 flex flex-wrap gap-1">
        {FILTROS.map((f) => (
          <button
            key={f}
            onClick={() => setFiltro(f)}
            className={clsx(
              "border px-3 py-1.5 text-xs font-semibold uppercase",
              filtro === f ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 text-stone-500 hover:border-stone-400",
            )}
          >
            {f === "todos" ? "Todos" : STATUS_LABEL[f]}
          </button>
        ))}
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !boloes || boloes.length === 0 ? (
        <EmptyState title="Nenhum bolão encontrado" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">Competição</th>
                <th className="py-2 text-center">Status</th>
                <th className="py-2 text-right">Período</th>
                <th className="w-20 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {boloes.map((b) => (
                <tr key={b.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <Link to={`/bolao/${b.id}`} className="font-semibold text-stone-900 hover:underline">
                      {b.name}
                    </Link>
                  </td>
                  <td className="py-2.5 text-stone-500">{b.competition || "—"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => abrirEdicao(b)} className="text-xs font-semibold text-stone-600 hover:text-stone-900 hover:underline">
                      {STATUS_LABEL[b.status]}
                    </button>
                  </td>
                  <td className="py-2.5 text-right text-xs text-stone-400">
                    {new Date(b.start_date).toLocaleDateString("pt-BR")} – {new Date(b.end_date).toLocaleDateString("pt-BR")}
                  </td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(b)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {editando && form && (
        <AdminModal title={`Editar "${editando.name}"`} onClose={() => setEditando(null)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Status</label>
              <select className={classeInput} value={form.status} onChange={(e) => atualizarCampo("status", e.target.value as BolaoStatus)}>
                {(Object.keys(STATUS_LABEL) as BolaoStatus[]).map((s) => (
                  <option key={s} value={s}>
                    {STATUS_LABEL[s]}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Início</label>
                <input type="datetime-local" className={classeInput} value={form.start_date} onChange={(e) => atualizarCampo("start_date", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Fim</label>
                <input type="datetime-local" className={classeInput} value={form.end_date} onChange={(e) => atualizarCampo("end_date", e.target.value)} />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Premiação em Tackle (JSON)</label>
              <textarea
                className={`${classeInput} font-mono text-xs`}
                rows={4}
                value={form.prize_config_json}
                onChange={(e) => atualizarCampo("prize_config_json", e.target.value)}
              />
              <p className="mt-1 text-[10px] text-stone-400">Ex.: [{"{"}"position": 1, "tackle": 500{"}"}, {"{"}"position": 2, "tackle": 200{"}"}]</p>
            </div>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button
                type="submit"
                disabled={atualizar.isPending}
                className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
              >
                {atualizar.isPending ? "Salvando..." : "Salvar"}
              </button>
              <button type="button" onClick={() => setEditando(null)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
