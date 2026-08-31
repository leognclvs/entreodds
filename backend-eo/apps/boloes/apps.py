from django.apps import AppConfig


class BoloesConfig(AppConfig):
    """
    Configuração do app `boloes`: bolões (pools de apostas em fichas
    virtuais) sobre partidas REAIS do catálogo, com múltiplos mercados por
    partida (1X2, Ambos Marcam, Gols, Escanteios, Cartões), odds geradas
    pelo motor de previsão.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.boloes"
    label = "boloes"
    verbose_name = "Bolões"
