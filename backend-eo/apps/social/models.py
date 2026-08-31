"""Models do app `social`: gamificação, reputação, feed, relações sociais, notificações e comentários."""

import uuid

from django.db import models


class ReputationCategory(models.TextChoices):
    """
    Faixas de reputação (0-100), da mais baixa para a mais alta. Os limiares
    exatos de cada faixa são configuráveis (ver
    `apps.accounts.models.DEFAULT_SITE_CONFIG`/`SiteConfig.config["reputation_thresholds"]`)
    — os valores aqui são só os rótulos/ordem, réplica do seed original.
    """

    BRONZE = "bronze", "Bronze"
    PRATA = "prata", "Prata"
    OURO = "ouro", "Ouro"
    PLATINA = "platina", "Platina"
    DIAMANTE = "diamante", "Diamante"
    MESTRE = "mestre", "Mestre"
    ELITE = "elite", "Elite"
    LENDARIO = "lendario", "Lendário"


class UserStats(models.Model):
    """
    Estatísticas agregadas de reputação/desempenho de UM usuário —
    recalculadas do zero a cada vez que um palpite público é resolvido (ver
    `services.recalculate_user_stats`), nunca editadas diretamente. Modelo
    1:1 com `User` (mesmo padrão de `accounts.Profile`).
    """

    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, primary_key=True, related_name="stats")

    xp = models.PositiveIntegerField(default=0)
    level = models.PositiveIntegerField(default=1)

    reputation = models.DecimalField(max_digits=5, decimal_places=1, default=0, help_text="Pontuação de reputação, 0 a 100 — ver services.recalculate_user_stats para a fórmula completa.")
    reputation_category = models.CharField(max_length=10, choices=ReputationCategory.choices, default=ReputationCategory.BRONZE)

    total_predictions = models.PositiveIntegerField(default=0)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    voids = models.PositiveIntegerField(default=0)
    profit_units = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    roi = models.DecimalField(max_digits=8, decimal_places=4, default=0, help_text="Retorno sobre o investimento: profit_units / total de unidades apostadas.")
    avg_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)

    current_streak = models.IntegerField(default=0, help_text="Positivo = sequência de acertos atual; negativo = sequência de erros atual.")
    best_streak = models.IntegerField(default=0)
    worst_streak = models.IntegerField(default=0)

    last_30d_win_rate = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)
    last_30d_roi = models.DecimalField(max_digits=8, decimal_places=4, blank=True, null=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Estatísticas do Usuário"
        verbose_name_plural = "Estatísticas dos Usuários"
        ordering = ["-reputation"]

    def __str__(self) -> str:
        return f"{self.user} — nível {self.level}, reputação {self.reputation}"


class XPEvent(models.Model):
    """Log de cada concessão de XP — auditoria de por que o XP de um usuário está no valor que está."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="eventos_xp")
    action = models.CharField(max_length=50, help_text="Ex.: 'prediction_placed', 'prediction_won', 'daily_login'.")
    xp_amount = models.IntegerField()
    reference_id = models.UUIDField(blank=True, null=True, help_text="ID do registro que originou este XP (ex.: o palpite), sem FK tipada — a origem varia por `action`.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Evento de XP"
        verbose_name_plural = "Eventos de XP"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.user}: {self.action} ({self.xp_amount:+d} XP)"


class Achievement(models.Model):
    """Uma conquista desbloqueável (ex.: 'Alcançou o nível 10')."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    icon = models.CharField(max_length=50, blank=True, null=True, help_text="Nome do ícone (ex.: de uma biblioteca de ícones do frontend).")
    tier = models.CharField(max_length=20, blank=True, null=True, help_text="Ex.: 'bronze', 'prata', 'ouro' — usado só para estilizar o badge.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Conquista"
        verbose_name_plural = "Conquistas"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class UserAchievement(models.Model):
    """Registro de QUANDO um usuário desbloqueou uma conquista."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="conquistas")
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, related_name="desbloqueios")
    unlocked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Conquista do Usuário"
        verbose_name_plural = "Conquistas dos Usuários"
        constraints = [models.UniqueConstraint(fields=["user", "achievement"], name="user_achievement_unico")]

    def __str__(self) -> str:
        return f"{self.user} → {self.achievement}"


class ActivityEvent(models.Model):
    """Item do feed de atividades de um usuário (ex.: 'subiu de nível', 'ganhou um palpite') — infraestrutura para a UI de feed social."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="eventos_atividade")
    type = models.CharField(max_length=50)
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Evento de Atividade"
        verbose_name_plural = "Eventos de Atividade"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.user}: {self.type}"


class RelationType(models.TextChoices):
    FOLLOWING = "following", "Seguindo"
    BLOCKED = "blocked", "Bloqueado"
    MUTED = "muted", "Silenciado"


class UserRelation(models.Model):
    """
    Relação direcionada entre dois usuários: `actor` segue/bloqueia/silencia
    `target`. Linhas `following` são públicas (contadores de seguidores);
    `blocked`/`muted` só o próprio `actor` enxerga (ver
    `views.UserRelationViewSet.get_queryset`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="relacoes_como_ator")
    target = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="relacoes_como_alvo")
    relation_type = models.CharField(max_length=10, choices=RelationType.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Relação entre Usuários"
        verbose_name_plural = "Relações entre Usuários"
        constraints = [
            models.UniqueConstraint(fields=["actor", "target", "relation_type"], name="user_relation_unica"),
            models.CheckConstraint(condition=~models.Q(actor=models.F("target")), name="user_relation_sem_auto_relacao"),
        ]

    def __str__(self) -> str:
        return f"{self.actor} {self.relation_type} {self.target}"


class Notification(models.Model):
    """Uma notificação para o usuário (ex.: 'Fulano começou a te seguir') — 100% privada, só o dono lê."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notificacoes")
    actor = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="notificacoes_geradas")
    type = models.CharField(max_length=50)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.user}: {self.type}"


class Comment(models.Model):
    """Um comentário em um artigo, com suporte a resposta aninhada (`parent`) e soft-delete."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    article = models.ForeignKey("content.Article", on_delete=models.CASCADE, related_name="comentarios")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="comentarios")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="respostas")

    body = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    #: Soft-delete: preenchido em vez de apagar a linha, para não quebrar a
    #: árvore de respostas de um comentário que tinha filhos.
    deleted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "Comentário"
        verbose_name_plural = "Comentários"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["article", "created_at"])]

    def clean(self):
        from django.core.exceptions import ValidationError

        if not (1 <= len(self.body or "") <= 2000):
            raise ValidationError({"body": "O comentário precisa ter entre 1 e 2000 caracteres."})

    def __str__(self) -> str:
        return f"{self.user} em {self.article}"
