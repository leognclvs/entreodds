from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    """
    Configuração do app `analytics`: a "Central de Análises" administrativa
    (consultas salvas + histórico), o checklist pré-aposta reutilizável por
    partida, alertas configuráveis e notas livres por partida.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.analytics"
    label = "analytics"
    verbose_name = "Análises Internas"
