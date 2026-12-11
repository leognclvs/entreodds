from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Achievement, ActivityEvent, Comment, FeedPost, Notification, UserAchievement, UserRelation, UserStats, XPEvent


@admin.register(UserStats)
class UserStatsAdmin(ModelAdmin):
    list_display = ["user", "level", "xp", "reputation", "reputation_category", "total_predictions"]
    list_filter = ["reputation_category"]
    search_fields = ["user__email"]


@admin.register(XPEvent)
class XPEventAdmin(ModelAdmin):
    list_display = ["user", "action", "xp_amount", "created_at"]
    list_filter = ["action"]


@admin.register(Achievement)
class AchievementAdmin(ModelAdmin):
    list_display = ["name", "code", "tier"]
    search_fields = ["name", "code"]


@admin.register(UserAchievement)
class UserAchievementAdmin(ModelAdmin):
    list_display = ["user", "achievement", "unlocked_at"]


@admin.register(ActivityEvent)
class ActivityEventAdmin(ModelAdmin):
    list_display = ["user", "type", "created_at"]
    list_filter = ["type"]


@admin.register(UserRelation)
class UserRelationAdmin(ModelAdmin):
    list_display = ["actor", "relation_type", "target"]
    list_filter = ["relation_type"]


@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    list_display = ["user", "type", "read_at", "created_at"]
    list_filter = ["type"]


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ["user", "article", "created_at", "deleted_at"]
    search_fields = ["body"]


@admin.register(FeedPost)
class FeedPostAdmin(ModelAdmin):
    list_display = ["__str__", "kind", "pinned", "created_at", "deleted_at"]
    list_filter = ["kind", "pinned"]
    search_fields = ["title", "body"]
