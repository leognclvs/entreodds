from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Plan, PlanFeature, StoreOrder, StoreProduct, Subscription, TackleTransaction, UserTackle


class PlanFeatureInline(TabularInline):
    model = PlanFeature
    extra = 1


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
    list_display = ["name", "category", "tackle_price", "real_price", "stock", "status"]
    list_filter = ["category", "status"]
    search_fields = ["name"]


@admin.register(StoreOrder)
class StoreOrderAdmin(ModelAdmin):
    list_display = ["user", "product_name", "tackle_spent", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["user__email", "product_name"]


@admin.register(UserTackle)
class UserTackleAdmin(ModelAdmin):
    list_display = ["user", "balance", "updated_at"]
    search_fields = ["user__email"]


@admin.register(TackleTransaction)
class TackleTransactionAdmin(ModelAdmin):
    list_display = ["user", "amount", "balance_after", "type", "created_at"]
    list_filter = ["type"]
    search_fields = ["user__email"]
