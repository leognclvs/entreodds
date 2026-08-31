from rest_framework.routers import DefaultRouter

from .views import (
    BettingOpportunityViewSet,
    BookmakerViewSet,
    MarketSelectionViewSet,
    MarketViewSet,
    MatchMarketOddsViewSet,
)

router = DefaultRouter()
router.register("bookmakers", BookmakerViewSet, basename="bookmaker")
router.register("markets", MarketViewSet, basename="market")
router.register("market-selections", MarketSelectionViewSet, basename="market-selection")
router.register("match-market-odds", MatchMarketOddsViewSet, basename="match-market-odds")
router.register("betting-opportunities", BettingOpportunityViewSet, basename="betting-opportunity")

urlpatterns = router.urls
