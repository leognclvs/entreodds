import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useMyOrders } from "@/hooks/useBilling";
import type { StoreOrderStatus } from "@/types/billing";

const STATUS_CLASSES: Record<StoreOrderStatus, string> = {
  completo: "bg-emerald-100 text-emerald-800",
  cancelado: "bg-red-100 text-red-800",
};

export function MyOrdersTab() {
  const { data: pedidos, isLoading } = useMyOrders();

  if (isLoading) return <LoadingState />;
  if (!pedidos || pedidos.length === 0) return <EmptyState title="Nenhuma compra ainda" />;

  return (
    <div className="space-y-1">
      {pedidos.map((p) => (
        <div key={p.id} className="flex items-center gap-3 border-b border-stone-100 py-3 text-sm">
          <div className="min-w-0 flex-1">
            <p className="truncate font-semibold text-stone-900">
              {p.product_name}
              {p.quantity > 1 && ` × ${p.quantity}`}
            </p>
            <p className="text-xs text-stone-400">{new Date(p.created_at).toLocaleString("pt-BR")}</p>
          </div>
          {p.tackle_spent > 0 && <span className="font-mono text-xs text-stone-500">{p.tackle_spent} Tackle</span>}
          <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_CLASSES[p.status]}`}>{p.status}</span>
        </div>
      ))}
    </div>
  );
}
