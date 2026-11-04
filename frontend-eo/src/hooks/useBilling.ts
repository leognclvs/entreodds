import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { api } from "@/lib/api";
import type { Plan, StoreOrder, StoreProduct, StoreProductFormInput, Subscription, TackleTransaction, UserTackle } from "@/types/billing";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

async function listarTudo<T>(url: string, params?: Record<string, unknown>): Promise<T[]> {
  const { data } = await api.get<Pagina<T>>(url, { params });
  return data.results;
}

// ─── Assinatura ─────────────────────────────────────────────────────────────

export function usePlans() {
  return useQuery({ queryKey: ["plans"], queryFn: () => listarTudo<Plan>("/billing/plans/") });
}

export function useMySubscription() {
  return useQuery({
    queryKey: ["my-subscription"],
    queryFn: async () => (await api.get<Subscription | null>("/billing/my-subscription/")).data,
  });
}

export function useSubscriptionCheckout() {
  return useMutation({
    mutationFn: async () => {
      const origem = window.location.origin;
      const { data } = await api.post<{ checkout_url: string }>("/billing/subscriptions/checkout/", {
        success_url: `${origem}/premium?sucesso=1`,
        cancel_url: `${origem}/premium`,
      });
      return data.checkout_url;
    },
  });
}

export function useCancelSubscription() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.post<Subscription>("/billing/subscriptions/cancel/")).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["my-subscription"] }),
  });
}

// ─── Loja ───────────────────────────────────────────────────────────────────

export function useStoreProducts() {
  return useQuery({ queryKey: ["store-products"], queryFn: () => listarTudo<StoreProduct>("/billing/products/", { status: "ativo" }) });
}

export function useMyWallet() {
  return useQuery({ queryKey: ["my-wallet"], enabled: legacyGamesEnabled, queryFn: async () => (await api.get<UserTackle>("/billing/my-wallet/")).data });
}

export function useMyOrders() {
  return useQuery({ queryKey: ["my-orders"], queryFn: () => listarTudo<StoreOrder>("/billing/my-orders/") });
}

/** Compra síncrona pagando em Tackle (moeda virtual) — não depende de Stripe estar configurado. */
export function usePurchaseWithTackle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (productId: string) => (await api.post<StoreOrder>("/billing/store/purchase/", { product_id: productId })).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["my-wallet"] });
      queryClient.invalidateQueries({ queryKey: ["my-orders"] });
    },
  });
}

/** Checkout Stripe (pagamento com cartão) — exige `stripe_price_id` configurado no produto e chaves Stripe no backend; sem isso, a requisição falha com uma mensagem clara do backend. */
export function useStoreCheckout() {
  return useMutation({
    mutationFn: async (productId: string) => {
      const origem = window.location.origin;
      const { data } = await api.post<{ checkout_url: string }>("/billing/store/checkout/", {
        product_id: productId,
        success_url: `${origem}/loja?sucesso=1`,
        cancel_url: `${origem}/loja`,
      });
      return data.checkout_url;
    },
  });
}

// ─── Admin: Loja & Economia ─────────────────────────────────────────────────
// `StoreProductViewSet`/`MyOrdersViewSet`/`MyTackleTransactionsViewSet` já
// são `IsStaffOrReadOnly`/"staff vê tudo" no backend — só faltava o lado do
// frontend consumir a escrita/listagem completa (a vitrine pública só lê
// produtos `status=ativo`, ver `useStoreProducts` acima).

export function useAdminStoreProducts() {
  return useQuery({ queryKey: ["admin-store-products"], queryFn: () => listarTudo<StoreProduct>("/billing/products/") });
}

/** Imagem SEMPRE numa requisição multipart separada dos demais campos — mesmo padrão de `useAdminArticles.ts` (evita o produto ter um `JSONField`, mas mantém a convenção única do projeto pra upload). */
async function enviarImagemProduto(id: string, image: File): Promise<StoreProduct> {
  const formData = new FormData();
  formData.append("image", image);
  const { data } = await api.patch<StoreProduct>(`/billing/products/${id}/`, formData);
  return data;
}

export function useCreateStoreProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: StoreProductFormInput) => {
      const { image, ...campos } = input;
      const { data } = await api.post<StoreProduct>("/billing/products/", campos);
      return image ? enviarImagemProduto(data.id, image) : data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-store-products"] });
      queryClient.invalidateQueries({ queryKey: ["store-products"] });
    },
  });
}

export function useUpdateStoreProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: StoreProductFormInput }) => {
      const { image, ...campos } = input;
      const { data } = await api.patch<StoreProduct>(`/billing/products/${id}/`, campos);
      return image ? enviarImagemProduto(data.id, image) : data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-store-products"] });
      queryClient.invalidateQueries({ queryKey: ["store-products"] });
    },
  });
}

export function useDeleteStoreProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/billing/products/${id}/`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-store-products"] });
      queryClient.invalidateQueries({ queryKey: ["store-products"] });
    },
  });
}

/** Todos os pedidos da loja — `MyOrdersViewSet.get_queryset` já devolve TUDO quando `request.user.is_staff`. */
export function useAdminOrders() {
  return useQuery({ queryKey: ["admin-orders"], queryFn: () => listarTudo<StoreOrder>("/billing/my-orders/") });
}

/** Extrato completo de Tackle de todos os usuários — mesmo raciocínio de `useAdminOrders`. */
export function useAdminTackleTransactions() {
  return useQuery({ queryKey: ["admin-tackle-transactions"], queryFn: () => listarTudo<TackleTransaction>("/billing/my-tackle-transactions/") });
}

export function useAdjustTackle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { user_id: string; amount: number; type: "admin_grant" | "admin_remove"; description?: string }) =>
      (await api.post<UserTackle>("/billing/admin/adjust-tackle/", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-tackle-transactions"] }),
  });
}

/** Concede/estende Premium por N dias (soma ao prazo já existente) ou, com `days: null`, concede SEM data de expiração — "para sempre" (ver `apps.billing.services.grant_premium_days`). */
export function useGrantPremium() {
  return useMutation({
    mutationFn: async (input: { user_id: string; days: number | null }) =>
      (await api.post<Subscription>("/billing/admin/grant-premium/", input)).data,
  });
}
