from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """
    Configuração do app `accounts`: usuário customizado, perfil público,
    convites de cadastro fechado e configuração global do site.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Contas"
