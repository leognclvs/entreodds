"""Models do app `analytics`: ferramentas internas de análise, checklist pré-aposta, alertas e notas de partida."""

import uuid

from django.db import models


class QueryVisibility(models.TextChoices):
    ADMIN = "admin", "Só admins"
    PUBLIC = "public", "Pública"


class QueryVisualization(models.TextChoices):
    BAR = "bar", "Barras"
    LINE = "line", "Linha"
    TABLE = "table", "Tabela"
    PIE = "pie", "Pizza"


class AnalyticsSavedQuery(models.Model):
    """
    Uma consulta salva da "Central de Análises" admin: um conjunto de
    filtros + métrica + agrupamento + tipo de visualização, nomeado para
    ser reaberto depois sem reconfigurar tudo de novo. `filters` é livre
    (JSON) porque o conjunto de filtros disponíveis varia conforme novas
    dimensões de análise são adicionadas ao painel, sem exigir migração de
    banco a cada uma.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    filters = models.JSONField(default=dict, blank=True)
    metric_key = models.CharField(max_length=100, help_text="Qual métrica está sendo medida (ex.: 'roi', 'taxa_acerto').")
    group_dimension = models.CharField(max_length=50, default="none", help_text="Dimensão de agrupamento (ex.: 'competicao', 'mes') — 'none' = sem agrupamento.")
    visualization = models.CharField(max_length=10, choices=QueryVisualization.choices, default=QueryVisualization.BAR)
    is_favorite = models.BooleanField(default=False)
    visibility = models.CharField(max_length=10, choices=QueryVisibility.choices, default=QueryVisibility.ADMIN)
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="consultas_salvas")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Consulta Salva"
        verbose_name_plural = "Consultas Salvas"
        ordering = ["-is_favorite", "name"]

    def __str__(self) -> str:
        return self.name


class AnalyticsQueryHistory(models.Model):
    """Log de toda consulta EXECUTADA (não só as salvas) na Central de Análises — auditoria de uso e base para "consultas recentes"."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    filters = models.JSONField(default=dict, blank=True)
    metric_key = models.CharField(max_length=100)
    group_dimension = models.CharField(max_length=50, default="none")
    visualization = models.CharField(max_length=10, choices=QueryVisualization.choices, default=QueryVisualization.BAR)
    result_count = models.PositiveIntegerField(default=0, help_text="Quantas linhas de resultado esta consulta devolveu.")

    saved_query = models.ForeignKey(AnalyticsSavedQuery, on_delete=models.SET_NULL, null=True, blank=True, related_name="execucoes")
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="historico_consultas")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Histórico de Consulta"
        verbose_name_plural = "Histórico de Consultas"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.metric_key} ({self.created_at:%Y-%m-%d %H:%M})"


class ChecklistItem(models.Model):
    """Um item reutilizável do checklist pré-aposta (ex.: 'Conferi a escalação confirmada?') — o catálogo de perguntas, não as respostas por partida (isso é `MatchChecklistCompletion`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    label = models.CharField(max_length=250)
    sort_order = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Item de Checklist"
        verbose_name_plural = "Itens de Checklist"
        ordering = ["sort_order"]

    def __str__(self) -> str:
        return self.label


class MatchChecklistCompletion(models.Model):
    """Se um item do checklist foi marcado como concluído para UMA partida específica."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey("catalog.Match", on_delete=models.CASCADE, related_name="checklist")
    checklist_item = models.ForeignKey(ChecklistItem, on_delete=models.CASCADE, related_name="conclusoes")
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "Conclusão de Checklist"
        verbose_name_plural = "Conclusões de Checklist"
        constraints = [models.UniqueConstraint(fields=["match", "checklist_item"], name="match_checklist_completion_unica")]

    def __str__(self) -> str:
        return f"{self.match} — {self.checklist_item.label}"


class AlertRule(models.Model):
    """Uma regra de alerta configurável (ex.: 'avisar quando o ROI mensal cair abaixo de X%') — `rule_key` identifica QUAL alerta é (o catálogo de tipos de alerta é definido pela aplicação, não pelo banco), `threshold` é o limiar configurável pelo admin."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    rule_key = models.SlugField(max_length=100, unique=True)
    label = models.CharField(max_length=200)
    threshold = models.DecimalField(max_digits=10, decimal_places=4, blank=True, null=True)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Regra de Alerta"
        verbose_name_plural = "Regras de Alerta"
        ordering = ["label"]

    def __str__(self) -> str:
        return self.label


class MatchNote(models.Model):
    """Uma anotação livre (texto, link ou arquivo anexado) sobre uma partida — bloco de notas do admin, sem estrutura fixa."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey("catalog.Match", on_delete=models.CASCADE, related_name="notas")
    body = models.TextField(blank=True, null=True)
    link_url = models.URLField(blank=True, null=True)
    file = models.FileField(upload_to="match_notes/", blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Nota de Partida"
        verbose_name_plural = "Notas de Partida"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Nota em {self.match}"
