import { useState } from "react";

import { UserPicker } from "@/components/admin/UserPicker";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdjustTackle, useAdminTackleTransactions } from "@/hooks/useBilling";
import { formatShortDate } from "@/lib/format";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { TackleTransactionType } from "@/types/billing";

const TIPO_LABEL: Record<TackleTransactionType, string> = {
  admin_grant: "Concessão manual",
  admin_remove: "Remoção manual",
  bolao_prize: "Prêmio de bolão",
  ranking_reward: "Prêmio de ranking",
  store_purchase: "Compra na loja",
  refund: "Estorno",
  liga_recompensa: "Recompensa da Liga",
};

/** Aba "Economia" — extrato de Tackle (moeda virtual) de todos os usuários + ajuste manual (`AdminAdjustTackleView`, já existia no backend). */
export function EconomiaTab() {
  const { data: transacoes, isLoading } = useAdminTackleTransactions();
  const ajustar = useAdjustTackle();

  const [userId, setUserId] = useState<string | null>(null);
  const [userLabel, setUserLabel] = useState<string | null>(null);
  const [tipo, setTipo] = useState<"admin_grant" | "admin_remove">("admin_grant");
  const [valor, setValor] = useState("");
  const [descricao, setDescricao] = useState("");
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function handleAjustar(event: React.FormEvent) {
    event.preventDefault();
    setErro(null);
    setMensagem(null);
    if (!userId) {
      setErro("Selecione um usuário.");
      return;
    }
    const amount = Math.abs(Number(valor));
    if (!amount) {
      setErro("Informe um valor maior que zero.");
      return;
    }
    try {
      const wallet = await ajustar.mutateAsync({
        user_id: userId,
        amount: tipo === "admin_remove" ? -amount : amount,
        type: tipo,
        description: descricao || undefined,
      });
      setMensagem(`Novo saldo de ${userLabel}: ${wallet.balance} Tackle.`);
      setUserId(null);
      setUserLabel(null);
      setValor("");
      setDescricao("");
    } catch {
      setErro("Não foi possível ajustar o saldo.");
    }
  }

  return (
    <div>
      <div className="mb-6 border border-stone-200 bg-white p-5">
        <h3 className="mb-1 font-serif text-base font-bold text-stone-900">Ajustar Tackle manualmente</h3>
        <p className="mb-4 text-xs text-stone-500">Para cortesias, correções ou suporte — cada ajuste fica registrado no extrato abaixo.</p>

        <form onSubmit={handleAjustar} className="space-y-4">
          <UserPicker selectedUserId={userId} selectedLabel={userLabel} onSelect={(id, label) => { setUserId(id); setUserLabel(label); }} />

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className={classeLabel}>Tipo</label>
              <select className={classeInput} value={tipo} onChange={(e) => setTipo(e.target.value as "admin_grant" | "admin_remove")}>
                <option value="admin_grant">Conceder</option>
                <option value="admin_remove">Remover</option>
              </select>
            </div>
            <div>
              <label className={classeLabel}>Quantidade de Tackle</label>
              <input type="number" min={1} className={classeInput} value={valor} onChange={(e) => setValor(e.target.value)} />
            </div>
          </div>

          <div>
            <label className={classeLabel}>Descrição (opcional)</label>
            <input className={classeInput} value={descricao} onChange={(e) => setDescricao(e.target.value)} placeholder="Ex.: cortesia por bug reportado" />
          </div>

          {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
          {mensagem && <p className="border border-emerald-300 bg-emerald-50 p-2 text-xs text-emerald-700">{mensagem}</p>}

          <button
            type="submit"
            disabled={ajustar.isPending}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {ajustar.isPending ? "Salvando..." : "Aplicar ajuste"}
          </button>
        </form>
      </div>

      <h3 className="mb-3 font-serif text-base font-bold text-stone-900">Extrato completo</h3>
      {isLoading ? (
        <LoadingState />
      ) : !transacoes || transacoes.length === 0 ? (
        <EmptyState title="Nenhuma transação ainda" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Usuário</th>
                <th className="py-2 text-left">Tipo</th>
                <th className="py-2 text-right">Valor</th>
                <th className="py-2 text-right">Saldo após</th>
                <th className="py-2 text-left">Descrição</th>
                <th className="py-2 text-right">Data</th>
              </tr>
            </thead>
            <tbody>
              {transacoes.map((t) => (
                <tr key={t.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 font-semibold text-stone-900">{t.username || t.user_email}</td>
                  <td className="py-2.5 text-stone-600">{TIPO_LABEL[t.type] ?? t.type}</td>
                  <td className={`py-2.5 text-right font-mono font-semibold ${t.amount >= 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {t.amount >= 0 ? "+" : ""}
                    {t.amount}
                  </td>
                  <td className="py-2.5 text-right font-mono text-stone-500">{t.balance_after}</td>
                  <td className="py-2.5 text-stone-500">{t.description || "—"}</td>
                  <td className="py-2.5 text-right text-xs text-stone-400">{formatShortDate(t.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
