from django.core.exceptions import ValidationError as DjangoValidationError
from django.views.decorators.csrf import csrf_exempt
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from . import stripe_service
from .models import Plan, StoreOrder, StoreProduct, Subscription, TackleTransaction
from .serializers import (
    AdminAdjustTackleSerializer,
    AdminGrantPremiumSerializer,
    CheckoutSessionSerializer,
    PlanSerializer,
    PurchaseProductSerializer,
    StoreOrderSerializer,
    StoreProductSerializer,
    SubscriptionSerializer,
    TackleTransactionSerializer,
    UserTackleSerializer,
)
from .services import admin_adjust_tackle, ensure_tackle_row, grant_premium_days, purchase_product


class PlanViewSet(ReadOnlyModelViewSet):
    """Leitura pública — o catálogo de planos é vitrine (checkout é feito por outra rota, ver `SubscriptionCheckoutView`)."""

    queryset = Plan.objects.filter(active=True).prefetch_related("features")
    serializer_class = PlanSerializer
    permission_classes = [AllowAny]


class MySubscriptionView(APIView):
    """GET /api/billing/my-subscription/ — a assinatura ativa/trial do usuário logado, ou null (plano Gratuito implícito)."""

    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def get(self, request):
        from .services import valid_subscriptions
        sub = valid_subscriptions(request.user).select_related("plan").first()
        return Response(SubscriptionSerializer(sub).data if sub else None)


class SubscriptionCheckoutView(APIView):
    """POST /api/billing/subscriptions/checkout/ — cria a Checkout Session de assinatura do Premium."""

    permission_classes = [IsAuthenticated]
    serializer_class = CheckoutSessionSerializer

    def post(self, request):
        try:
            url = stripe_service.criar_checkout_assinatura(
                user=request.user,
                success_url=request.data.get("success_url", ""),
                cancel_url=request.data.get("cancel_url", ""),
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message) from exc
        return Response(CheckoutSessionSerializer({"checkout_url": url}).data)


class CancelSubscriptionView(APIView):
    """POST /api/billing/subscriptions/cancel/ — o próprio usuário pede cancelamento (efetiva no fim do período já pago)."""

    permission_classes = [IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def post(self, request):
        try:
            sub = stripe_service.cancelar_assinatura(user=request.user)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message) from exc
        return Response(SubscriptionSerializer(sub).data)


@csrf_exempt
def subscription_webhook(request):
    """
    POST /api/billing/webhooks/stripe/subscription/ — endpoint de webhook
    puro Django (não DRF): o Stripe envia o corpo BRUTO da requisição, que
    precisa ser validado byte a byte contra a assinatura no cabeçalho
    `Stripe-Signature` ANTES de qualquer parsing — um `APIView` do DRF já
    teria tentado fazer parse do JSON antes de chegarmos a essa validação,
    o que quebraria a verificação de assinatura (que depende dos bytes
    exatos recebidos). `csrf_exempt` é necessário porque o Stripe não tem
    como enviar um token CSRF do Django.
    """
    from django.http import HttpResponse, HttpResponseBadRequest

    try:
        stripe_service.processar_webhook_assinatura(request.body, request.headers.get("Stripe-Signature", ""))
    except Exception as exc:  # qualquer falha de verificação/parsing = requisição rejeitada
        return HttpResponseBadRequest(str(exc))
    return HttpResponse(status=200)


@csrf_exempt
def store_webhook(request):
    """POST /api/billing/webhooks/stripe/store/ — mesmo raciocínio de `subscription_webhook`, para o fluxo da loja."""
    from django.http import HttpResponse, HttpResponseBadRequest

    try:
        stripe_service.processar_webhook_loja(request.body, request.headers.get("Stripe-Signature", ""))
    except Exception as exc:
        return HttpResponseBadRequest(str(exc))
    return HttpResponse(status=200)


class StoreProductViewSet(ModelViewSet):
    queryset = StoreProduct.objects.select_related("access_grant_bolao").all()
    serializer_class = StoreProductSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]
    filterset_fields = ["category", "status"]

    def get_queryset(self):
        from apps.core.product_features import legacy_games_enabled
        from django.db.models import Q
        rows = super().get_queryset()
        if not legacy_games_enabled():
            rows = rows.exclude(Q(access_grant_type='bolao') | Q(access_grant_bolao__isnull=False))
            rows = rows.filter(Q(real_price__gt=0) | (Q(stripe_price_id__isnull=False) & ~Q(stripe_price_id='')))
        return rows


class MyOrdersViewSet(ReadOnlyModelViewSet):
    """Pedidos do próprio usuário (ou todos, para staff)."""

    serializer_class = StoreOrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        base = StoreOrder.objects.select_related("product", "user__profile")
        return base.all() if user.is_staff else base.filter(user=user)


class PurchaseProductView(APIView):
    """POST /api/billing/store/purchase/ — compra síncrona em Tackle (compra com cartão usa `StoreCheckoutView`)."""

    permission_classes = [IsAuthenticated]
    serializer_class = PurchaseProductSerializer

    def post(self, request):
        serializer = PurchaseProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = purchase_product(user=request.user, product=serializer.validated_data["product_id"])
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message) from exc
        return Response(StoreOrderSerializer(order).data)


class StoreCheckoutView(APIView):
    """POST /api/billing/store/checkout/ — checkout Stripe (pagamento único) para um produto."""

    permission_classes = [IsAuthenticated]
    serializer_class = CheckoutSessionSerializer

    def post(self, request):
        product = StoreProduct.objects.filter(pk=request.data.get("product_id")).first()
        if product is None:
            raise DRFValidationError("Produto não encontrado.")
        try:
            url = stripe_service.criar_checkout_loja(
                user=request.user, product=product,
                success_url=request.data.get("success_url", ""), cancel_url=request.data.get("cancel_url", ""),
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message) from exc
        return Response(CheckoutSessionSerializer({"checkout_url": url}).data)


class MyWalletView(APIView):
    """GET /api/billing/my-wallet/ — saldo de Tackle do usuário logado."""

    permission_classes = [IsAuthenticated]
    serializer_class = UserTackleSerializer

    def get(self, request):
        wallet = ensure_tackle_row(request.user)
        return Response(UserTackleSerializer(wallet).data)


class MyTackleTransactionsViewSet(ReadOnlyModelViewSet):
    serializer_class = TackleTransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        base = TackleTransaction.objects.select_related("user__profile")
        return base if user.is_staff else base.filter(user=user)


class AdminAdjustTackleView(APIView):
    """POST /api/billing/admin/adjust-tackle/ — só staff (equivalente a `admin_adjust_tackle()`, checagem de admin feita aqui, não no serviço)."""

    permission_classes = [IsStaffOnly]
    serializer_class = AdminAdjustTackleSerializer

    def post(self, request):
        from apps.accounts.models import User

        serializer = AdminAdjustTackleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(pk=serializer.validated_data["user_id"]).first()
        if user is None:
            raise DRFValidationError("Usuário não encontrado.")
        wallet = admin_adjust_tackle(
            user=user, amount=serializer.validated_data["amount"], type=serializer.validated_data["type"],
            description=serializer.validated_data.get("description"),
        )
        return Response(UserTackleSerializer(wallet).data)


class AdminGrantPremiumView(APIView):
    """POST /api/billing/admin/grant-premium/ — só staff. Concede/estende Premium por N dias (ver `services.grant_premium_days`)."""

    permission_classes = [IsStaffOnly]
    serializer_class = AdminGrantPremiumSerializer

    def post(self, request):
        from apps.accounts.models import User

        serializer = AdminGrantPremiumSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(pk=serializer.validated_data["user_id"]).first()
        if user is None:
            raise DRFValidationError("Usuário não encontrado.")
        try:
            sub = grant_premium_days(user=user, days=serializer.validated_data["days"])
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message) from exc
        return Response(SubscriptionSerializer(sub).data)
