from django.urls import path
from rest_framework.routers import DefaultRouter

from .broadcast_views import BroadcastOutputView, BroadcastPanelView
from .views import (
    CatalogFixtureDetailView,
    CatalogFixturePredictionView,
    CatalogFixtureH2HView,
    CatalogFixtureUnavailableView,
    FixtureDetailView,
    FixtureH2HView,
    FixturePredictionView,
    ImageProxyView,
    LiveScoresView,
    PlayerView,
    TeamView,
    TrackedLeagueViewSet,
)

router = DefaultRouter()
router.register("leagues", TrackedLeagueViewSet, basename="sofa-league")

urlpatterns = [
    path("fixtures/<uuid:catalog_id>/", CatalogFixtureDetailView.as_view()),
    path("fixtures/<uuid:catalog_id>/predict/", CatalogFixturePredictionView.as_view()),
    path("fixtures/<uuid:catalog_id>/head-to-head/", CatalogFixtureH2HView.as_view()),
    path("image/<str:kind>/<int:rid>/", ImageProxyView.as_view(), name="sofa-image"),
    path("livescores/", LiveScoresView.as_view(), name="sofa-livescores"),
    path("broadcast/panel/", BroadcastPanelView.as_view(), name="sofa-broadcast-panel"),
    path("broadcast/output/", BroadcastOutputView.as_view(), name="sofa-broadcast-output"),
    path("fixtures/<int:rid>/predict/", FixturePredictionView.as_view(), name="sofa-fixture-predict"),
    path("fixtures/<int:rid>/head-to-head/", FixtureH2HView.as_view(), name="sofa-fixture-h2h"),
    path("fixtures/<int:rid>/", FixtureDetailView.as_view(), name="sofa-fixture-detail"),
    path("teams/<int:rid>/", TeamView.as_view(), name="sofa-team"),
    path("players/<int:rid>/", PlayerView.as_view(), name="sofa-player"),
    *router.urls,
]
