from django.contrib import admin
from unfold.admin import ModelAdmin as UnfoldModelAdmin, TabularInline
from apps.core.product_features import DormantGamesAdminMixin


class ModelAdmin(DormantGamesAdminMixin, UnfoldModelAdmin):
    pass

from .models import BetJournalEntry, PublicPrediction, SimulatedBet, SimulatedBetLeg, StrategySimulation


@admin.register(BetJournalEntry)
class BetJournalEntryAdmin(ModelAdmin):
    list_display = ["user", "event_description", "odds", "stake", "result", "placed_at"]
    list_filter = ["result"]
    search_fields = ["event_description", "user__email"]


@admin.register(StrategySimulation)
class StrategySimulationAdmin(ModelAdmin):
    list_display = ["user", "name", "method", "num_bets", "created_at"]
    list_filter = ["method", "source"]


class SimulatedBetLegInline(TabularInline):
    model = SimulatedBetLeg
    extra = 1


@admin.register(SimulatedBet)
class SimulatedBetAdmin(ModelAdmin):
    list_display = ["label", "bet_type", "stake_type", "combined_odds", "result"]
    list_filter = ["bet_type", "result"]
    inlines = [SimulatedBetLegInline]


@admin.register(PublicPrediction)
class PublicPredictionAdmin(ModelAdmin):
    list_display = ["user", "outcome_label", "odds", "stake_units", "status", "home_team_name", "away_team_name"]
    list_filter = ["status"]
    search_fields = ["outcome_label", "user__email", "home_team_name", "away_team_name"]
