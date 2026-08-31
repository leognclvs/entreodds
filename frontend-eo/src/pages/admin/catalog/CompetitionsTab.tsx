import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminCompetitions, useCreateCompetition, useDeleteCompetition, useUpdateCompetition } from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { CompetitionAdmin, CompetitionFormInput, CompetitionFormat } from "@/types/catalogAdmin";

const FORMATOS: { id: CompetitionFormat; label: string }[] = [
  { id: "liga", label: "Liga (pontos corridos)" },
  { id: "copa", label: "Copa (mata-mata)" },
  { id: "misto", label: "Misto (grupos + mata-mata)" },
];

function valorInicial(): CompetitionFormInput {
  return { name: "", short_name: "", country: "", season_label: "", format: "liga", level: 1, oddspedia_url: "" };
}

function paraFormInput(c: CompetitionAdmin): CompetitionFormInput {
  return {
    name: c.name,
    short_name: c.short_name,
    country: c.country,
    season_label: c.season_label,
    format: c.format,
    level: c.level,
    oddspedia_url: c.oddspedia_url ?? "",
  };
}

export function CompetitionsTab() {
  const { data: competicoes, isLoading } = useAdminCompetitions();
  const criar = useCreateCompetition();
  const atualizar = useUpdateCompetition();
  const excluir = useDeleteCompetition();

  const [editando, setEditando] = useState<CompetitionAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<CompetitionFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(c: CompetitionAdmin) {
    setEditando(c);
    setForm(paraFormInput(c));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof CompetitionFormInput>(campo: K, valor: CompetitionFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, input: form });
      else await criar.mutateAsync(form);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar a competição (verifique se o nome já não está em uso).");
    }
  }

  function handleExcluir(c: CompetitionAdmin) {
    if (!window.confirm(`Excluir a competição "${c.name}"? Times/partidas vinculados perdem essa referência.`)) return;
    excluir.mutate(c.id);
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{competicoes?.length ?? 0} competições cadastradas.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Nova Competição
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !competicoes || competicoes.length === 0 ? (
        <EmptyState title="Nenhuma competição cadastrada" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">País</th>
                <th className="py-2 text-left">Formato</th>
                <th className="w-14 py-2 text-center">Nível</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {competicoes.map((c) => (
                <tr key={c.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(c)} className="font-semibold text-stone-900 hover:underline">
                      {c.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{c.country || "—"}</td>
                  <td className="py-2.5 text-stone-500 capitalize">{c.format}</td>
                  <td className="py-2.5 text-center text-stone-500">{c.level}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(c)} className="text-stone-400 hover:text-red-600" title="Excluir">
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
        <AdminModal title={editando ? "Editar Competição" : "Nova Competição"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Nome</label>
              <input required className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Nome curto</label>
                <input className={classeInput} value={form.short_name} onChange={(e) => atualizarCampo("short_name", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>País</label>
                <input className={classeInput} value={form.country} onChange={(e) => atualizarCampo("country", e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Formato</label>
                <select className={classeInput} value={form.format} onChange={(e) => atualizarCampo("format", e.target.value as CompetitionFormat)}>
                  {FORMATOS.map((f) => (
                    <option key={f.id} value={f.id}>{f.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={classeLabel}>Nível (1 = elite)</label>
                <input
                  type="number"
                  min={1}
                  className={classeInput}
                  value={form.level}
                  onChange={(e) => atualizarCampo("level", Number(e.target.value))}
                />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Rótulo de temporada (legado, ex.: "2024/25")</label>
              <input className={classeInput} value={form.season_label} onChange={(e) => atualizarCampo("season_label", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Logo</label>
              <input
                type="file"
                accept="image/*"
                className="text-sm text-stone-600"
                onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)}
              />
            </div>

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
