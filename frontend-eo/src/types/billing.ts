export interface PlanFeature {
  id: string;
  plan: string;
  feature_key: string;
  enabled: boolean;
  limit_value: number | null;
  metadata: Record<string, unknown>;
}

/** Espelha `apps.billing.models.Plan` (+ `features` aninhadas, só leitura). */
export interface Plan {
  id: string;
  name: string;
  slug: string;
  price_cents: number;
  active: boolean;
  sort_order: number;
  features: PlanFeature[];
}

export type SubscriptionStatus = "active" | "canceled" | "expired" | "trial";

/** `GET /api/billing/my-subscription/` devolve isto OU `null` (plano Gratuito implícito). */
export interface Subscription {
  id: string;
  user: string;
  plan: string;
  plan_slug: string;
  status: SubscriptionStatus;
  started_at: string;
  expires_at: string | null;
  renewal_at: string | null;
  cancel_at_period_end: boolean;
}

export type StoreProductCategory = "digital" | "acesso" | "especial";
export type StoreProductStatus = "ativo" | "inativo";
export type AccessGrantType = "bolao" | "premium";

/** Espelha `apps.billing.models.StoreProduct`. */
export interface StoreProduct {
  id: string;
  name: string;
  description: string | null;
  image: string | null;
  category: StoreProductCategory;
  tackle_price: number | null;
  real_price: string | null;
  stock: number;
  status: StoreProductStatus;
  download_url: string | null;
  access_grant_type: AccessGrantType | null;
  access_grant_bolao: string | null;
  access_grant_premium_days: number | null;
  stripe_price_id: string | null;
  created_at: string;
  updated_at: string;
}

/** Campos editáveis do formulário admin de produto — mesmo padrão de `TeamFormInput`/`CompetitionFormInput` (`types/catalogAdmin.ts`): `image` é `File | null`, enviada à parte (ver `useCreateStoreProduct`/`useUpdateStoreProduct`). */
export interface StoreProductFormInput {
  name: string;
  description: string;
  category: StoreProductCategory;
  tackle_price: number | null;
  real_price: string;
  stock: number;
  status: StoreProductStatus;
  download_url: string;
  access_grant_type: AccessGrantType | "";
  access_grant_bolao: string | null;
  access_grant_premium_days: number | null;
  stripe_price_id: string;
  image?: File | null;
}

export type StoreOrderStatus = "completo" | "cancelado";

/** Espelha `apps.billing.models.StoreOrder`. `username`/`user_email` só existem pra staff (`MyOrdersViewSet` devolve todos os pedidos quando `is_staff`). */
export interface StoreOrder {
  id: string;
  user: string;
  username: string;
  user_email: string;
  product: string | null;
  product_name: string;
  tackle_spent: number;
  quantity: number;
  status: StoreOrderStatus;
  created_at: string;
}

/** `GET /api/billing/my-wallet/` — saldo de Tackle (moeda virtual da plataforma). */
export interface UserTackle {
  user: string;
  balance: number;
  updated_at: string;
}

export type TackleTransactionType =
  | "admin_grant"
  | "admin_remove"
  | "bolao_prize"
  | "ranking_reward"
  | "store_purchase"
  | "refund"
  | "liga_recompensa";

/** Espelha `apps.billing.models.TackleTransaction` — ledger, só leitura (gravado por `services.py`). `username`/`user_email` só existem pra staff. */
export interface TackleTransaction {
  id: string;
  user: string;
  username: string;
  user_email: string;
  amount: number;
  balance_after: number;
  type: TackleTransactionType;
  description: string | null;
  created_at: string;
}
