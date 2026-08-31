from django.apps import AppConfig


class GeoConfig(AppConfig):
    """Configuração do app `geo`: hierarquia geográfica administrativa da plataforma."""

    default_auto_field = "django.db.models.BigAutoField"
    # Caminho Python completo do app — precisa bater com a entrada em
    # INSTALLED_APPS ("apps.geo"), já que o app vive dentro do pacote `apps/`
    # em vez de na raiz do projeto (organização escolhida para não poluir a
    # raiz com uma pasta por app quando o projeto tem mais de dez deles).
    name = "apps.geo"
    label = "geo"
    verbose_name = "Geografia (Liga)"
