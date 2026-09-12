import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminCompetitions, useAdminSeasons, useCreateSeason, useDeleteSeason, useUpdateSeason } from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { SeasonAdmin, SeasonFormInput, SeasonStatus } from "@/types/catalogAdmin";

const STATUSES: { id: SeasonStatus; label: string }[] = [
  { id: "upcoming", label: "Programada" },
  { id: "active", label: "Em andamento" },
  { id: "finished", label: "Encerrada" },
];

function valorInicial(): SeasonFormInput {
  const anoAtual = new Date().getFullYear();
  return {
    name: String(anoAtual),
    year_start: anoAtual,
    year_end: anoAtual,
    is_current: false,
    competition: null,
    status: "upcoming",
    start_date: "",
    end_date: "",
  };
}

function paraFormInput(s: SeasonAdmin): SeasonFormInput {
  return {
    name: s.name,
    year_start: s.year_start,
    year_end: s.year_end,
    is_current: s.is_current,
    competition: s.competition,
    status: s.status,
    start_date: s.start_date ?? "",
    end_date: s.end_date ?? "",
  };
}

export function SeasonsTab() {
  const { data: temporadas, isLoading } = useAdminSeasons();
  const { data: competicoes } = useAdminCompetitions();
  const criar = useCreateSeason();
  const atualizar = useUpdateSeason();
  const excluir = useDeleteSeason();

  const [editando, setEditando] = useState<SeasonAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<SeasonFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(s: SeasonAdmin) {
    setEditando(s);
    setForm(paraFormInput(s));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof SeasonFormInput>(campo: K, valor: SeasonFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    const payload: SeasonFormInput = {
      ...form,
      start_date: form.start_date || "",
      end_date: form.end_date || "",
    };
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, input: payload });
      else await criar.mutateAsync(payload);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar a temporada.");
    }
  }

  function handleExcluir(s: SeasonAdmin) {
    if (!window.confirm(`Excluir a temporada "${s.name}"?`)) return;
    excluir.mutate(s.id);
  }

  function nomeCompeticao(id: string | null) {
    return (competicoes ?? []).find((c) => c.id === id)?.name ?? "—";
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{temporadas?.length ?? 0} temporadas cadastradas.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Nova Temporada
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !temporadas || temporadas.length === 0 ? (
        <EmptyState title="Nenhuma temporada cadastrada" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">Competição</th>
                <th className="py-2 text-left">Status</th>
                <th className="w-16 py-2 text-center">Atual</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {temporadas.map((s) => (
                <tr key={s.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(s)} className="font-semibold text-stone-900 hover:underline">
                      {s.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{nomeCompeticao(s.competition)}</td>
                  <td className="py-2.5 text-stone-500 capitalize">{s.status}</td>
                  <td className="py-2.5 text-center">{s.is_current && <span className="text-emerald-600">●</span>}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(s)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalAberto && (
        <AdminModal title={editando ? "Editar Temporada" : "Nova Temporada"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Competição</label>
              <select
                className={classeInput}
                value={form.competition ?? ""}
                onChange={(e) => atualizarCampo("competition", e.target.value || null)}
              >
                <option value="">— Nenhuma —</option>
                {(competicoes ?? []).map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={classeLabel}>Nome (ex.: "2024/25")</label>
              <input required className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Ano inicial</label>
                <input
                  type="number"
                  required
                  className={classeInput}
                  value={form.year_start}
                  onChange={(e) => atualizarCampo("year_start", Number(e.target.value))}
                />
              </div>
              <div>
                <label className={classeLabel}>Ano final</label>
                <input
                  type="number"
                  required
                  className={classeInput}
                  value={form.year_end}
                  onChange={(e) => atualizarCampo("year_end", Number(e.target.value))}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Início</label>
                <input type="date" className={classeInput} value={form.start_date} onChange={(e) => atualizarCampo("start_date", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Fim</label>
                <input type="date" className={classeInput} value={form.end_date} onChange={(e) => atualizarCampo("end_date", e.target.value)} />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Status</label>
              <select className={classeInput} value={form.status} onChange={(e) => atualizarCampo("status", e.target.value as SeasonStatus)}>
                {STATUSES.map((s) => (
                  <option key={s.id} value={s.id}>{s.label}</option>
                ))}
              </select>
            </div>
            <label className="flex items-center gap-2 text-sm font-semibold text-stone-700">
              <input
                type="checkbox"
                className="h-4 w-4 accent-stone-900"
                checked={form.is_current}
                onChange={(e) => atualizarCampo("is_current", e.target.checked)}
              />
              Temporada atual (usada como padrão nas telas de estatísticas)
            </label>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button
                type="submit"
                disabled={salvando}
                className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
              >
                {salvando ? "Salvando..." : editando ? "Salvar" : "Criar"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
