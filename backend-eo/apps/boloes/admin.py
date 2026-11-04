from django.contrib import admin
from unfold.admin import ModelAdmin as UnfoldModelAdmin, TabularInline
from apps.core.product_features import DormantGamesAdminMixin


class ModelAdmin(DormantGamesAdminMixin, UnfoldModelAdmin):
    pass

from .models import Bolao, BolaoMatch, BolaoMatchOdds, BolaoParticipant, BolaoPrediction


class BolaoMatchOddsInline(TabularInline):
    model = BolaoMatchOdds
    extra = 0


@admin.register(Bolao)
class BolaoAdmin(ModelAdmin):
    list_display = ["name", "status", "start_date", "end_date", "created_by"]
    list_filter = ["status"]
    search_fields = ["name"]


@admin.register(BolaoMatch)
class BolaoMatchAdmin(ModelAdmin):
    list_display = ["home_team", "away_team", "bolao", "status", "match_date"]
    list_filter = ["status"]
    inlines = [BolaoMatchOddsInline]


@admin.register(BolaoParticipant)
class BolaoParticipantAdmin(ModelAdmin):
    list_display = ["user", "bolao", "fichas_balance", "total_points", "total_correct"]
    search_fields = ["user__email"]


@admin.register(BolaoPrediction)
class BolaoPredictionAdmin(ModelAdmin):
    list_display = ["user", "match", "outcome_label", "fichas_wager", "status", "points_earned"]
    list_filter = ["status"]
