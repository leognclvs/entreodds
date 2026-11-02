from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ApiCache, CatalogImportState, SyncRun, TrackedLeague


@admin.register(TrackedLeague)
class TrackedLeagueAdmin(ModelAdmin):
    list_display = ["name", "tournament_id", "season_id", "season_label", "country", "is_active", "sort_order"]
    list_filter = ["is_active", "season_label"]
    search_fields = ["name", "slug"]
    readonly_fields = ["name", "country", "logo", "season_label", "created_at"]


@admin.register(SyncRun)
class SyncRunAdmin(ModelAdmin):
    list_display = ["league", "status", "progress", "total", "created_at", "finished_at"]
    readonly_fields = [f.name for f in SyncRun._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(ApiCache)
class ApiCacheAdmin(ModelAdmin):
    list_display = ["cache_key", "kind", "fetched_at"]
    search_fields = ["cache_key"]
    readonly_fields = ["cache_key", "kind", "payload", "fetched_at"]


@admin.register(CatalogImportState)
class CatalogImportStateAdmin(ModelAdmin):
    list_display = ["cache", "synced_at", "counts"]
    readonly_fields = ["cache", "fingerprint", "synced_at", "counts"]

    def has_add_permission(self, request):
        return False
