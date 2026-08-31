from django.apps import AppConfig


class CatalogConfig(AppConfig):
    """
    Configuração do app `catalog`: o catálogo esportivo — competições, times,
    jogadores, temporadas e partidas (com todas as estatísticas coletadas).
    É o app com mais tabelas do projeto original, e a base sobre a qual
    `apps.odds` e `apps.predictions` são construídos.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.catalog"
    label = "catalog"
    verbose_name = "Catálogo Esportivo"
