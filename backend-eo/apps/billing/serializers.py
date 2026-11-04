from rest_framework import serializers
from apps.core.product_features import legacy_games_enabled, restricted_feature

from .models import Plan, PlanFeature, StoreOrder, StoreProduct, Subscription, TackleTransaction, UserTackle


class PlanFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanFeature
        fields = "__all__"
        read_only_fields = ["id"]


class PlanSerializer(serializers.ModelSerializer):
    features = PlanFeatureSerializer(many=True, read_only=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not legacy_games_enabled():
            data['features'] = [feature for feature in data['features'] if not restricted_feature(feature['feature_key'])]
        return data

    class Meta:
        model = Plan
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan_slug = serializers.CharField(source="plan.slug", read_only=True)

    class Meta:
        model = Subscription
        fields = "__all__"
        read_only_fields = [
            "id", "user", "started_at", "stripe_customer_id", "stripe_subscription_id",
            "created_at", "updated_at",
        ]


class StoreProductSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        if not legacy_games_enabled() and (attrs.get('access_grant_type') == 'bolao' or attrs.get('access_grant_bolao') or attrs.get('tackle_price') is not None):
            raise serializers.ValidationError('Este benefício está desativado.')
        if not legacy_games_enabled():
            attrs.pop('tackle_price', None)
            attrs.pop('access_grant_bolao', None)
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not legacy_games_enabled():
            data['tackle_price'] = None
        return data

    class Meta:
        model = StoreProduct
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class StoreOrderSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = StoreOrder
        fields = "__all__"
        read_only_fields = ["id", "user", "product_name", "tackle_spent", "status", "created_at"]


class UserTackleSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserTackle
        fields = ["user", "balance", "updated_at"]
        read_only_fields = ["user", "balance", "updated_at"]


class TackleTransactionSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = TackleTransaction
        fields = "__all__"
        read_only_fields = [f.name for f in TackleTransaction._meta.fields]  # ledger — só leitura, sempre gravado por services.py


class AdminAdjustTackleSerializer(serializers.Serializer):
    """Entrada de `views.AdminAdjustTackleView` — só staff (ver views.py)."""

    user_id = serializers.UUIDField()
    amount = serializers.IntegerField()
    type = serializers.ChoiceField(choices=["admin_grant", "admin_remove"])
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class AdminGrantPremiumSerializer(serializers.Serializer):
    """Entrada de `views.AdminGrantPremiumView` — só staff (ver `services.grant_premium_days`). `days` ausente/nulo = Premium sem data de expiração ("para sempre")."""

    user_id = serializers.UUIDField()
    days = serializers.IntegerField(min_value=1, max_value=3650, required=False, allow_null=True, default=None)


class PurchaseProductSerializer(serializers.Serializer):
    product_id = serializers.PrimaryKeyRelatedField(queryset=StoreProduct.objects.all())


class CheckoutSessionSerializer(serializers.Serializer):
    """Resposta comum dos endpoints de checkout Stripe (loja e assinatura)."""

    checkout_url = serializers.URLField()
