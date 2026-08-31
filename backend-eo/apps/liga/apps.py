from django.apps import AppConfig


class LigaConfig(AppConfig):
    """
    Configuração do app `liga`: o sistema de "Liga" geográfica — usuários
    competem dentro do próprio bairro (a `apps.accounts.Profile.geo_bairro`,
    definida uma única vez) e sobem de divisão (bairro → cidade → regional →
    estadual → nacional) conforme acertam palpites públicos, em temporadas
    de duração configurável, com promoção/rebaixamento entre grupos ao
    final de cada temporada.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.liga"
    label = "liga"
    verbose_name = "Liga Geográfica"

    def ready(self):
        from . import signals  # noqa: F401
