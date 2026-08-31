from django.apps import AppConfig


class BillingConfig(AppConfig):
    """
    Configuração do app `billing`: planos e assinatura Premium, loja
    (produtos comprados com a moeda virtual Tackle ou com dinheiro real via
    Stripe) e a carteira Tackle de cada usuário. Dois fluxos de pagamento
    Stripe INDEPENDENTES vivem aqui (loja vs. assinatura), com segredos de
    webhook próprios cada um — decisão deliberada replicada do projeto
    original, ver `stripe_service.py`.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.billing"
    label = "billing"
    verbose_name = "Cobrança e Loja"

    def ready(self):
        from . import signals  # noqa: F401
