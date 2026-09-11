from decimal import Decimal

from rest_framework import serializers

from .models import BetJournalEntry, PublicPrediction, SimulatedBet, SimulatedBetLeg, StrategySimulation
from .services import place_public_prediction, resolve_public_prediction


# ═══════════════════════════════════════════════════════════════════════════
# Calculadora "sem estado" — não é ligada a nenhum model, só expõe as
# funções de formulas.py como um endpoint de cálculo puro.
# ═══════════════════════════════════════════════════════════════════════════

class CalculoValorEntradaSerializer(serializers.Serializer):
    """Entrada aceita por `views.CalculadoraValorView`."""

    probabilidade_justa = serializers.FloatField(min_value=0, max_value=1, help_text="Probabilidade estimada (0 a 1) de o evento acontecer.")
    odd_oferecida = serializers.FloatField(min_value=1, help_text="Odd decimal oferecida pela casa de apostas.")


class CalculoValorSaidaSerializer(serializers.Serializer):
    odd_justa = serializers.DecimalField(max_digits=8, decimal_places=2)
    probabilidade_implicita_na_odd = serializers.DecimalField(max_digits=8, decimal_places=4)
    ev = serializers.DecimalField(max_digits=8, decimal_places=4)
    eh_aposta_de_valor = serializers.BooleanField()
    fracao_kelly = serializers.DecimalField(max_digits=6, decimal_places=4)


class DevigEntradaSerializer(serializers.Serializer):
    odds = serializers.ListField(
        child=serializers.FloatField(min_value=1, allow_null=True),
        help_text="Odds de TODAS as seleções do mesmo mercado (ex.: [casa, empate, fora]).",
    )


class DevigSaidaSerializer(serializers.Serializer):
    probabilidades_sem_margem = serializers.ListField(child=serializers.DecimalField(max_digits=10, decimal_places=6, allow_null=True))


# ═══════════════════════════════════════════════════════════════════════════
# Models
# ═══════════════════════════════════════════════════════════════════════════

class BetJournalEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = BetJournalEntry
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at", "updated_at"]


class StrategySimulationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StrategySimulation
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at"]


class SimulatedBetLegSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulatedBetLeg
        fields = "__all__"
        read_only_fields = ["id"]


class SimulatedBetSerializer(serializers.ModelSerializer):
    pernas = SimulatedBetLegSerializer(many=True, read_only=True)

    class Meta:
        model = SimulatedBet
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = SimulatedBet(
            bet_type=attrs.get("bet_type", getattr(self.instance, "bet_type", None)),
            system_k=attrs.get("system_k", getattr(self.instance, "system_k", None)),
            system_combinations=attrs.get("system_combinations", getattr(self.instance, "system_combinations", None)),
        )
        instance.clean()
        return attrs


class PublicPredictionSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = PublicPrediction
        fields = "__all__"
        read_only_fields = ["id", "user", "status", "profit_units", "resolved_at", "created_at"]

    def create(self, validated_data):
        request = self.context["request"]
        return place_public_prediction(
            user=request.user,
            sm_fixture_id=validated_data["sm_fixture_id"],
            home_team_name=validated_data["home_team_name"],
            away_team_name=validated_data["away_team_name"],
            match_date=validated_data["match_date"],
            competition=validated_data.get("competition") or "",
            market_id_legado=validated_data["market_id_legado"],
            outcome_label=validated_data["outcome_label"],
            odds=validated_data["odds"],
            fair_odds=validated_data.get("fair_odds"),
            stake_units=validated_data.get("stake_units", 1),
        )


class BacktestEntradaSerializer(serializers.Serializer):
    """Entrada de `views.BacktestView` — parâmetros do replay (ver `services.run_backtest`)."""

    initial_bankroll = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    stake_mode = serializers.ChoiceField(choices=["fixa", "kelly", "kelly_meio", "kelly_quarto"])
    fixed_stake_units = serializers.DecimalField(max_digits=10, decimal_places=2, default=1, min_value=Decimal("0.01"))


class ResolverPalpiteSerializer(serializers.Serializer):
    """Entrada da action `PublicPredictionViewSet.resolver` (só staff, ver views.py)."""

    status = serializers.ChoiceField(choices=["ganhou", "perdeu", "anulada"])

    def save(self, **kwargs):
        prediction: PublicPrediction = self.context["prediction"]
        return resolve_public_prediction(prediction=prediction, status=self.validated_data["status"])
