from django.urls import path
from rest_framework.routers import DefaultRouter
from .profiles import ProfileView, RefereeListView

from .views import (
    CompetitionChampionViewSet,
    CompetitionGroupStandingsView,
    CompetitionRuleViewSet,
    CompetitionSeasonViewSet,
    CompetitionStandingsView,
    CompetitionTopScorersView,
    CompetitionViewSet,
    FootballLogoDirectoryView,
    CountryViewSet,
    MatchEventViewSet,
    MatchHeadToHeadView,
    MatchStatsView,
    MatchViewSet,
    PlayerMatchStatViewSet,
    PlayerSeasonViewSet,
    PlayerStatsView,
    PlayerTransferViewSet,
    PlayerViewSet,
    SeasonViewSet,
    StandingsAdjustmentViewSet,
    TeamCareerStandingsView,
    TeamInsightView,
    TeamSeasonViewSet,
    TeamViewSet,
)

router = DefaultRouter()
router.register("countries", CountryViewSet, basename="country")
router.register("competitions", CompetitionViewSet, basename="competition")
router.register("teams", TeamViewSet, basename="team")
router.register("players", PlayerViewSet, basename="player")
router.register("player-transfers", PlayerTransferViewSet, basename="player-transfer")
router.register("seasons", SeasonViewSet, basename="season")
router.register("competition-seasons", CompetitionSeasonViewSet, basename="competition-season")
router.register("team-seasons", TeamSeasonViewSet, basename="team-season")
router.register("player-seasons", PlayerSeasonViewSet, basename="player-season")
router.register("competition-rules", CompetitionRuleViewSet, basename="competition-rule")
router.register("competition-champions", CompetitionChampionViewSet, basename="competition-champion")
router.register("standings-adjustments", StandingsAdjustmentViewSet, basename="standings-adjustment")
router.register("matches", MatchViewSet, basename="match")
router.register("match-events", MatchEventViewSet, basename="match-event")
router.register("player-match-stats", PlayerMatchStatViewSet, basename="player-match-stat")

urlpatterns = [
    path("profiles/referees/", RefereeListView.as_view()),
    path("profiles/<str:kind>/<str:identifier>/", ProfileView.as_view()),
    path("football-logos/", FootballLogoDirectoryView.as_view(), name="football-logo-directory"),
    # Endpoints calculados (ver apps.catalog.standings) — ficam fora do
    # router porque não são CRUD de um model, são leitura derivada.
    path("competitions/<uuid:pk>/standings/", CompetitionStandingsView.as_view(), name="competition-standings"),
    path("competitions/<uuid:pk>/group-standings/", CompetitionGroupStandingsView.as_view(), name="competition-group-standings"),
    path("competitions/<uuid:pk>/top-scorers/", CompetitionTopScorersView.as_view(), name="competition-top-scorers"),
    path("teams/<uuid:pk>/career-standings/", TeamCareerStandingsView.as_view(), name="team-career-standings"),
    path("teams/<uuid:pk>/insight/", TeamInsightView.as_view(), name="team-insight"),
    path("players/<uuid:pk>/stats/", PlayerStatsView.as_view(), name="player-stats"),
    path("matches/<uuid:pk>/stats/", MatchStatsView.as_view(), name="match-stats"),
    path("matches/<uuid:pk>/head-to-head/", MatchHeadToHeadView.as_view(), name="match-head-to-head"),
    *router.urls,
]
