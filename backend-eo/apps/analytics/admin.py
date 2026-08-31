from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import AlertRule, AnalyticsQueryHistory, AnalyticsSavedQuery, ChecklistItem, MatchChecklistCompletion, MatchNote


@admin.register(AnalyticsSavedQuery)
class AnalyticsSavedQueryAdmin(ModelAdmin):
    list_display = ["name", "metric_key", "visibility", "is_favorite"]
    list_filter = ["visibility", "is_favorite"]


@admin.register(AnalyticsQueryHistory)
class AnalyticsQueryHistoryAdmin(ModelAdmin):
    list_display = ["metric_key", "user", "result_count", "created_at"]


@admin.register(ChecklistItem)
class ChecklistItemAdmin(ModelAdmin):
    list_display = ["label", "sort_order", "active"]
    list_filter = ["active"]


@admin.register(MatchChecklistCompletion)
class MatchChecklistCompletionAdmin(ModelAdmin):
    list_display = ["match", "checklist_item", "completed"]
    list_filter = ["completed"]


@admin.register(AlertRule)
class AlertRuleAdmin(ModelAdmin):
    list_display = ["label", "rule_key", "threshold", "active"]
    list_filter = ["active"]


@admin.register(MatchNote)
class MatchNoteAdmin(ModelAdmin):
    list_display = ["match", "created_at"]
