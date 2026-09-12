from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ApiCache, TrackedLeague


@admin.register(TrackedLeague)
class TrackedLeagueAdmin(ModelAdmin):
    list_display = ["name", "tournament_id", "season_id", "season_label", "country", "is_active", "sort_order"]
    list_filter = ["is_active", "season_label"]
    search_fields = ["name", "slug"]
    readonly_fields = ["name", "country", "logo", "season_label", "created_at"]


@admin.register(ApiCache)
class ApiCacheAdmin(ModelAdmin):
    list_display = ["cache_key", "kind", "fetched_at"]
    search_fields = ["cache_key"]
    readonly_fields = ["cache_key", "kind", "payload", "fetched_at"]
