from rest_framework import serializers

from .models import AlertRule, AnalyticsQueryHistory, AnalyticsSavedQuery, ChecklistItem, MatchChecklistCompletion, MatchNote
from .dataset import GROUP_DIMENSIONS, METRIC_FIELDS_BY_KEY

# ═══════════════════════════════════════════════════════════════════════════
# Entrada dos endpoints CALCULADOS da Central de Análises (Construtor de
# Consultas, Comparador, Ferramentas Estatísticas) — não são ModelSerializer
# porque não gravam nada, só validam parâmetros de uma consulta. Mesmo
# padrão de `apps.calculators.CalculoValorEntradaSerializer`.
# ═══════════════════════════════════════════════════════════════════════════


def _validar_metric_key(value):
    if value not in METRIC_FIELDS_BY_KEY:
        raise serializers.ValidationError(f"Métrica desconhecida: {value!r}.")
    return value


class QueryBuilderEntradaSerializer(serializers.Serializer):
    """Entrada de `AnalyticsQueryView` — filtros (livres, ver `filters.extract_filters`) + métrica + agrupamento + tipo de visualização."""

    filters = serializers.DictField(required=False, default=dict)
    metric_key = serializers.CharField(validators=[_validar_metric_key])
    group_dimension = serializers.ChoiceField(choices=GROUP_DIMENSIONS, default="none")
    visualization = serializers.ChoiceField(choices=["bar", "histogram", "boxplot", "pivot"], default="bar")
    bins = serializers.IntegerField(required=False, default=10, min_value=2, max_value=50)
    pivot_row_dimension = serializers.ChoiceField(choices=GROUP_DIMENSIONS, required=False, default="competition")
    pivot_col_dimension = serializers.ChoiceField(choices=GROUP_DIMENSIONS, required=False, default="season")


class ScatterEntradaSerializer(serializers.Serializer):
    filters = serializers.DictField(required=False, default=dict)
    metric_x = serializers.CharField(validators=[_validar_metric_key])
    metric_y = serializers.CharField(validators=[_validar_metric_key])


class CompareAggregateEntradaSerializer(serializers.Serializer):
    filters = serializers.DictField(required=False, default=dict)
    dimension = serializers.ChoiceField(choices=["season", "competition", "referee"])
    entity_a = serializers.CharField()
    entity_b = serializers.CharField()
    metric_key = serializers.CharField(validators=[_validar_metric_key])


class CorrelationEntradaSerializer(serializers.Serializer):
    filters = serializers.DictField(required=False, default=dict)
    metric_x = serializers.CharField(validators=[_validar_metric_key])
    metric_y = serializers.CharField(validators=[_validar_metric_key])


class ConfidenceIntervalEntradaSerializer(serializers.Serializer):
    filters = serializers.DictField(required=False, default=dict)
    metric_key = serializers.CharField(validators=[_validar_metric_key])
    confidence = serializers.ChoiceField(choices=[0.9, 0.95, 0.99], default=0.95)
    method = serializers.ChoiceField(choices=["normal", "bootstrap"], default="normal")


class TTestEntradaSerializer(serializers.Serializer):
    metric_key = serializers.CharField(validators=[_validar_metric_key])
    filters_a = serializers.DictField(required=False, default=dict)
    filters_b = serializers.DictField(required=False, default=dict)


class ChiSquareEntradaSerializer(serializers.Serializer):
    observed = serializers.ListField(child=serializers.FloatField(), min_length=1)
    expected = serializers.ListField(child=serializers.FloatField(), required=False, allow_null=True)


class AnovaGrupoSerializer(serializers.Serializer):
    label = serializers.CharField()
    filters = serializers.DictField(required=False, default=dict)


class AnovaEntradaSerializer(serializers.Serializer):
    metric_key = serializers.CharField(validators=[_validar_metric_key])
    groups = AnovaGrupoSerializer(many=True)


class MonteCarloEntradaSerializer(serializers.Serializer):
    avg_home_goals = serializers.FloatField(min_value=0)
    avg_away_goals = serializers.FloatField(min_value=0)
    iterations = serializers.IntegerField(default=10000, min_value=100, max_value=50000)


class AnalyticsSavedQuerySerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalyticsSavedQuery
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at", "updated_at"]


class AnalyticsQueryHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalyticsQueryHistory
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at"]


class ChecklistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChecklistItem
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class MatchChecklistCompletionSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="checklist_item.label", read_only=True)

    class Meta:
        model = MatchChecklistCompletion
        fields = "__all__"
        read_only_fields = ["id"]


class AlertRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlertRule
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class MatchNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = MatchNote
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]
