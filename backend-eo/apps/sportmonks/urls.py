from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    FixtureDetailView,
    FixtureH2HView,
    FixtureOddsView,
    FixturePredictionsView,
    LiveScoresView,
    PlayerView,
    TeamView,
    TrackedLeagueViewSet,
)

router = DefaultRouter()
router.register("leagues", TrackedLeagueViewSet, basename="sm-league")

urlpatterns = [
    path("livescores/", LiveScoresView.as_view(), name="sm-livescores"),
    path("fixtures/<int:rid>/odds/", FixtureOddsView.as_view(), name="sm-fixture-odds"),
    path("fixtures/<int:rid>/predictions/", FixturePredictionsView.as_view(), name="sm-fixture-predictions"),
    path("fixtures/<int:rid>/head-to-head/", FixtureH2HView.as_view(), name="sm-fixture-h2h"),
    path("fixtures/<int:rid>/", FixtureDetailView.as_view(), name="sm-fixture-detail"),
    path("teams/<int:rid>/", TeamView.as_view(), name="sm-team"),
    path("players/<int:rid>/", PlayerView.as_view(), name="sm-player"),
    *router.urls,
]
