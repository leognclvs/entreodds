import { clsx } from "clsx";
import { useState } from "react";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { useAuth } from "@/hooks/useAuth";
import { MyOrdersTab } from "@/pages/loja/MyOrdersTab";
import { StoreTab } from "@/pages/loja/StoreTab";

type Aba = "loja" | "compras";

/** "Loja" — reúne a vitrine de produtos e "Minhas Compras" numa única entrada de menu. */
export default function Loja() {
  const { isAuthenticated } = useAuth();
  const [aba, setAba] = useState<Aba>("loja");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Loja</h2>
        <p className="text-sm text-stone-500">{legacyGamesEnabled ? "Produtos comprados com Tackle (moeda virtual) ou cartão." : "Conteúdo e produtos digitais sobre futebol."}</p>
      </div>

      {isAuthenticated && (
        <div className="mb-6 flex gap-1 border-b border-stone-200">
          {(["loja", "compras"] as Aba[]).map((item) => (
            <button
              key={item}
              onClick={() => setAba(item)}
              className={clsx(
                "px-3 py-2 text-xs font-semibold uppercase",
                aba === item ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
              )}
            >
              {item === "loja" ? "Loja" : "Minhas Compras"}
            </button>
          ))}
        </div>
      )}

      {aba === "loja" && <StoreTab />}
      {aba === "compras" && isAuthenticated && <MyOrdersTab />}
    </div>
  );
}
