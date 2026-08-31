from django.apps import AppConfig


class OddsConfig(AppConfig):
    """
    Configuração do app `odds`: casas de apostas, catálogo de mercados/
    seleções, odds históricas por partida e as oportunidades de valor
    (apostas com EV positivo identificadas manualmente ou pelo motor de
    previsão — ver `apps.predictions`).
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.odds"
    label = "odds"
    verbose_name = "Odds e Mercados"
