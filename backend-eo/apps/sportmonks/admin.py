from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ApiCache, PlayerFixtureStat, TrackedLeague


@admin.register(TrackedLeague)
class TrackedLeagueAdmin(ModelAdmin):
    list_display = ["name", "sm_league_id", "sm_season_id", "season_label", "country", "is_active", "sort_order"]
    list_filter = ["is_active", "season_label"]
    search_fields = ["name", "slug"]
    readonly_fields = ["name", "country", "logo", "season_label", "created_at"]


@admin.register(ApiCache)
class ApiCacheAdmin(ModelAdmin):
    list_display = ["cache_key", "endpoint", "fetched_at"]
    search_fields = ["cache_key"]
    readonly_fields = ["cache_key", "endpoint", "payload", "fetched_at"]


@admin.register(PlayerFixtureStat)
class PlayerFixtureStatAdmin(ModelAdmin):
    list_display = ["player_id", "date", "competition_name", "home_team_name", "away_team_name", "goals", "rating"]
    list_filter = ["competition_name"]
    search_fields = ["player_id", "fixture_id"]
