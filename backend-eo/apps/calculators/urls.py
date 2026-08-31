from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BacktestView,
    BetJournalEntryViewSet,
    CalculadoraValorView,
    DevigView,
    PublicPredictionViewSet,
    SimulatedBetViewSet,
    StrategySimulationViewSet,
)

router = DefaultRouter()
router.register("bet-journal", BetJournalEntryViewSet, basename="bet-journal")
router.register("strategy-simulations", StrategySimulationViewSet, basename="strategy-simulation")
router.register("simulated-bets", SimulatedBetViewSet, basename="simulated-bet")
router.register("public-predictions", PublicPredictionViewSet, basename="public-prediction")

urlpatterns = [
    path("valor/", CalculadoraValorView.as_view(), name="calculadora-valor"),
    path("devig/", DevigView.as_view(), name="devig"),
    path("backtest/", BacktestView.as_view(), name="backtest"),
    *router.urls,
]
