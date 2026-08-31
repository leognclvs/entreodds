from django.apps import AppConfig


class CalculatorsConfig(AppConfig):
    """
    Configuração do app `calculators`: as fórmulas de apostas de valor
    (`formulas.py`) e as ferramentas pessoais construídas sobre elas —
    diário de apostas, simulador de estratégia de banca, apostas simuladas
    e os palpites públicos que alimentam a reputação do usuário.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.calculators"
    label = "calculators"
    verbose_name = "Calculadoras"

    def ready(self):
        # Importa os `signals.py` só quando o Django termina de carregar
        # todos os apps — é o ponto certo (documentado pelo próprio Django)
        # para registrar os `@receiver`, evitando importar models antes de
        # todo o app registry estar pronto.
        from . import signals  # noqa: F401
