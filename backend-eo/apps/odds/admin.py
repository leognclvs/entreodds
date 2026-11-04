from django.contrib import admin
from unfold.admin import ModelAdmin as UnfoldModelAdmin, TabularInline
from apps.core.product_features import DormantGamesAdminMixin


class ModelAdmin(DormantGamesAdminMixin, UnfoldModelAdmin):
    pass

from .models import Bookmaker, BettingOpportunity, Market, MarketSelection, MatchMarketOdds


@admin.register(Bookmaker)
class BookmakerAdmin(ModelAdmin):
    list_display = ["name", "active", "sort_order"]
    list_filter = ["active"]


class MarketSelectionInline(TabularInline):
    model = MarketSelection
    extra = 1


@admin.register(Market)
class MarketAdmin(ModelAdmin):
    list_display = ["name", "status", "sort_order"]
    list_filter = ["status"]
    search_fields = ["name"]
    inlines = [MarketSelectionInline]


@admin.register(MarketSelection)
class MarketSelectionAdmin(ModelAdmin):
    list_display = ["market", "label", "status", "sort_order"]
    list_filter = ["status", "market"]


@admin.register(MatchMarketOdds)
class MatchMarketOddsAdmin(ModelAdmin):
    list_display = ["match", "selection", "opening_odds", "closing_odds", "source"]
    search_fields = ["match__home_team_name", "match__away_team_name"]


@admin.register(BettingOpportunity)
class BettingOpportunityAdmin(ModelAdmin):
    list_display = ["bet_label", "home_team", "away_team", "odds", "ev", "status"]
    list_filter = ["status", "bookmaker"]
    search_fields = ["home_team", "away_team", "bet_label"]
