from django.apps import AppConfig


class ContentConfig(AppConfig):
    """Configuração do app `content`: editorial do site (autores e artigos)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.content"
    label = "content"
    verbose_name = "Conteúdo Editorial"
