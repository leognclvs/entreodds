from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AchievementViewSet,
    ActivityEventViewSet,
    CommentViewSet,
    FeedPostViewSet,
    GlobalRankingView,
    GrantRankingRewardsView,
    NotificationViewSet,
    UserAchievementViewSet,
    UserRelationViewSet,
    UserStatsViewSet,
    UserSuggestionsView,
)

router = DefaultRouter()
router.register("stats", UserStatsViewSet, basename="user-stats")
router.register("achievements", AchievementViewSet, basename="achievement")
router.register("user-achievements", UserAchievementViewSet, basename="user-achievement")
router.register("activity", ActivityEventViewSet, basename="activity-event")
router.register("relations", UserRelationViewSet, basename="user-relation")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("feed", FeedPostViewSet, basename="feed-post")
router.register("comments", CommentViewSet, basename="comment")

urlpatterns = [
    path("ranking/", GlobalRankingView.as_view(), name="global-ranking"),
    path("ranking/reward/", GrantRankingRewardsView.as_view(), name="grant-ranking-rewards"),
    path("suggestions/", UserSuggestionsView.as_view(), name="user-suggestions"),
    *router.urls,
]
