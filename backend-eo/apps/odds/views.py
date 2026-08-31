from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOrReadOnly

from .models import Bookmaker, BettingOpportunity, Market, MarketSelection, MatchMarketOdds
from .serializers import (
    BookmakerSerializer,
    BettingOpportunitySerializer,
    MarketSelectionSerializer,
    MarketSerializer,
    MatchMarketOddsSerializer,
)


class BookmakerViewSet(ModelViewSet):
    queryset = Bookmaker.objects.all()
    serializer_class = BookmakerSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]


class MarketViewSet(ModelViewSet):
    queryset = Market.objects.prefetch_related("selecoes").all()
    serializer_class = MarketSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]


class MarketSelectionViewSet(ModelViewSet):
    queryset = MarketSelection.objects.select_related("market").all()
    serializer_class = MarketSelectionSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["market"]


class MatchMarketOddsViewSet(ModelViewSet):
    queryset = MatchMarketOdds.objects.select_related("match", "selection", "selection__market").all()
    serializer_class = MatchMarketOddsSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["match", "selection"]


class BettingOpportunityViewSet(ModelViewSet):
    queryset = BettingOpportunity.objects.select_related("match").all()
    serializer_class = BettingOpportunitySerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["home_team", "away_team", "competition", "bet_label"]
    filterset_fields = ["status", "match", "bookmaker"]
