import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useBoloes } from "@/hooks/useBoloes";
import { useAdminStoreProducts, useCreateStoreProduct, useDeleteStoreProduct, useUpdateStoreProduct } from "@/hooks/useBilling";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { StoreProduct, StoreProductFormInput } from "@/types/billing";

function valorInicial(): StoreProductFormInput {
  return {
    name: "",
    description: "",
    category: "digital",
    tackle_price: null,
    real_price: "",
    stock: -1,
    status: "ativo",
    download_url: "",
    access_grant_type: "",
    access_grant_bolao: null,
    access_grant_premium_days: null,
    stripe_price_id: "",
  };
}

function paraFormInput(p: StoreProduct): StoreProductFormInput {
  return {
    name: p.name,
    description: p.description ?? "",
    category: p.category,
    tackle_price: p.tackle_price,
    real_price: p.real_price ?? "",
    stock: p.stock,
    status: p.status,
    download_url: p.download_url ?? "",
    access_grant_type: p.access_grant_type ?? "",
    access_grant_bolao: p.access_grant_bolao,
    access_grant_premium_days: p.access_grant_premium_days,
    stripe_price_id: p.stripe_price_id ?? "",
  };
}

/** Aba "Produtos" — CRUD completo, réplica do padrão já usado em `catalog/TeamsTab.tsx` (modal + tabela). `StoreProductViewSet` já é staff-write no backend, só faltava o frontend consumir. */
export function ProdutosTab() {
  const { data: produtos, isLoading } = useAdminStoreProducts();
  const { data: boloes } = useBoloes();
  const criar = useCreateStoreProduct();
  const atualizar = useUpdateStoreProduct();
  const excluir = useDeleteStoreProduct();

  const [editando, setEditando] = useState<StoreProduct | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<StoreProductFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicial());
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(p: StoreProduct) {
    setEditando(p);
    setForm(paraFormInput(p));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof StoreProductFormInput>(campo: K, valor: StoreProductFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(event: React.FormEvent) {
    event.preventDefault();
    setErro(null);
    const payload: StoreProductFormInput = {
      ...form,
      access_grant_type: form.access_grant_type || null,
      access_grant_bolao: form.access_grant_type === "bolao" ? form.access_grant_bolao : null,
      access_grant_premium_days: form.access_grant_type === "premium" ? form.access_grant_premium_days : null,
    } as StoreProductFormInput;
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, input: payload });
      else await criar.mutateAsync(payload);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar o produto.");
    }
  }

  function handleExcluir(p: StoreProduct) {
    if (!window.confirm(`Excluir o produto "${p.name}"? Pedidos já feitos não são afetados.`)) return;
    excluir.mutate(p.id);
  }

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <p className="text-sm text-stone-500">{produtos?.length ?? 0} produtos cadastrados.</p>
        <button
          onClick={abrirCriacao}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Novo Produto
        </button>
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !produtos || produtos.length === 0 ? (
        <EmptyState title="Nenhum produto cadastrado" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Nome</th>
                <th className="py-2 text-left">Categoria</th>
                {legacyGamesEnabled && <th className="py-2 text-right">Tackle</th>}
                <th className="py-2 text-right">R$</th>
                <th className="py-2 text-center">Estoque</th>
                <th className="py-2 text-center">Status</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {produtos.map((p) => (
                <tr key={p.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(p)} className="font-semibold text-stone-900 hover:underline">
                      {p.name}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500 capitalize">{p.category}</td>
                  {legacyGamesEnabled && <td className="py-2.5 text-right font-mono text-stone-600">{p.tackle_price ?? "—"}</td>}
                  <td className="py-2.5 text-right font-mono text-stone-600">{p.real_price ?? "—"}</td>
                  <td className="py-2.5 text-center text-stone-500">{p.stock === -1 ? "∞" : p.stock}</td>
                  <td className="py-2.5 text-center">
                    <span className={p.status === "ativo" ? "text-emerald-700" : "text-stone-400"}>{p.status}</span>
                  </td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(p)} className="text-stone-400 hover:text-red-600" title="Excluir">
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
        <AdminModal title={editando ? "Editar Produto" : "Novo Produto"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Nome</label>
              <input required className={classeInput} value={form.name} onChange={(e) => atualizarCampo("name", e.target.value)} />
            </div>
            <div>
              <label className={classeLabel}>Descrição</label>
              <textarea className={classeInput} rows={2} value={form.description} onChange={(e) => atualizarCampo("description", e.target.value)} />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Categoria</label>
                <select className={classeInput} value={form.category} onChange={(e) => atualizarCampo("category", e.target.value as StoreProductFormInput["category"])}>
                  <option value="digital">Digital</option>
                  <option value="acesso">Acesso</option>
                  <option value="especial">Especial</option>
                </select>
              </div>
              <div>
                <label className={classeLabel}>Status</label>
                <select className={classeInput} value={form.status} onChange={(e) => atualizarCampo("status", e.target.value as StoreProductFormInput["status"])}>
                  <option value="ativo">Ativo</option>
                  <option value="inativo">Inativo</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              {legacyGamesEnabled && <div>
                <label className={classeLabel}>Preço em Tackle (vazio = não vende em Tackle)</label>
                <input
                  type="number"
                  min={0}
                  className={classeInput}
                  value={form.tackle_price ?? ""}
                  onChange={(e) => atualizarCampo("tackle_price", e.target.value === "" ? null : Number(e.target.value))}
                />
              </div>}
              <div>
                <label className={classeLabel}>Preço em R$ (vazio = não vende com cartão)</label>
                <input
                  type="text"
                  placeholder="0.00"
                  className={classeInput}
                  value={form.real_price}
                  onChange={(e) => atualizarCampo("real_price", e.target.value)}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Estoque (-1 = ilimitado)</label>
                <input type="number" className={classeInput} value={form.stock} onChange={(e) => atualizarCampo("stock", Number(e.target.value))} />
              </div>
              <div>
                <label className={classeLabel}>Stripe Price ID (opcional)</label>
                <input placeholder="price_..." className={classeInput} value={form.stripe_price_id} onChange={(e) => atualizarCampo("stripe_price_id", e.target.value)} />
              </div>
            </div>

            <div>
              <label className={classeLabel}>URL de download (categorias digital/especial)</label>
              <input className={classeInput} value={form.download_url} onChange={(e) => atualizarCampo("download_url", e.target.value)} />
            </div>

            <div className="border-t border-stone-200 pt-4">
              <label className={classeLabel}>Concede acesso automático ao comprar (opcional)</label>
              <select
                className={classeInput}
                value={form.access_grant_type}
                onChange={(e) => atualizarCampo("access_grant_type", e.target.value as StoreProductFormInput["access_grant_type"])}
              >
                <option value="">Nenhum (só produto de exibição)</option>
                {legacyGamesEnabled && <option value="bolao">Inscrição num bolão</option>}
                <option value="premium">Dias de Premium</option>
              </select>

              {legacyGamesEnabled && form.access_grant_type === "bolao" && (
                <div className="mt-3">
                  <label className={classeLabel}>Bolão</label>
                  <select
                    className={classeInput}
                    value={form.access_grant_bolao ?? ""}
                    onChange={(e) => atualizarCampo("access_grant_bolao", e.target.value || null)}
                  >
                    <option value="">Selecione...</option>
                    {(boloes ?? []).map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {form.access_grant_type === "premium" && (
                <div className="mt-3">
                  <label className={classeLabel}>Dias de Premium</label>
                  <input
                    type="number"
                    min={1}
                    className={classeInput}
                    value={form.access_grant_premium_days ?? ""}
                    onChange={(e) => atualizarCampo("access_grant_premium_days", e.target.value === "" ? null : Number(e.target.value))}
                  />
                </div>
              )}
            </div>

            <div>
              <label className={classeLabel}>Imagem</label>
              <input type="file" accept="image/*" className="text-sm text-stone-600" onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)} />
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
