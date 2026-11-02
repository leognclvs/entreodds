import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { ImageUrlField } from "@/components/admin/ImageUrlField";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminPlayers, useAdminTeams, useCreatePlayer, useDeletePlayer, useUpdatePlayer } from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { PlayerAdmin, PlayerFormInput } from "@/types/catalogAdmin";

function valorInicial(): PlayerFormInput {
  return { name: "", team: null, position: "", nationality: "", age: null, number: null };
}

function paraFormInput(p: PlayerAdmin): PlayerFormInput {
  return { name: p.name, team: p.team, position: p.position, nationality: p.nationality, age: p.age, number: p.number };
}

export function PlayersTab() {
  const { data: jogadores, isLoading } = useAdminPlayers();
  const { data: times } = useAdminTeams();
  const criar = useCreatePlayer();
  const atualizar = useUpdatePlayer();
  const excluir = useDeletePlayer();
  const [busca, setBusca] = useState("");
  const [timeFiltro, setTimeFiltro] = useState("");
  const [pagina, setPagina] = useState(1);
  const normalizar = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filtrados = (jogadores ?? []).filter((p) => (!timeFiltro || p.team === timeFiltro) && normalizar(`${p.name} ${p.nationality} ${p.position}`).includes(normalizar(busca)));
  const visiveis = filtrados.slice((pagina - 1) * 40, pagina * 40);

  const [editando, setEditando] = useState<PlayerAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<PlayerFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(p: PlayerAdmin) {
    setEditando(p);
    setForm(paraFormInput(p));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof PlayerFormInput>(campo: K, valor: PlayerFormInput[K]) {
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
      setErro("Não foi possível salvar o jogador.");
    }
  }

  function handleExcluir(p: PlayerAdmin) {
    if (!window.confirm(`Excluir o jogador "${p.name}"?`)) return;
    excluir.mutate(p.id);
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{jogadores?.length ?? 0} jogadores cadastrados.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Novo Jogador
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !jogadores || jogadores.length === 0 ? (
        <EmptyState title="Nenhum jogador cadastrado" />
      ) : (
        <div className="overflow-x-auto">
          <div className="mb-4 flex flex-wrap gap-3">
            <input aria-label="Buscar jogador" className={classeInput} placeholder="Buscar nome, nacionalidade ou posição" value={busca} onChange={(e) => { setBusca(e.target.value); setPagina(1); }} />
            <select aria-label="Filtrar time" className={classeInput} value={timeFiltro} onChange={(e) => { setTimeFiltro(e.target.value); setPagina(1); }}><option value="">Todos os times</option>{times?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
            <p className="text-xs text-stone-500">{filtrados.length} encontrados</p>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">Time</th>
                <th className="py-2 text-left">Posição</th>
                <th className="w-14 py-2 text-center">Nº</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((p) => (
                <tr key={p.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(p)} className="font-semibold text-stone-900 hover:underline">
                      {p.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{p.team_name || "—"}</td>
                  <td className="py-2.5 text-stone-500">{p.position || "—"}</td>
                  <td className="py-2.5 text-center text-stone-500">{p.number ?? "—"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(p)} className="text-stone-400 hover:text-red-600" title="Excluir">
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
        <AdminModal title={editando ? "Editar Jogador" : "Novo Jogador"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Nome</label>
              <input required className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Time</label>
              <select className={classeInput} value={form.team ?? ""} onChange={(e) => atualizarCampo("team", e.target.value || null)}>
                <option value="">— Sem time —</option>
                {(times ?? []).map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Posição</label>
                <input
                  placeholder="Ex.: Atacante"
                  className={classeInput}
                  value={form.position}
                  onChange={(e) => atualizarCampo("position", e.target.value)}
                />
              </div>
              <div>
                <label className={classeLabel}>Nacionalidade</label>
                <input className={classeInput} value={form.nationality} onChange={(e) => atualizarCampo("nationality", e.target.value)} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Número da camisa</label>
                <input
                  type="number"
                  className={classeInput}
                  value={form.number ?? ""}
                  onChange={(e) => atualizarCampo("number", e.target.value === "" ? null : Number(e.target.value))}
                />
              </div>
              <div>
                <label className={classeLabel}>Idade</label>
                <input
                  type="number"
                  className={classeInput}
                  value={form.age ?? ""}
                  onChange={(e) => atualizarCampo("age", e.target.value === "" ? null : Number(e.target.value))}
                />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Foto</label>
              <input
                type="file"
                accept="image/*"
                className="text-sm text-stone-600"
                onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)}
              />
              <ImageUrlField value={form.image_url ?? ""} onChange={(v) => atualizarCampo("image_url", v)} currentImage={editando?.photo} />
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
