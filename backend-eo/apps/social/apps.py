from django.apps import AppConfig


class SocialConfig(AppConfig):
    """
    Configuração do app `social`: gamificação (XP/nível/conquistas),
    reputação, feed de atividades, seguir/bloquear usuários, notificações e
    comentários em artigos.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.social"
    label = "social"
    verbose_name = "Social e Gamificação"

    def ready(self):
        # Registra os receivers que reagem aos sinais de `apps.calculators`
        # (palpite público criado/resolvido) — ver docstring de `signals.py`
        # e `apps.calculators.signals` para o porquê deste desacoplamento.
        from . import signals  # noqa: F401
