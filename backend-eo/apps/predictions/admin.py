from django.contrib import admin
from unfold.admin import ModelAdmin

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


@admin.register(PredictionSettings)
class PredictionSettingsAdmin(ModelAdmin):
    list_display = ["id", "weight_xg", "weight_goals", "decay_factor", "home_advantage_factor", "updated_at"]


@admin.register(ModelVersion)
class ModelVersionAdmin(ModelAdmin):
    list_display = ["version", "label", "created_at"]


@admin.register(PredictionLog)
class PredictionLogAdmin(ModelAdmin):
    list_display = ["home_team", "away_team", "market_id", "outcome_label", "predicted_prob", "actual_outcome", "brier_score"]
    list_filter = ["market_id"]
    search_fields = ["home_team", "away_team", "match_id"]


@admin.register(CalibrationProfile)
class CalibrationProfileAdmin(ModelAdmin):
    list_display = ["name", "is_system_default"]


@admin.register(CalibrationObjectiveConfig)
class CalibrationObjectiveConfigAdmin(ModelAdmin):
    list_display = ["weight_brier", "weight_log_loss", "weight_accuracy", "weight_calibration_error"]


@admin.register(CalibrationScopeConfig)
class CalibrationScopeConfigAdmin(ModelAdmin):
    list_display = ["competition_name", "scope_level", "season", "active"]
    list_filter = ["scope_level", "active"]


@admin.register(OddsBandConfig)
class OddsBandConfigAdmin(ModelAdmin):
    list_display = ["label", "min_odds", "max_odds", "sort_order"]


@admin.register(PredictionMarketMapping)
class PredictionMarketMappingAdmin(ModelAdmin):
    list_display = ["prediction_market_id_legado", "prediction_outcome_key", "market_key", "selection_key", "active"]
    list_filter = ["active"]
