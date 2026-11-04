import { clsx } from "clsx";
import { useState } from "react";

import { AssinaturasTab } from "@/pages/admin/loja/AssinaturasTab";
import { EconomiaTab } from "@/pages/admin/loja/EconomiaTab";
import { PedidosTab } from "@/pages/admin/loja/PedidosTab";
import { ProdutosTab } from "@/pages/admin/loja/ProdutosTab";
import { legacyGamesEnabled } from "@/config/productFeatures";

type Aba = "produtos" | "pedidos" | "economia" | "assinaturas";

const ABAS: { id: Aba; label: string }[] = [
  { id: "produtos", label: "Produtos" },
  { id: "pedidos", label: "Pedidos" },
  { id: "economia", label: "Economia" },
  { id: "assinaturas", label: "Assinaturas" },
];

/**
 * Loja & Economia — CRUD de produtos, listagem de pedidos (Tackle e Stripe),
 * extrato/ajuste manual de Tackle e concessão manual de Premium. Backend já
 * era staff-write completo (`StoreProductViewSet`, `MyOrdersViewSet`,
 * `MyTackleTransactionsViewSet`, `AdminAdjustTackleView`) — só faltava esta
 * tela consumir; `AdminGrantPremiumView` (Assinaturas) é novo.
 */
export default function AdminLoja() {
  const [aba, setAba] = useState<Aba>("produtos");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Loja & Assinaturas</h2>
        <p className="text-sm text-stone-500">Produtos, pedidos e assinatura Premium dos usuários.</p>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {ABAS.filter(item => legacyGamesEnabled || item.id !== "economia").map((item) => (
          <button
            key={item.id}
            onClick={() => setAba(item.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {aba === "produtos" && <ProdutosTab />}
      {aba === "pedidos" && <PedidosTab />}
      {legacyGamesEnabled && aba === "economia" && <EconomiaTab />}
      {aba === "assinaturas" && <AssinaturasTab />}
    </div>
  );
}
