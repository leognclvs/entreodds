from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    CalibrationObjectiveConfigView,
    CalibrationProfileViewSet,
    CalibrationScopeConfigViewSet,
    GerarMercadosView,
    MatchPredictionView,
    ModelVersionViewSet,
    OddsBandConfigViewSet,
    PredictionLogViewSet,
    PredictionMarketMappingViewSet,
    PredictionSettingsView,
)

router = DefaultRouter()
router.register("model-versions", ModelVersionViewSet, basename="model-version")
router.register("prediction-log", PredictionLogViewSet, basename="prediction-log")
router.register("calibration-profiles", CalibrationProfileViewSet, basename="calibration-profile")
router.register("calibration-scope-configs", CalibrationScopeConfigViewSet, basename="calibration-scope-config")
router.register("odds-band-configs", OddsBandConfigViewSet, basename="odds-band-config")
router.register("market-mapping", PredictionMarketMappingViewSet, basename="prediction-market-mapping")

urlpatterns = [
    path("settings/", PredictionSettingsView.as_view(), name="prediction-settings"),
    path("calibration-objective/", CalibrationObjectiveConfigView.as_view(), name="calibration-objective"),
    path("gerar-mercados/", GerarMercadosView.as_view(), name="gerar-mercados"),
    path("matches/<uuid:pk>/predict/", MatchPredictionView.as_view(), name="match-predict"),
    *router.urls,
]
