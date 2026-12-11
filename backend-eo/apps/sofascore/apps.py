from django.apps import AppConfig


class SofascoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sofascore"
    verbose_name = "Sofascore"

    def ready(self):
        # Editar regras, configuração de formato ou ajustes de pontos invalida o cache rápido da previsão (ver season_forecast.fast_cache_key).
        from django.db.models.signals import post_delete, post_save
        from apps.catalog import models as c
        from .season_forecast import bump_rules_revision
        for model in (c.CompetitionRule, c.Competition, c.Season, c.StandingsAdjustment):
            post_save.connect(bump_rules_revision, sender=model, dispatch_uid=f"forecast-rules-{model.__name__}-save")
            post_delete.connect(bump_rules_revision, sender=model, dispatch_uid=f"forecast-rules-{model.__name__}-delete")
