from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AlertRuleViewSet,
    AnalyticsQueryHistoryViewSet,
    AnalyticsQueryView,
    AnalyticsSavedQueryViewSet,
    AnovaView,
    ChecklistItemViewSet,
    ChiSquareView,
    CompareAggregateView,
    CompareCoachView,
    ComparePlayerView,
    CompareTeamView,
    ConfidenceIntervalView,
    CorrelationView,
    FilterOptionsView,
    GoalsHeatmapView,
    MatchChecklistCompletionViewSet,
    MatchNoteViewSet,
    MetricFieldsView,
    MonteCarloView,
    OverviewView,
    PatternsView,
    ScatterView,
    TTestView,
)

router = DefaultRouter()
router.register("saved-queries", AnalyticsSavedQueryViewSet, basename="analytics-saved-query")
router.register("query-history", AnalyticsQueryHistoryViewSet, basename="analytics-query-history")
router.register("checklist-items", ChecklistItemViewSet, basename="checklist-item")
router.register("checklist-completions", MatchChecklistCompletionViewSet, basename="checklist-completion")
router.register("alert-rules", AlertRuleViewSet, basename="alert-rule")
router.register("match-notes", MatchNoteViewSet, basename="match-note")

urlpatterns = [
    # Central de Análises — endpoints calculados (não-CRUD, ver comentário em views.py)
    path("metric-fields/", MetricFieldsView.as_view(), name="analytics-metric-fields"),
    path("filter-options/", FilterOptionsView.as_view(), name="analytics-filter-options"),
    path("overview/", OverviewView.as_view(), name="analytics-overview"),
    path("patterns/", PatternsView.as_view(), name="analytics-patterns"),
    path("query/", AnalyticsQueryView.as_view(), name="analytics-query"),
    path("scatter/", ScatterView.as_view(), name="analytics-scatter"),
    path("goals-heatmap/", GoalsHeatmapView.as_view(), name="analytics-goals-heatmap"),
    path("compare/team/", CompareTeamView.as_view(), name="analytics-compare-team"),
    path("compare/coach/", CompareCoachView.as_view(), name="analytics-compare-coach"),
    path("compare/player/", ComparePlayerView.as_view(), name="analytics-compare-player"),
    path("compare/aggregate/", CompareAggregateView.as_view(), name="analytics-compare-aggregate"),
    path("stats/correlation/", CorrelationView.as_view(), name="analytics-stats-correlation"),
    path("stats/confidence-interval/", ConfidenceIntervalView.as_view(), name="analytics-stats-ci"),
    path("stats/t-test/", TTestView.as_view(), name="analytics-stats-ttest"),
    path("stats/chi-square/", ChiSquareView.as_view(), name="analytics-stats-chi-square"),
    path("stats/anova/", AnovaView.as_view(), name="analytics-stats-anova"),
    path("stats/monte-carlo/", MonteCarloView.as_view(), name="analytics-stats-monte-carlo"),
    *router.urls,
]
