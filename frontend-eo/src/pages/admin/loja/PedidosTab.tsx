import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminOrders } from "@/hooks/useBilling";
import { formatShortDate } from "@/lib/format";

const STATUS_LABEL: Record<string, string> = { completo: "Completo", cancelado: "Cancelado" };

/** Aba "Pedidos" — todos os pedidos da loja (Tackle e Stripe), qualquer usuário. `MyOrdersViewSet` já devolve tudo pra staff. */
export function PedidosTab() {
  const { data: pedidos, isLoading } = useAdminOrders();

  if (isLoading) return <LoadingState />;
  if (!pedidos || pedidos.length === 0) return <EmptyState title="Nenhum pedido ainda" />;

  return (
    <div>
      <p className="mb-4 text-sm text-stone-500">{pedidos.length} pedidos.</p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
              <th className="py-2 text-left">Usuário</th>
              <th className="py-2 text-left">Produto</th>
              <th className="py-2 text-center">Qtd.</th>
              <th className="py-2 text-right">Tackle</th>
              <th className="py-2 text-center">Status</th>
              <th className="py-2 text-right">Data</th>
            </tr>
          </thead>
          <tbody>
            {pedidos.map((p) => (
              <tr key={p.id} className="border-b border-stone-100 hover:bg-stone-50">
                <td className="py-2.5">
                  <span className="font-semibold text-stone-900">{p.username || p.user_email}</span>
                </td>
                <td className="py-2.5 text-stone-700">{p.product_name}</td>
                <td className="py-2.5 text-center text-stone-500">{p.quantity}</td>
                <td className="py-2.5 text-right font-mono text-stone-600">{p.tackle_spent || "—"}</td>
                <td className="py-2.5 text-center">
                  <span className={p.status === "completo" ? "text-emerald-700" : "text-red-600"}>{STATUS_LABEL[p.status] ?? p.status}</span>
                </td>
                <td className="py-2.5 text-right text-xs text-stone-400">{formatShortDate(p.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
