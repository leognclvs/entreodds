from rest_framework import serializers

from .models import (
    CalibrationObjectiveConfig,
    CalibrationProfile,
    CalibrationScopeConfig,
    ModelVersion,
    OddsBandConfig,
    PredictionLog,
    PredictionMarketMapping,
    PredictionSettings,
)


class PredictionSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PredictionSettings
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class ModelVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModelVersion
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class PredictionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = PredictionLog
        fields = "__all__"
        read_only_fields = ["id", "predicted_at", "actual_outcome", "resolved_at", "brier_score"]


class ResolverPredictionLogSerializer(serializers.Serializer):
    actual_outcome = serializers.BooleanField()


class CalibrationProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalibrationProfile
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class CalibrationObjectiveConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalibrationObjectiveConfig
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class CalibrationScopeConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalibrationScopeConfig
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = CalibrationScopeConfig(
            scope_level=attrs.get("scope_level", getattr(self.instance, "scope_level", None)),
            season=attrs.get("season", getattr(self.instance, "season", None)),
        )
        instance.clean()
        return attrs


class OddsBandConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = OddsBandConfig
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = OddsBandConfig(
            min_odds=attrs.get("min_odds", getattr(self.instance, "min_odds", None)),
            max_odds=attrs.get("max_odds", getattr(self.instance, "max_odds", None)),
        )
        instance.clean()
        return attrs


class PredictionMarketMappingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PredictionMarketMapping
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


# ═══════════════════════════════════════════════════════════════════════════
# Endpoint "ao vivo" de geração de mercados (ver views.GerarMercadosView)
# ═══════════════════════════════════════════════════════════════════════════

class TeamAggregatedStatsInputSerializer(serializers.Serializer):
    """
    Espelha `engine.TeamAggregatedStats` como entrada de API. Todos os
    campos são opcionais (default 0) para permitir simulações rápidas só
    com os campos que o cliente já tem à mão — o motor lida bem com zeros
    (vira "sem dado", tratado como neutro nas fórmulas, ver `engine.py`).
    """

    team_name = serializers.CharField()
    matches_played = serializers.IntegerField(min_value=0, default=0)
    goals_scored = serializers.FloatField(default=0)
    goals_conceded = serializers.FloatField(default=0)
    xg_total = serializers.FloatField(default=0)
    xga_total = serializers.FloatField(default=0)
    shots_total = serializers.FloatField(default=0)
    shots_on_target_total = serializers.FloatField(default=0)
    big_chances_total = serializers.FloatField(default=0)
    big_chances_scored_total = serializers.FloatField(default=0)
    big_saves_total = serializers.FloatField(default=0)
    gk_saves_total = serializers.FloatField(default=0)
    passes_total = serializers.FloatField(default=0)
    corners_for = serializers.FloatField(default=0)
    corners_against = serializers.FloatField(default=0)
    fouls_total = serializers.FloatField(default=0)
    yellow_cards_total = serializers.FloatField(default=0)
    clean_sheets = serializers.FloatField(default=0)
    first_half_goals_scored = serializers.FloatField(default=0)
    first_half_goals_conceded = serializers.FloatField(default=0)
    second_half_goals_scored = serializers.FloatField(default=0)
    second_half_goals_conceded = serializers.FloatField(default=0)
    possession_avg = serializers.FloatField(default=0)
    recent_form = serializers.ListField(child=serializers.ChoiceField(choices=["W", "D", "L"]), default=list)
    weighted_xg = serializers.FloatField(default=0)
    weighted_xga = serializers.FloatField(default=0)


class GerarMercadosEntradaSerializer(serializers.Serializer):
    home = TeamAggregatedStatsInputSerializer()
    away = TeamAggregatedStatsInputSerializer()
    home_context = TeamAggregatedStatsInputSerializer(help_text="Estatísticas SÓ dos jogos em casa do mandante (ver engine.calculate_team_strength).")
    away_context = TeamAggregatedStatsInputSerializer(help_text="Estatísticas SÓ dos jogos fora do visitante.")
    league_goals_per_game = serializers.FloatField(default=2.7)
    league_xg_per_game = serializers.FloatField(default=2.7)
    league_shots_per_game = serializers.FloatField(default=24.0)
