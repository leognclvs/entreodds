import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuthors, useCreateAuthor, useDeleteAuthor, useUpdateAuthor } from "@/hooks/useAdminArticles";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { Author, AuthorFormInput } from "@/types/article";

function valorInicial(): AuthorFormInput {
  return { name: "", role: "", bio: "", twitter: "", linkedin: "", instagram: "", github: "", website: "", email: "", status: "ativo" };
}

function paraFormInput(a: Author): AuthorFormInput {
  return {
    name: a.name,
    role: a.role,
    bio: a.bio,
    twitter: a.twitter ?? "",
    linkedin: a.linkedin ?? "",
    instagram: a.instagram ?? "",
    github: a.github ?? "",
    website: a.website ?? "",
    email: a.email ?? "",
    status: a.status,
  };
}

/** Aba "Autores" — CRUD dos autores editoriais (`content.Author`), que assinam os artigos. Mesmo padrão de modal já usado em `catalog/TeamsTab.tsx`; backend já era staff-write completo (`AuthorViewSet`), só faltava o frontend consumir. */
export function AutoresTab() {
  const { data: autores, isLoading } = useAuthors();
  const criar = useCreateAuthor();
  const atualizar = useUpdateAuthor();
  const excluir = useDeleteAuthor();

  const [editando, setEditando] = useState<Author | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<AuthorFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(a: Author) {
    setEditando(a);
    setForm(paraFormInput(a));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof AuthorFormInput>(campo: K, valor: AuthorFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(event: React.FormEvent) {
    event.preventDefault();
    setErro(null);
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, input: form });
      else await criar.mutateAsync(form);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar o autor.");
    }
  }

  function handleExcluir(a: Author) {
    if (!window.confirm(`Excluir o autor "${a.name}"? Artigos já assinados por ele mantêm o nome congelado, só perdem o vínculo estruturado.`)) return;
    excluir.mutate(a.id);
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{autores?.length ?? 0} autores cadastrados.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Novo Autor
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !autores || autores.length === 0 ? (
        <EmptyState title="Nenhum autor cadastrado" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">Cargo</th>
                <th className="py-2 text-center">Status</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {autores.map((a) => (
                <tr key={a.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(a)} className="flex items-center gap-2 font-semibold text-stone-900 hover:underline">
                      {a.avatar && <img src={a.avatar} alt="" className="h-6 w-6 rounded-full object-cover" />}
                      {a.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{a.role || "—"}</td>
                  <td className="py-2.5 text-center">
                    <span className={a.status === "ativo" ? "text-emerald-700" : "text-stone-400"}>{a.status}</span>
                  </td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(a)} className="text-stone-400 hover:text-red-600" title="Excluir">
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
        <AdminModal title={editando ? "Editar Autor" : "Novo Autor"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Nome</label>
              <input required className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Cargo (ex.: "Analista de Odds")</label>
                <input className={classeInput} value={form.role} onChange={(e) => atualizarCampo("role", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Status</label>
                <select className={classeInput} value={form.status} onChange={(e) => atualizarCampo("status", e.target.value as AuthorFormInput["status"])}>
                  <option value="ativo">Ativo</option>
                  <option value="inativo">Inativo</option>
                </select>
              </div>
            </div>
            <div>
              <label className={classeLabel}>Bio</label>
              <textarea className={classeInput} rows={3} value={form.bio} onChange={(e) => atualizarCampo("bio", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Foto</label>
              <input
                type="file"
                accept="image/*"
                className="text-sm text-stone-600"
                onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)}
              />
            </div>

            <div className="grid grid-cols-2 gap-4 border-t border-stone-200 pt-4">
              <div>
                <label className={classeLabel}>E-mail</label>
                <input type="email" className={classeInput} value={form.email} onChange={(e) => atualizarCampo("email", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Site</label>
                <input className={classeInput} value={form.website} onChange={(e) => atualizarCampo("website", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Twitter/X</label>
                <input className={classeInput} value={form.twitter} onChange={(e) => atualizarCampo("twitter", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>LinkedIn</label>
                <input className={classeInput} value={form.linkedin} onChange={(e) => atualizarCampo("linkedin", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Instagram</label>
                <input className={classeInput} value={form.instagram} onChange={(e) => atualizarCampo("instagram", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>GitHub</label>
                <input className={classeInput} value={form.github} onChange={(e) => atualizarCampo("github", e.target.value)} />
              </div>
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
