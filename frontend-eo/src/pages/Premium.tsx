import { Check, Crown } from "lucide-react";
import { useState } from "react";
import { Link } from 'react-router-dom';
import { legacyGamesEnabled, restrictedPlanFeature } from "@/config/productFeatures";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useCancelSubscription, useMySubscription, usePlans, useSubscriptionCheckout } from "@/hooks/useBilling";

function formatarPreco(centavos: number): string {
  return (centavos / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

/** Deixa o `feature_key` (texto livre no banco, ex.: "diario_apostas_ilimitado") legível sem precisar de um dicionário de tradução mantido à parte. */
function formatarFeature(chave: string, limite: number | null): string {
  const labels: Record<string, string> = {studio_compare: 'Comparação de times e jogadores', studio_filters: 'Filtros por campeonato, temporada, mando e período', studio_scenarios: 'Cenários de classificação e probabilidades', studio_saved: 'Painéis salvos e perfis favoritos', studio_reports: 'Relatórios próprios em CSV e para PDF', studio_charts: 'Séries históricas e médias móveis', studio_alerts: 'Alertas esportivos no site', premium_editorial: 'Análises editoriais exclusivas'};
  const legivel = labels[chave] ?? chave.replace(/_/g, " ");
  return limite != null ? `${legivel} (até ${limite})` : legivel;
}

export default function Premium() {
  const { isAuthenticated } = useAuth();
  const { data: planos, isLoading: carregandoPlanos } = usePlans();
  const { data: assinatura, isLoading: carregandoAssinatura } = useMySubscription();
  const checkout = useSubscriptionCheckout();
  const cancelar = useCancelSubscription();
  const [erro, setErro] = useState<string | null>(null);

  async function assinar() {
    setErro(null);
    try {
      const url = await checkout.mutateAsync();
      window.location.href = url;
    } catch {
      setErro("Não foi possível iniciar o checkout — verifique se o pagamento com cartão está configurado.");
    }
  }

  if (carregandoPlanos) return <LoadingState />;

  const ehPremium = assinatura && assinatura.status !== "canceled" && assinatura.status !== "expired" && (!assinatura.expires_at || new Date(assinatura.expires_at).getTime() > Date.now());

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-8 text-center">
        <Crown className="mx-auto mb-3 h-8 w-8 text-amber-600" />
        <h2 className="font-serif text-3xl font-bold text-stone-900">Assinatura Premium</h2>
        <p className="mt-2 text-sm text-stone-500">Ferramentas do Studio, relatórios, alertas esportivos e análises editoriais exclusivas.</p>
        <Link to="/studio" className="mt-3 inline-block text-sm font-semibold underline underline-offset-4">Explorar o Studio</Link>
      </div>

      {isAuthenticated && !carregandoAssinatura && (
        <div className="mb-8 border border-stone-200 p-4 text-center">
          {ehPremium && assinatura ? (
            <>
              <p className="text-sm font-semibold text-emerald-700">
                Você é Premium ({assinatura.plan_slug})
                {assinatura.cancel_at_period_end && " — cancelamento agendado"}
              </p>
              {assinatura.expires_at && (
                <p className="mt-1 text-xs text-stone-400">
                  {assinatura.cancel_at_period_end ? "Acesso até" : "Renova em"} {new Date(assinatura.expires_at).toLocaleDateString("pt-BR")}
                </p>
              )}
              {!assinatura.cancel_at_period_end && (
                <button
                  onClick={() => cancelar.mutate()}
                  disabled={cancelar.isPending}
                  className="mt-3 text-xs font-semibold text-stone-500 underline hover:text-stone-900"
                >
                  {cancelar.isPending ? "Cancelando..." : "Cancelar assinatura"}
                </button>
              )}
            </>
          ) : (
            <p className="text-sm text-stone-500">Você está no plano Gratuito.</p>
          )}
        </div>
      )}

      {!planos || planos.length === 0 ? (
        <EmptyState title="Nenhum plano disponível no momento" />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {planos.map((p) => (
            <div key={p.id} className="border border-stone-200 p-5">
              <h3 className="font-serif text-xl font-bold text-stone-900">{p.name}</h3>
              <p className="mt-1 font-mono text-2xl font-black text-stone-900">
                {p.price_cents === 0 ? "Grátis" : formatarPreco(p.price_cents)}
                {p.price_cents > 0 && <span className="text-sm font-normal text-stone-400">/mês</span>}
              </p>
              <ul className="mt-4 space-y-1.5">
                {p.features.filter((f) => f.enabled && (legacyGamesEnabled || !restrictedPlanFeature(f.feature_key))).map((f) => (
                  <li key={f.id} className="flex items-center gap-2 text-sm text-stone-600 capitalize">
                    <Check className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                    {formatarFeature(f.feature_key, f.limit_value)}
                  </li>
                ))}
              </ul>
              {p.price_cents > 0 && !ehPremium && isAuthenticated && (
                <button
                  onClick={assinar}
                  disabled={checkout.isPending}
                  className="mt-5 w-full bg-stone-900 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
                >
                  {checkout.isPending ? "Redirecionando..." : "Assinar"}
                </button>
              )}
              {!isAuthenticated && p.price_cents > 0 && (
                <p className="mt-5 text-center text-xs text-stone-400">Faça login para assinar.</p>
              )}
            </div>
          ))}
        </div>
      )}

      {erro && <p className="mt-4 border border-red-300 bg-red-50 p-3 text-center text-xs text-red-700">{erro}</p>}
    </div>
  );
}
