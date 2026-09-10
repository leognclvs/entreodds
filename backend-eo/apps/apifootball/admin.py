from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ApiCache, TrackedLeague


@admin.register(TrackedLeague)
class TrackedLeagueAdmin(ModelAdmin):
    list_display = ["name", "api_league_id", "season", "country", "is_active", "sort_order"]
    list_filter = ["is_active", "season"]
    search_fields = ["name", "slug"]
    readonly_fields = ["name", "country", "logo", "created_at"]


@admin.register(ApiCache)
class ApiCacheAdmin(ModelAdmin):
    list_display = ["cache_key", "endpoint", "fetched_at"]
    search_fields = ["cache_key"]
    readonly_fields = ["cache_key", "endpoint", "payload", "fetched_at"]
