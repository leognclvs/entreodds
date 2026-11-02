import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { ImageUrlField } from "@/components/admin/ImageUrlField";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminTeams, useCreateTeam, useDeleteTeam, useUpdateTeam } from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { TeamAdmin, TeamFormInput } from "@/types/catalogAdmin";

function valorInicial(): TeamFormInput {
  return { name: "", short_name: "", country: "", history: "", founded_year: null, stadium: "", colors: "" };
}

function paraFormInput(t: TeamAdmin): TeamFormInput {
  return {
    name: t.name,
    short_name: t.short_name,
    country: t.country,
    history: t.history,
    founded_year: t.founded_year,
    stadium: t.stadium,
    colors: t.colors,
  };
}

export function TeamsTab() {
  const { data: times, isLoading } = useAdminTeams();
  const criar = useCreateTeam();
  const atualizar = useUpdateTeam();
  const excluir = useDeleteTeam();
  const [busca, setBusca] = useState("");
  const [pais, setPais] = useState("");
  const [pagina, setPagina] = useState(1);
  const normalizar = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filtrados = (times ?? []).filter((t) => (!pais || t.country === pais) && normalizar(`${t.name} ${t.short_name} ${t.stadium}`).includes(normalizar(busca)));
  const visiveis = filtrados.slice((pagina - 1) * 40, pagina * 40);

  const [editando, setEditando] = useState<TeamAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<TeamFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(t: TeamAdmin) {
    setEditando(t);
    setForm(paraFormInput(t));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof TeamFormInput>(campo: K, valor: TeamFormInput[K]) {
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
      setErro("Não foi possível salvar o time.");
    }
  }

  function handleExcluir(t: TeamAdmin) {
    if (!window.confirm(`Excluir o time "${t.name}"? Jogadores/partidas vinculados perdem essa referência.`)) return;
    excluir.mutate(t.id);
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{times?.length ?? 0} times cadastrados.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Novo Time
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !times || times.length === 0 ? (
        <EmptyState title="Nenhum time cadastrado" />
      ) : (
        <div className="overflow-x-auto">
          <div className="mb-4 flex flex-wrap gap-3">
            <input aria-label="Buscar time" className={classeInput} placeholder="Buscar nome, sigla ou estádio" value={busca} onChange={(e) => { setBusca(e.target.value); setPagina(1); }} />
            <select aria-label="Filtrar país" className={classeInput} value={pais} onChange={(e) => { setPais(e.target.value); setPagina(1); }}><option value="">Todos os países</option>{Array.from(new Set((times ?? []).map((t) => t.country).filter(Boolean))).sort().map((c) => <option key={c}>{c}</option>)}</select>
            <p className="text-xs text-stone-500">{filtrados.length} encontrados</p>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">País</th>
                <th className="py-2 text-left">Estádio</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((t) => (
                <tr key={t.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    {t.logo && <img src={t.logo} alt="" className="mr-2 inline-block h-8 w-8 object-contain" />}
                    <button onClick={() => abrirEdicao(t)} className="font-semibold text-stone-900 hover:underline">
                      {t.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{t.country || "—"}</td>
                  <td className="py-2.5 text-stone-500">{t.stadium || "—"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(t)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-4 flex gap-3 text-sm"><button disabled={pagina <= 1} onClick={() => setPagina((p) => p - 1)}>Anterior</button><span>Página {pagina} de {Math.max(1, Math.ceil(filtrados.length / 40))}</span><button disabled={pagina * 40 >= filtrados.length} onClick={() => setPagina((p) => p + 1)}>Próxima</button></div>
        </div>
      )}

      {modalAberto && (
        <AdminModal title={editando ? "Editar Time" : "Novo Time"} onClose={() => setModalAberto(false)}>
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
                <label className={classeLabel}>País (da competição)</label>
                <input className={classeInput} value={form.country} onChange={(e) => atualizarCampo("country", e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Estádio</label>
                <input className={classeInput} value={form.stadium} onChange={(e) => atualizarCampo("stadium", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Ano de fundação</label>
                <input
                  type="number"
                  className={classeInput}
                  value={form.founded_year ?? ""}
                  onChange={(e) => atualizarCampo("founded_year", e.target.value === "" ? null : Number(e.target.value))}
                />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Cores (texto livre, ex.: "Vermelho e Preto")</label>
              <input className={classeInput} value={form.colors} onChange={(e) => atualizarCampo("colors", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>História (opcional)</label>
              <textarea className={classeInput} rows={3} value={form.history} onChange={(e) => atualizarCampo("history", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Escudo</label>
              <input
                type="file"
                accept="image/*"
                className="text-sm text-stone-600"
                onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)}
              />
              <ImageUrlField value={form.image_url ?? ""} onChange={(v) => atualizarCampo("image_url", v)} currentImage={editando?.logo} />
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
