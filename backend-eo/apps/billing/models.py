"""Models do app `billing`: planos/assinatura, loja e a moeda virtual Tackle."""

import uuid

from django.db import models


# ═══════════════════════════════════════════════════════════════════════════
# Planos e assinatura Premium
# ═══════════════════════════════════════════════════════════════════════════

class Plan(models.Model):
    """
    Um plano de assinatura (ex.: Gratuito, Premium). O que cada plano
    DESBLOQUEIA não é hardcoded no código em lugar nenhum — vive inteiro em
    `PlanFeature`, para lançar um recurso novo (ou mudar quem tem acesso a
    um recurso existente) ser só uma linha de dados, nunca um deploy.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=50, unique=True)
    price_cents = models.PositiveIntegerField(default=0, help_text="Preço em centavos (R$19,90 = 1990). Evita erros de arredondamento de ponto flutuante em dinheiro.")
    stripe_price_id = models.CharField(max_length=100, blank=True, null=True)
    active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Plano"
        verbose_name_plural = "Planos"
        ordering = ["sort_order"]

    def __str__(self) -> str:
        return self.name


class PlanFeature(models.Model):
    """
    Um recurso liberado (ou não) para um plano. `feature_key` é texto livre
    de propósito (não um enum fixo) — permite lançar um recurso novo sem
    migração de schema, só inserindo uma linha nova. `limit_value=None`
    significa "ilimitado"; um número define um teto (ex.: "10 entradas no
    diário de apostas" no plano Gratuito).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="features")
    feature_key = models.CharField(max_length=100)
    enabled = models.BooleanField(default=True)
    limit_value = models.PositiveIntegerField(blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True, help_text="Configuração extra específica do recurso (ex.: quais métodos de stake o simulador libera).")

    class Meta:
        verbose_name = "Recurso do Plano"
        verbose_name_plural = "Recursos dos Planos"
        constraints = [models.UniqueConstraint(fields=["plan", "feature_key"], name="plan_feature_unica")]

    def __str__(self) -> str:
        return f"{self.plan.slug}: {self.feature_key}"


class SubscriptionStatus(models.TextChoices):
    ACTIVE = "active", "Ativa"
    CANCELED = "canceled", "Cancelada"
    EXPIRED = "expired", "Expirada"
    TRIAL = "trial", "Período de teste"


class Subscription(models.Model):
    """
    Assinatura de um usuário a um plano. A AUSÊNCIA de uma linha
    ativa/trial para um usuário significa "plano Gratuito implícito" — não
    é preciso popular uma linha "free" no cadastro (mesma convenção do
    projeto original, ver `services.is_user_premium`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="assinaturas")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="assinaturas")

    status = models.CharField(max_length=10, choices=SubscriptionStatus.choices, default=SubscriptionStatus.ACTIVE)
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(blank=True, null=True)
    renewal_at = models.DateTimeField(blank=True, null=True)
    cancel_at_period_end = models.BooleanField(default=False, help_text="Usuário pediu cancelamento, mas continua com acesso até expires_at.")

    stripe_customer_id = models.CharField(max_length=100, blank=True, null=True)
    stripe_subscription_id = models.CharField(max_length=100, blank=True, null=True, unique=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Assinatura"
        verbose_name_plural = "Assinaturas"
        ordering = ["-created_at"]
        constraints = [
            # No máximo UMA assinatura ativa/trial por usuário — índice único
            # PARCIAL (só considera linhas nesses dois status; um usuário
            # pode ter várias assinaturas `canceled`/`expired` no histórico).
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL]),
                name="subscription_uma_ativa_por_usuario",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} — {self.plan.slug} ({self.status})"


# ═══════════════════════════════════════════════════════════════════════════
# Loja
# ═══════════════════════════════════════════════════════════════════════════

class StoreProductCategory(models.TextChoices):
    DIGITAL = "digital", "Digital (download)"
    ACESSO = "acesso", "Acesso (bolão ou Premium)"
    ESPECIAL = "especial", "Especial (combina os dois)"


class StoreProductStatus(models.TextChoices):
    ATIVO = "ativo", "Ativo"
    INATIVO = "inativo", "Inativo"


class AccessGrantType(models.TextChoices):
    BOLAO = "bolao", "Acesso a um bolão específico"
    PREMIUM = "premium", "Dias de Premium"


class StoreProduct(models.Model):
    """
    Um produto da loja. Pode ser comprado com Tackle (`tackle_price`) e/ou
    com dinheiro real via Stripe (`real_price`/`stripe_price_id`) — os dois
    métodos de pagamento coexistem por produto, não são planos separados.

    `access_grant_type` faz o produto CONCEDER automaticamente um benefício
    ao ser comprado (em vez de só ser um item "de exibição"): `bolao`
    inscreve o comprador num bolão específico (`access_grant_bolao`);
    `premium` estende a assinatura Premium do comprador por N dias
    (`access_grant_premium_days`) — ver `services.grant_store_product_access`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to="store/", blank=True, null=True)
    category = models.CharField(max_length=10, choices=StoreProductCategory.choices, default=StoreProductCategory.DIGITAL)

    tackle_price = models.PositiveIntegerField(blank=True, null=True, help_text="Preço em Tackle. Nulo = não compra com Tackle, só com dinheiro real.")
    real_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Preço em R$. Nulo = não compra com dinheiro real, só com Tackle.")
    stock = models.IntegerField(default=-1, help_text="Estoque restante. -1 = ilimitado.")
    status = models.CharField(max_length=10, choices=StoreProductStatus.choices, default=StoreProductStatus.ATIVO)

    download_url = models.URLField(blank=True, null=True, help_text="Liberado ao comprador após a compra (categoria 'digital'/'especial').")
    access_grant_type = models.CharField(max_length=10, choices=AccessGrantType.choices, blank=True, null=True)
    access_grant_bolao = models.ForeignKey("boloes.Bolao", on_delete=models.SET_NULL, blank=True, null=True, related_name="produtos_de_acesso")
    access_grant_premium_days = models.PositiveIntegerField(blank=True, null=True)

    stripe_price_id = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Produto da Loja"
        verbose_name_plural = "Produtos da Loja"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class StoreOrderStatus(models.TextChoices):
    COMPLETO = "completo", "Completo"
    CANCELADO = "cancelado", "Cancelado"


class StoreOrder(models.Model):
    """Um pedido da loja. `product_name`/`tackle_spent` são "congelados" no momento da compra — mudar o preço do produto depois não altera pedidos já feitos."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="pedidos_loja")
    product = models.ForeignKey(StoreProduct, on_delete=models.SET_NULL, null=True, blank=True, related_name="pedidos")
    product_name = models.CharField(max_length=200)
    tackle_spent = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=10, choices=StoreOrderStatus.choices, default=StoreOrderStatus.COMPLETO)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Pedido da Loja"
        verbose_name_plural = "Pedidos da Loja"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user} — {self.product_name}"


# ═══════════════════════════════════════════════════════════════════════════
# Moeda virtual "Tackle"
# ═══════════════════════════════════════════════════════════════════════════

class TackleTransactionType(models.TextChoices):
    ADMIN_GRANT = "admin_grant", "Concessão manual (admin)"
    ADMIN_REMOVE = "admin_remove", "Remoção manual (admin)"
    BOLAO_PRIZE = "bolao_prize", "Prêmio de bolão"
    RANKING_REWARD = "ranking_reward", "Recompensa de ranking"
    STORE_PURCHASE = "store_purchase", "Compra na loja"
    REFUND = "refund", "Estorno"
    LIGA_RECOMPENSA = "liga_recompensa", "Recompensa da Liga"


class UserTackle(models.Model):
    """
    Saldo de Tackle (moeda virtual da plataforma) de um usuário. NUNCA
    editado diretamente por uma view "genérica" de update — todo movimento
    de saldo passa por `services.py` (que grava o saldo aqui E a linha de
    auditoria em `TackleTransaction` na MESMA transação de banco), para o
    saldo nunca poder divergir da soma do ledger.
    """

    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, primary_key=True, related_name="carteira_tackle")
    balance = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Carteira Tackle"
        verbose_name_plural = "Carteiras Tackle"

    def __str__(self) -> str:
        return f"{self.user}: {self.balance} Tackle"


class TackleTransaction(models.Model):
    """Uma linha do extrato (ledger) de Tackle — toda entrada/saída de saldo fica registrada aqui, nunca só refletida no saldo."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="transacoes_tackle")
    amount = models.IntegerField(help_text="Positivo = crédito, negativo = débito.")
    balance_after = models.PositiveIntegerField(help_text="Saldo resultante após esta transação (facilita auditoria sem precisar somar o histórico inteiro).")
    type = models.CharField(max_length=20, choices=TackleTransactionType.choices)
    description = models.CharField(max_length=250, blank=True, null=True)
    reference_id = models.UUIDField(blank=True, null=True, help_text="ID do registro relacionado (pedido, bolão...), sem FK tipada — a origem varia por `type`.")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Transação de Tackle"
        verbose_name_plural = "Transações de Tackle"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.user}: {self.amount:+d} ({self.type})"
