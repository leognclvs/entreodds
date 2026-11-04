"""
Integração com o Stripe — DOIS fluxos independentes, decisão deliberada
replicada do projeto original (ver o comentário no `stripe-webhook` original:
"mantidos separados de propósito"):

1. **Loja** (`criar_checkout_loja`/`processar_webhook_loja`): pagamento
   ÚNICO (`mode="payment"`) por um produto da loja. Webhook próprio,
   secret próprio (`STRIPE_STORE_WEBHOOK_SECRET`).
2. **Assinatura** (`criar_checkout_assinatura`/`processar_webhook_assinatura`):
   pagamento RECORRENTE (`mode="subscription"`) do plano Premium. Webhook
   próprio, secret próprio (`STRIPE_SUBSCRIPTION_WEBHOOK_SECRET`).

Por que não um webhook só? Cada fluxo reage a um conjunto de eventos Stripe
diferente (a loja só liga para `checkout.session.completed`; a assinatura
também precisa de `customer.subscription.updated/deleted` para acompanhar
renovações e cancelamentos) — separar evita que um bug na lógica de um
fluxo tenha qualquer chance de vazar para o outro, e permite girar o
segredo de um webhook sem invalidar o outro.
"""

import stripe
from django.conf import settings
from django.core.exceptions import ValidationError
from apps.core.product_features import legacy_games_enabled

from .models import Plan, StoreOrder, StoreProduct, Subscription, SubscriptionStatus
from .services import grant_store_product_access


def _stripe_configurado() -> None:
    if not settings.STRIPE_SECRET_KEY:
        raise ValidationError("Stripe não está configurado neste ambiente (defina STRIPE_SECRET_KEY no .env).")
    stripe.api_key = settings.STRIPE_SECRET_KEY


# ═══════════════════════════════════════════════════════════════════════════
# Loja — pagamento único
# ═══════════════════════════════════════════════════════════════════════════

def criar_checkout_loja(*, user, product: StoreProduct, success_url: str, cancel_url: str) -> str:
    """Cria uma Checkout Session de pagamento único para um produto e devolve a URL para redirecionar o usuário."""
    if not legacy_games_enabled() and (product.access_grant_type == 'bolao' or product.access_grant_bolao_id):
        raise ValidationError('Este produto está indisponível.')
    _stripe_configurado()

    if not product.stripe_price_id and not product.real_price:
        raise ValidationError("Produto sem preço em dinheiro real configurado.")

    order = StoreOrder.objects.create(user=user, product=product, product_name=product.name, tackle_spent=0)

    line_item = (
        {"price": product.stripe_price_id, "quantity": 1}
        if product.stripe_price_id
        else {
            "price_data": {
                "currency": "brl",
                "product_data": {"name": product.name},
                "unit_amount": int(product.real_price * 100),
            },
            "quantity": 1,
        }
    )

    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=[line_item],
        success_url=success_url,
        cancel_url=cancel_url,
        customer_email=user.email,
        metadata={"order_id": str(order.id), "user_id": str(user.id), "product_id": str(product.id)},
    )
    return session.url


def processar_webhook_loja(payload: bytes, sig_header: str) -> None:
    """Verifica a assinatura do evento e, em `checkout.session.completed`, confirma o pedido e concede o benefício do produto."""
    _stripe_configurado()
    evento = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_STORE_WEBHOOK_SECRET)

    if evento["type"] == "checkout.session.completed":
        session = evento["data"]["object"]
        order_id = session.get("metadata", {}).get("order_id")
        if not order_id:
            return
        order = StoreOrder.objects.filter(pk=order_id).select_related("product", "user").first()
        if order and order.product:
            grant_store_product_access(user=order.user, product=order.product)


# ═══════════════════════════════════════════════════════════════════════════
# Assinatura — pagamento recorrente
# ═══════════════════════════════════════════════════════════════════════════

def criar_checkout_assinatura(*, user, success_url: str, cancel_url: str) -> str:
    """Cria uma Checkout Session de assinatura recorrente para o plano Premium."""
    _stripe_configurado()

    plano = Plan.objects.filter(slug="premium").first()
    if plano is None or not plano.stripe_price_id:
        raise ValidationError("Plano Premium não está configurado com um preço do Stripe.")

    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[{"price": plano.stripe_price_id, "quantity": 1}],
        success_url=success_url,
        cancel_url=cancel_url,
        customer_email=user.email,
        metadata={"user_id": str(user.id), "plan_id": str(plano.id)},
    )
    return session.url


#: Mapeamento de status de assinatura do Stripe para o vocabulário interno —
#: réplica exata do `CASE` do webhook original.
_MAPA_STATUS_STRIPE = {
    "trialing": SubscriptionStatus.TRIAL,
    "active": SubscriptionStatus.ACTIVE,
    "past_due": SubscriptionStatus.ACTIVE,
}


def processar_webhook_assinatura(payload: bytes, sig_header: str) -> None:
    """
    Verifica a assinatura do evento e faz upsert em `Subscription` conforme
    o tipo de evento — `checkout.session.completed` (assinatura recém-criada)
    ou `customer.subscription.updated`/`.deleted` (mudanças de ciclo de
    cobrança). Qualquer status Stripe fora do mapa acima vira `canceled`.
    """
    _stripe_configurado()
    evento = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_SUBSCRIPTION_WEBHOOK_SECRET)
    tipo = evento["type"]
    obj = evento["data"]["object"]

    if tipo == "checkout.session.completed":
        from apps.accounts.models import User

        user_id = obj.get("metadata", {}).get("user_id")
        plan_id = obj.get("metadata", {}).get("plan_id")
        if not user_id or not plan_id:
            return
        user = User.objects.filter(pk=user_id).first()
        plano = Plan.objects.filter(pk=plan_id).first()
        if not user or not plano:
            return
        Subscription.objects.update_or_create(
            user=user, plan=plano,
            defaults={
                "status": SubscriptionStatus.ACTIVE,
                "stripe_customer_id": obj.get("customer"),
                "stripe_subscription_id": obj.get("subscription"),
            },
        )

    elif tipo in ("customer.subscription.updated", "customer.subscription.deleted"):
        stripe_sub_id = obj.get("id")
        sub = Subscription.objects.filter(stripe_subscription_id=stripe_sub_id).first()
        if sub is None:
            return
        if tipo == "customer.subscription.deleted":
            sub.status = SubscriptionStatus.CANCELED
        else:
            sub.status = _MAPA_STATUS_STRIPE.get(obj.get("status"), SubscriptionStatus.CANCELED)
            sub.cancel_at_period_end = bool(obj.get("cancel_at_period_end"))
        sub.save(update_fields=["status", "cancel_at_period_end", "updated_at"])


def cancelar_assinatura(*, user) -> Subscription:
    """
    Pedido de cancelamento pelo próprio usuário: marca `cancel_at_period_end=True`
    no Stripe (a assinatura continua ativa/com acesso até o fim do período
    já pago) — a efetivação real do cancelamento chega depois, via
    `processar_webhook_assinatura` (`customer.subscription.deleted`), nunca
    aqui diretamente.
    """
    _stripe_configurado()

    sub = Subscription.objects.filter(
        user=user, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL],
    ).first()
    if sub is None or not sub.stripe_subscription_id:
        raise ValidationError("Nenhuma assinatura ativa encontrada.")

    stripe.Subscription.modify(sub.stripe_subscription_id, cancel_at_period_end=True)
    sub.cancel_at_period_end = True
    sub.save(update_fields=["cancel_at_period_end", "updated_at"])
    return sub
