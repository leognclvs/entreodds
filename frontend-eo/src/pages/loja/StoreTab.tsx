import { Coins } from "lucide-react";
import { useState } from "react";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useMyWallet, usePurchaseWithTackle, useStoreCheckout, useStoreProducts } from "@/hooks/useBilling";
import type { StoreProduct } from "@/types/billing";

function ProductCard({ product }: { product: StoreProduct }) {
  const { isAuthenticated } = useAuth();
  const { data: carteira } = useMyWallet();
  const comprarComTackle = usePurchaseWithTackle();
  const checkoutCartao = useStoreCheckout();
  const [mensagem, setMensagem] = useState<string | null>(null);

  const semEstoque = product.stock === 0;
  const saldoInsuficiente = product.tackle_price != null && (carteira?.balance ?? 0) < product.tackle_price;

  async function comprarTackle() {
    setMensagem(null);
    try {
      await comprarComTackle.mutateAsync(product.id);
      setMensagem("Compra realizada!");
    } catch {
      setMensagem("Não foi possível concluir a compra.");
    }
  }

  async function comprarCartao() {
    setMensagem(null);
    try {
      const url = await checkoutCartao.mutateAsync(product.id);
      window.location.href = url;
    } catch {
      setMensagem("Pagamento com cartão indisponível no momento.");
    }
  }

  return (
    <div className="border border-stone-200">
      {product.image && <div className="aspect-16/10 overflow-hidden bg-stone-100"><img src={product.image} alt="" className="h-full w-full object-cover" /></div>}
      <div className="p-4">
        <span className="text-[10px] font-semibold tracking-widest text-stone-400 uppercase">{product.category}</span>
        <h3 className="mt-1 font-serif text-lg font-bold text-stone-900">{product.name}</h3>
        {product.description && <p className="mt-1 line-clamp-2 text-sm text-stone-500">{product.description}</p>}

        <div className="mt-4 flex flex-wrap gap-2">
          {legacyGamesEnabled && product.tackle_price != null && (
            <button
              onClick={comprarTackle}
              disabled={!isAuthenticated || semEstoque || saldoInsuficiente || comprarComTackle.isPending}
              className="flex items-center gap-1.5 bg-stone-900 px-3 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
            >
              <Coins className="h-3.5 w-3.5" />
              {comprarComTackle.isPending ? "Comprando..." : `${product.tackle_price} Tackle`}
            </button>
          )}
          {product.real_price != null && (
            <button
              onClick={comprarCartao}
              disabled={!isAuthenticated || semEstoque || checkoutCartao.isPending}
              className="border border-stone-300 px-3 py-2 text-xs font-bold tracking-wide text-stone-700 uppercase hover:border-stone-900 disabled:opacity-50"
            >
              R$ {Number(product.real_price).toFixed(2)}
            </button>
          )}
        </div>

        {semEstoque && <p className="mt-2 text-xs text-red-600">Sem estoque</p>}
        {legacyGamesEnabled && !semEstoque && saldoInsuficiente && <p className="mt-2 text-xs text-amber-700">Saldo de Tackle insuficiente</p>}
        {mensagem && <p className="mt-2 text-xs text-stone-500">{mensagem}</p>}
      </div>
    </div>
  );
}

export function StoreTab() {
  const { isAuthenticated } = useAuth();
  const { data: produtos, isLoading } = useStoreProducts();
  const { data: carteira } = useMyWallet();

  return (
    <div>
      {legacyGamesEnabled && isAuthenticated && carteira && (
        <div className="mb-6 flex items-center gap-2 border border-stone-200 bg-stone-50 px-4 py-2.5 text-sm">
          <Coins className="h-4 w-4 text-stone-500" />
          Seu saldo: <strong className="font-mono text-stone-900">{carteira.balance} Tackle</strong>
        </div>
      )}

      {isLoading ? (
        <LoadingState />
      ) : !produtos || produtos.length === 0 ? (
        <EmptyState title="Nenhum produto disponível no momento" />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {produtos.filter(p => legacyGamesEnabled || (p.access_grant_type !== "bolao" && !p.access_grant_bolao && (p.real_price || p.stripe_price_id))).map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
    </div>
  );
}
