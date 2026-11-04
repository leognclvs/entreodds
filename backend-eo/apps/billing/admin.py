from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from apps.core.product_features import DormantGamesAdminMixin, legacy_games_enabled

from .models import Plan, PlanFeature, StoreOrder, StoreProduct, Subscription, TackleTransaction, UserTackle


class PlanFeatureInline(TabularInline):
    model = PlanFeature
    extra = 1

    def get_queryset(self, request):
        rows = super().get_queryset(request)
        return rows if legacy_games_enabled() else rows.exclude(feature_key__iregex=r'exclusive_pools|strategy_simulator|bolao|boloes|tackle|aposta|bet|stake|kelly|devig|backtest|premio|reward')


@admin.register(Plan)
class PlanAdmin(ModelAdmin):
    list_display = ["name", "slug", "price_cents", "active"]
    inlines = [PlanFeatureInline]


@admin.register(Subscription)
class SubscriptionAdmin(ModelAdmin):
    list_display = ["user", "plan", "status", "expires_at", "cancel_at_period_end"]
    list_filter = ["status", "plan"]
    search_fields = ["user__email"]


@admin.register(StoreProduct)
class StoreProductAdmin(ModelAdmin):
    def get_exclude(self, request, obj=None):
        fields = super().get_exclude(request, obj) or ()
        return fields if legacy_games_enabled() else (*fields, 'tackle_price', 'access_grant_bolao')

    def get_queryset(self, request):
        rows = super().get_queryset(request)
        if not legacy_games_enabled():
            from django.db.models import Q
            rows = rows.exclude(Q(access_grant_type='bolao') | Q(access_grant_bolao__isnull=False))
        return rows

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        field = super().formfield_for_choice_field(db_field, request, **kwargs)
        if field and db_field.name == 'access_grant_type' and not legacy_games_enabled():
            field.choices = [choice for choice in field.choices if choice[0] != 'bolao']
        return field

    list_display = ["name", "category", "tackle_price", "real_price", "stock", "status"]
    list_filter = ["category", "status"]
    search_fields = ["name"]


@admin.register(StoreOrder)
class StoreOrderAdmin(ModelAdmin):
    list_display = ["user", "product_name", "tackle_spent", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["user__email", "product_name"]


@admin.register(UserTackle)
class UserTackleAdmin(DormantGamesAdminMixin, ModelAdmin):
    list_display = ["user", "balance", "updated_at"]
    search_fields = ["user__email"]


@admin.register(TackleTransaction)
class TackleTransactionAdmin(DormantGamesAdminMixin, ModelAdmin):
    list_display = ["user", "amount", "balance_after", "type", "created_at"]
    list_filter = ["type"]
    search_fields = ["user__email"]
