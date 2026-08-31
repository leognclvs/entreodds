from rest_framework import serializers

from .models import Bookmaker, BettingOpportunity, Market, MarketSelection, MatchMarketOdds


class BookmakerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bookmaker
        fields = ["id", "name", "logo", "active", "sort_order", "created_at"]
        read_only_fields = ["id", "created_at"]


class MarketSelectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MarketSelection
        fields = ["id", "market", "label", "status", "sort_order", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class MarketSerializer(serializers.ModelSerializer):
    """Inclui as seleções aninhadas (só leitura) para o cliente não precisar de uma segunda chamada por mercado."""

    selecoes = MarketSelectionSerializer(many=True, read_only=True)

    class Meta:
        model = Market
        fields = ["id", "name", "status", "sort_order", "selecoes", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        qs = Market.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe um mercado com este nome.")
        return value


class MatchMarketOddsSerializer(serializers.ModelSerializer):
    selection_label = serializers.CharField(source="selection.label", read_only=True)
    market_name = serializers.CharField(source="selection.market.name", read_only=True)

    class Meta:
        model = MatchMarketOdds
        fields = [
            "id", "match", "selection", "selection_label", "market_name",
            "opening_odds", "highest_odds", "lowest_odds", "closing_odds",
            "source", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class BettingOpportunitySerializer(serializers.ModelSerializer):
    class Meta:
        model = BettingOpportunity
        fields = "__all__"
        read_only_fields = ["id", "created_at"]
