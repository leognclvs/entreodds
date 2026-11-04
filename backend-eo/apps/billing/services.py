"""
Camada de serviço do app `billing` — tradução das funções SQL
`ensure_tackle_row`, `admin_adjust_tackle`, `purchase_product`,
`grant_store_product_access`, `is_user_premium` e `can_create_bolao` do
projeto original.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.product_features import legacy_games_enabled, legacy_games_only, restricted_feature

from .models import (
    AccessGrantType,
    Plan,
    StoreOrder,
    StoreProduct,
    Subscription,
    SubscriptionStatus,
    TackleTransaction,
    TackleTransactionType,
    UserTackle,
)


def ensure_tackle_row(user) -> UserTackle:
    """Garante que o usuário tem uma linha de carteira Tackle (saldo 0), criando-a se ainda não existir."""
    wallet, _created = UserTackle.objects.get_or_create(user=user)
    return wallet


@transaction.atomic
@legacy_games_only
def admin_adjust_tackle(*, user, amount: int, type: str, description: str | None = None, reference_id=None) -> UserTackle:
    """
    Ajusta o saldo de Tackle de um usuário (positivo credita, negativo
    debita) e grava a linha correspondente no ledger, atomicamente. Chamado
    tanto por ações administrativas diretas quanto por outras rotinas deste
    módulo (compra na loja, prêmio de bolão) — a checagem de "quem tem
    permissão de chamar isso com `type=admin_grant/admin_remove`" é
    responsabilidade da VIEW, não deste serviço (ver `views.py`).

    `GREATEST(0, ...)`: o saldo nunca fica negativo, mesmo que um débito
    peça mais do que o usuário tem — o excesso é simplesmente descartado
    (mesmo comportamento do SQL original).
    """
    wallet = ensure_tackle_row(user)
    wallet.balance = max(0, wallet.balance + amount)
    wallet.save(update_fields=["balance", "updated_at"])

    TackleTransaction.objects.create(
        user=user, amount=amount, balance_after=wallet.balance, type=type,
        description=description, reference_id=reference_id,
    )
    return wallet


def is_user_premium(user) -> bool:
    """Réplica de `is_user_premium()`: existe assinatura ativa/trial para o plano `slug='premium'`?"""
    return valid_subscriptions(user).filter(plan__slug='premium').exists()


def valid_subscriptions(user):
    from django.db.models import Q
    return Subscription.objects.filter(user=user, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL]).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))


def premium_feature(user, key):
    if not user or not user.is_authenticated:
        return False
    return user.is_staff or valid_subscriptions(user).filter(plan__features__feature_key=key, plan__features__enabled=True).exists()


def can_create_bolao(user) -> bool:
    """
    Réplica de `can_create_bolao()`: gate por FEATURE (`plan_features.feature_key='create_bolao'`),
    não por "é premium?" hardcoded — se um dia quiserem revogar só essa
    permissão sem mexer no resto do Premium, é uma linha de dado, não uma
    mudança de código (ver docstring de `models.PlanFeature`).
    """
    if not legacy_games_enabled():
        return False
    return Subscription.objects.filter(
        user=user, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL],
        plan__features__feature_key="create_bolao", plan__features__enabled=True,
    ).exists()


def has_feature(user, feature_key: str) -> tuple[bool, int | None]:
    """
    Checagem genérica de feature flag: devolve `(liberado?, limite_ou_None)`.
    Usuário sem assinatura ativa cai automaticamente no plano `free`
    (mesma convenção de "ausência de assinatura = Gratuito implícito").
    """
    if not legacy_games_enabled() and restricted_feature(feature_key):
        return False, None
    sub = valid_subscriptions(user).select_related("plan").first()
    plan = sub.plan if sub else Plan.objects.filter(slug="free").first()
    if plan is None:
        return False, None
    feature = plan.features.filter(feature_key=feature_key).first()
    if feature is None:
        return False, None
    return feature.enabled, feature.limit_value


@transaction.atomic
def grant_premium_days(*, user, days: int | None) -> Subscription:
    """
    Concede/estende Premium por `days` dias. Se o usuário já tem uma
    assinatura Premium ativa/trial não vencida, os dias são SOMADOS ao fim
    dela (em vez de sobrescrever) — conceder 30 dias duas vezes seguidas dá
    60 dias de Premium, não reseta o contador. Reaproveitada pelo benefício
    automático de produto da loja (`grant_store_product_access`) e pela
    concessão manual de staff (`views.AdminGrantPremiumView`).

    `days=None` concede Premium SEM data de expiração (`expires_at` fica
    nulo) — "para sempre". Nenhuma rotina do site expira uma assinatura por
    tempo hoje (isso só acontece via webhook do Stripe, que só existe pra
    assinatura de verdade); combinado com `status=active`, o efeito prático
    é permanente até alguém cancelar manualmente. Sobrescreve qualquer prazo
    anterior (não faz sentido "somar dias" a algo que já não teria fim).
    """
    premium_plan = Plan.objects.filter(slug="premium").first()
    if premium_plan is None:
        raise ValidationError("Plano Premium não está cadastrado.")

    sub = Subscription.objects.filter(
        user=user, plan=premium_plan, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL],
    ).first()

    if days is None:
        nova_expiracao = None
    else:
        base = sub.expires_at if (sub and sub.expires_at and sub.expires_at > timezone.now()) else timezone.now()
        nova_expiracao = base + timezone.timedelta(days=days)

    if sub:
        sub.expires_at = nova_expiracao
        sub.status = SubscriptionStatus.ACTIVE
        sub.save(update_fields=["expires_at", "status", "updated_at"])
        return sub
    return Subscription.objects.create(user=user, plan=premium_plan, status=SubscriptionStatus.ACTIVE, expires_at=nova_expiracao)


@transaction.atomic
def grant_store_product_access(*, user, product: StoreProduct) -> None:
    """
    Concede o benefício automático de um produto (se houver) logo após uma
    compra ser confirmada — chamada tanto por `purchase_product` (compra em
    Tackle, síncrona) quanto pelo webhook de pagamento com cartão (compra
    em dinheiro real, assíncrona), nunca exposta direto ao cliente.
    """
    if not legacy_games_enabled() and (product.access_grant_type == AccessGrantType.BOLAO or product.access_grant_bolao_id):
        raise ValidationError('Este produto está indisponível.')
    if product.access_grant_type == AccessGrantType.BOLAO and product.access_grant_bolao_id:
        from apps.boloes.services import join_bolao

        join_bolao(user=user, bolao=product.access_grant_bolao)

    elif product.access_grant_type == AccessGrantType.PREMIUM and product.access_grant_premium_days:
        try:
            grant_premium_days(user=user, days=product.access_grant_premium_days)
        except ValidationError:
            return  # plano Premium não cadastrado — produto mal configurado, não trava a compra


@transaction.atomic
@legacy_games_only
def purchase_product(*, user, product: StoreProduct) -> StoreOrder:
    """
    Compra um produto pagando em Tackle (síncrona — nunca envolve o Stripe).
    Compra com dinheiro real segue outro caminho, via
    `stripe_service.criar_checkout_loja` + webhook.
    """
    if product.status != "ativo":
        raise ValidationError("Produto não encontrado.")
    if not product.tackle_price:
        raise ValidationError("Produto sem preço em Tackle configurado.")
    if product.stock == 0:
        raise ValidationError("Produto sem estoque.")

    wallet = ensure_tackle_row(user)
    if wallet.balance < product.tackle_price:
        raise ValidationError("Tackle insuficiente.")

    order = StoreOrder.objects.create(user=user, product=product, product_name=product.name, tackle_spent=product.tackle_price)

    admin_adjust_tackle(
        user=user, amount=-product.tackle_price, type=TackleTransactionType.STORE_PURCHASE,
        description=f"Compra: {product.name}", reference_id=product.id,
    )

    if product.stock > 0:
        StoreProduct.objects.filter(pk=product.pk).update(stock=product.stock - 1)

    grant_store_product_access(user=user, product=product)
    return order
