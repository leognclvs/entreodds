from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminAdjustTackleView,
    AdminGrantPremiumView,
    CancelSubscriptionView,
    MyOrdersViewSet,
    MySubscriptionView,
    MyTackleTransactionsViewSet,
    MyWalletView,
    PlanViewSet,
    PurchaseProductView,
    StoreCheckoutView,
    StoreProductViewSet,
    SubscriptionCheckoutView,
    store_webhook,
    subscription_webhook,
)

router = DefaultRouter()
router.register("plans", PlanViewSet, basename="plan")
router.register("products", StoreProductViewSet, basename="store-product")
router.register("my-orders", MyOrdersViewSet, basename="my-order")
router.register("my-tackle-transactions", MyTackleTransactionsViewSet, basename="my-tackle-transaction")

urlpatterns = [
    path("my-subscription/", MySubscriptionView.as_view(), name="my-subscription"),
    path("subscriptions/checkout/", SubscriptionCheckoutView.as_view(), name="subscription-checkout"),
    path("subscriptions/cancel/", CancelSubscriptionView.as_view(), name="subscription-cancel"),
    path("store/checkout/", StoreCheckoutView.as_view(), name="store-checkout"),
    path("store/purchase/", PurchaseProductView.as_view(), name="store-purchase"),
    path("my-wallet/", MyWalletView.as_view(), name="my-wallet"),
    path("admin/adjust-tackle/", AdminAdjustTackleView.as_view(), name="admin-adjust-tackle"),
    path("admin/grant-premium/", AdminGrantPremiumView.as_view(), name="admin-grant-premium"),
    path("webhooks/stripe/subscription/", subscription_webhook, name="webhook-subscription"),
    path("webhooks/stripe/store/", store_webhook, name="webhook-store"),
    *router.urls,
]
