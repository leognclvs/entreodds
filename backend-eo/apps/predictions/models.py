"""
Models do app `predictions`: configuração e histórico do motor de previsão
(a matemática do motor em si está em `engine.py`, não aqui).
"""

import uuid

from django.core.exceptions import ValidationError
from django.db import models


class HomeAdvantageMode(models.TextChoices):
    GLOBAL = "global", "Global (um único fator para todas as competições)"
    PER_COMPETITION = "per_competition", "Por competição"


class PredictionSettings(models.Model):
    """
    Configuração viva do motor de previsão — os 8 pesos (0-100) que
    `engine.normalize_weights` consome, mais os parâmetros globais do
    modelo. Pensada como singleton (normalmente só existe UMA linha "atual"
    — ver `carregar()`), mas sem forçar isso a nível de banco: o histórico
    de cada alteração salva fica em `ModelVersion`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    weight_xg = models.PositiveSmallIntegerField(default=30, help_text="Peso do xG (Expected Goals) ponderado por decaimento temporal. 0-100.")
    weight_goals = models.PositiveSmallIntegerField(default=25, help_text="Peso dos gols marcados por jogo (estatística bruta, sem xG). 0-100.")
    weight_recent_form = models.PositiveSmallIntegerField(default=15, help_text="Peso da forma recente (V/E/D nos últimos jogos). 0-100.")
    weight_home_advantage = models.PositiveSmallIntegerField(default=10, help_text="Peso do desempenho específico em casa/fora. 0-100.")
    weight_head_to_head = models.PositiveSmallIntegerField(default=10, help_text="Peso do histórico de confrontos diretos. 0-100.")
    weight_defense = models.PositiveSmallIntegerField(default=5, help_text="Peso da força defensiva. 0-100.")
    weight_possession = models.PositiveSmallIntegerField(default=3, help_text="Peso da posse de bola média. 0-100.")
    weight_shots = models.PositiveSmallIntegerField(default=2, help_text="Peso de finalizações por jogo. 0-100.")

    matches_count = models.PositiveSmallIntegerField(default=10, help_text="Quantas partidas recentes considerar ao agregar as estatísticas de um time.")
    decay_factor = models.DecimalField(max_digits=3, decimal_places=2, default=0.90, help_text="Fator de decaimento temporal (0-1): quanto menor, mais peso para os jogos MAIS recentes.")
    home_advantage_factor = models.DecimalField(max_digits=3, decimal_places=2, default=1.25, help_text="Multiplicador aplicado ao λ do mandante — ver engine.calculate_lambdas.")

    home_advantage_mode = models.CharField(max_length=15, choices=HomeAdvantageMode.choices, default=HomeAdvantageMode.GLOBAL)
    competition_home_advantages = models.JSONField(default=list, blank=True, help_text="Lista de overrides por competição, usada quando home_advantage_mode=per_competition. Formato: [{competition_id, factor}].")

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Configuração do Motor de Previsão"
        verbose_name_plural = "Configurações do Motor de Previsão"

    @classmethod
    def carregar(cls) -> "PredictionSettings":
        """Devolve a configuração atual, criando uma com os valores padrão se ainda não existir nenhuma."""
        atual = cls.objects.order_by("-updated_at").first()
        return atual or cls.objects.create()

    def __str__(self) -> str:
        return "Configuração do Motor de Previsão"


class ModelVersion(models.Model):
    """
    Snapshot IMUTÁVEL da configuração do motor a cada vez que é salva —
    permite comparar previsões feitas sob configurações diferentes ao longo
    do tempo (ex.: "a precisão melhorou depois que aumentamos o peso do
    xG?"). `version` é sequencial e nunca reaproveitado.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.PositiveIntegerField(unique=True)
    settings = models.JSONField(help_text="Cópia completa de PredictionSettings no momento deste snapshot.")
    label = models.CharField(max_length=200, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Versão do Modelo"
        verbose_name_plural = "Versões do Modelo"
        ordering = ["-version"]

    def __str__(self) -> str:
        return f"v{self.version}" + (f" — {self.label}" if self.label else "")


class PredictionLog(models.Model):
    """
    Registro de UMA previsão de mercado feita pelo motor, guardado para medir
    a precisão do modelo ao longo do tempo. `match_id`/`market_id` são texto
    livre (não FK) DE PROPÓSITO — réplica do original: o motor às vezes
    prevê partidas/mercados que ainda não têm registro estruturado no
    catálogo (ex.: uma simulação "e se" sobre um confronto hipotético), e
    esta tabela precisa aceitar isso sem exigir que tudo já exista como FK.

    Depois que a partida termina, `resolve()` preenche os campos de
    resolução e calcula o **Brier Score** — a métrica padrão para avaliar a
    qualidade de previsões probabilísticas:

        Brier Score = (probabilidade_prevista − resultado_real)²

    onde `resultado_real` é 1 se o evento aconteceu, 0 se não. Quanto MENOR
    o Brier Score, melhor a previsão (0 = perfeita). Prever 90% de chance
    para algo que realmente aconteceu dá um Brier Score baixo (0.01); prever
    90% para algo que NÃO aconteceu dá um Brier Score alto (0.81) — a métrica
    pune fortemente previsões confiantes e erradas, muito mais do que
    previsões cautelosas (perto de 50%) e erradas.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match_id = models.CharField(max_length=100, help_text="ID da partida (texto livre — nem sempre corresponde a um catalog.Match real).")
    home_team = models.CharField(max_length=150)
    away_team = models.CharField(max_length=150)
    competition = models.CharField(max_length=200, blank=True, null=True)
    season = models.ForeignKey("catalog.Season", on_delete=models.SET_NULL, null=True, blank=True, related_name="previsoes_logadas")

    predicted_at = models.DateTimeField(auto_now_add=True)
    market_id = models.CharField(max_length=100, help_text="ID do mercado no motor (ex.: '1x2', 'over-under-total').")
    outcome_label = models.CharField(max_length=150)
    predicted_prob = models.DecimalField(max_digits=6, decimal_places=4)

    model_version = models.PositiveIntegerField(blank=True, null=True, help_text="ModelVersion.version usado para gerar esta previsão.")
    odds_at_prediction = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    closing_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True, help_text="Odd de fechamento (perto do apito inicial) — usada para calcular CLV (Closing Line Value).")

    actual_outcome = models.BooleanField(blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    brier_score = models.DecimalField(max_digits=8, decimal_places=6, blank=True, null=True)

    class Meta:
        verbose_name = "Previsão Registrada"
        verbose_name_plural = "Previsões Registradas"
        ordering = ["-predicted_at"]
        constraints = [
            models.UniqueConstraint(fields=["match_id", "market_id", "outcome_label"], name="prediction_log_unico"),
        ]
        indexes = [
            models.Index(fields=["match_id"]),
            models.Index(fields=["market_id"]),
            models.Index(fields=["competition"]),
            models.Index(fields=["model_version"]),
        ]

    def resolve(self, actual_outcome: bool) -> None:
        """Marca a previsão como resolvida e calcula o Brier Score — ver docstring da classe."""
        from decimal import Decimal
        from django.utils import timezone

        self.actual_outcome = actual_outcome
        self.resolved_at = timezone.now()
        real = Decimal(1) if actual_outcome else Decimal(0)
        self.brier_score = (self.predicted_prob - real) ** 2
        self.save(update_fields=["actual_outcome", "resolved_at", "brier_score"])

    def __str__(self) -> str:
        return f"{self.home_team} x {self.away_team} — {self.outcome_label} ({self.predicted_prob})"


class CalibrationScopeLevel(models.TextChoices):
    LEAGUE = "league", "Liga (toda a competição)"
    SEASON = "season", "Temporada específica"


class CalibrationProfile(models.Model):
    """
    Um conjunto nomeado de pesos de erro para a Auto-Calibração (ferramenta
    admin que testa várias combinações de pesos do motor e escolhe a que
    minimiza o "erro" segundo esses pesos — ver docstring de
    `CalibrationObjectiveConfig` para o que cada peso de erro significa).
    Serve para o admin salvar/reaproveitar receitas ("perfil conservador",
    "perfil agressivo em xG") em vez de reconfigurar os 6 pesos toda vez.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    weight_brier = models.DecimalField(max_digits=6, decimal_places=3, default=1)
    weight_log_loss = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    weight_accuracy = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    weight_calibration_error = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    odds_weighting_exponent = models.DecimalField(max_digits=6, decimal_places=3, default=0, help_text="Dá mais peso a previsões sobre odds mais altas/baixas, elevando a odds a este expoente.")
    temporal_decay = models.DecimalField(max_digits=4, decimal_places=3, default=1, help_text="Decaimento temporal aplicado ao ponderar previsões antigas na calibração (1.0 = sem decaimento).")

    default_odds_min = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    default_odds_max = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    is_system_default = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Perfil de Calibração"
        verbose_name_plural = "Perfis de Calibração"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class CalibrationObjectiveConfig(models.Model):
    """
    Configuração ATIVA (singleton, mesmo padrão de `PredictionSettings`) de
    quanto cada métrica de erro pesa na hora de a Auto-Calibração comparar
    duas configurações candidatas do motor e escolher a "melhor":

    - `weight_brier`: peso do Brier Score médio (ver `PredictionLog.resolve`).
    - `weight_log_loss`: peso do log-loss (`-Σ[y·ln(p) + (1-y)·ln(1-p)]`) —
      pune erros confiantes ainda mais severamente que o Brier Score.
    - `weight_accuracy`: peso do % de previsões corretas.
    - `weight_calibration_error`: peso do quão bem calibradas as
      probabilidades são no agregado (ex.: entre as previsões de "70% de
      chance", cerca de 70% realmente deveriam acontecer).
    - `odds_weighting_exponent`: opcionalmente dá mais peso a acertar
      previsões sobre odds mais extremas.
    - `temporal_decay`: dá mais peso a previsões recentes que antigas.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    weight_brier = models.DecimalField(max_digits=6, decimal_places=3, default=1)
    weight_log_loss = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    weight_accuracy = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    weight_calibration_error = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    odds_weighting_exponent = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    temporal_decay = models.DecimalField(max_digits=4, decimal_places=3, default=1)

    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Configuração de Objetivo de Calibração"
        verbose_name_plural = "Configuração de Objetivo de Calibração"

    @classmethod
    def carregar(cls) -> "CalibrationObjectiveConfig":
        return cls.objects.first() or cls.objects.create()

    def __str__(self) -> str:
        return "Configuração de Objetivo de Calibração"


class CalibrationScopeConfig(models.Model):
    """
    Um ajuste de calibração aplicado a um ESCOPO específico — toda uma liga
    (`scope_level=league`) ou uma temporada específica dela
    (`scope_level=season`) — em vez de globalmente. Permite, por exemplo,
    dar mais peso à forma recente especificamente na Champions League (onde
    a intensidade do calendário muda o padrão de desempenho) sem afetar o
    modelo em nenhuma outra competição.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    scope_level = models.CharField(max_length=10, choices=CalibrationScopeLevel.choices)
    competition_name = models.CharField(max_length=200)
    season = models.ForeignKey("catalog.Season", on_delete=models.CASCADE, null=True, blank=True, related_name="ajustes_calibracao")
    market_id_legado = models.CharField(max_length=100, blank=True, null=True, db_column="market_id")

    weight_deltas = models.JSONField(default=dict, blank=True, help_text="Ajustes relativos aplicados aos 8 pesos do motor neste escopo (dict {campo: delta}).")
    decay_factor_override = models.DecimalField(max_digits=3, decimal_places=2, blank=True, null=True)
    home_advantage_override = models.DecimalField(max_digits=3, decimal_places=2, blank=True, null=True)
    odds_min = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    odds_max = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)

    profile = models.ForeignKey(CalibrationProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="ajustes_aplicados", help_text="Perfil usado para gerar este ajuste, só para rastreabilidade (não afeta o cálculo).")
    active = models.BooleanField(default=True)
    notes = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Ajuste de Calibração por Escopo"
        verbose_name_plural = "Ajustes de Calibração por Escopo"

    def clean(self):
        if self.scope_level == CalibrationScopeLevel.LEAGUE and self.season_id is not None:
            raise ValidationError("Escopo 'league' não deve ter season associada.")
        if self.scope_level == CalibrationScopeLevel.SEASON and self.season_id is None:
            raise ValidationError("Escopo 'season' exige uma season associada.")

    def __str__(self) -> str:
        return f"{self.competition_name} ({self.get_scope_level_display()})"


class OddsBandConfig(models.Model):
    """Faixa de odds usada para agrupar relatórios de calibração/precisão (ex.: "quão bem o modelo se sai em odds de 1.50-2.00?")."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    label = models.CharField(max_length=50)
    min_odds = models.DecimalField(max_digits=8, decimal_places=3)
    max_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True, help_text="Nulo = sem teto (última faixa, ex.: '5.00+').")
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Faixa de Odds"
        verbose_name_plural = "Faixas de Odds"
        ordering = ["sort_order"]

    def clean(self):
        if self.max_odds is not None and self.max_odds <= self.min_odds:
            raise ValidationError("max_odds precisa ser maior que min_odds.")

    def __str__(self) -> str:
        return self.label


class PredictionMarketMapping(models.Model):
    """
    De-para entre o vocabulário INTERNO do motor de previsão (`market_id`
    tipo '1x2', `outcome_label` tipo 'Vitória Flamengo') e o catálogo
    estruturado de mercados/seleções de odds reais (`apps.odds.Market`/
    `MarketSelection`, identificados por `market_key`/`selection_key` — uma
    chave textual estável, não o UUID, para uma fonte de odds externa
    futura também conseguir apontar para o mesmo vocabulário sem exigir uma
    migração nova).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    prediction_market_id_legado = models.CharField(max_length=100, db_column="prediction_market_id")
    prediction_outcome_key = models.CharField(max_length=150, help_text="Chave canonicalizada do outcome (ex.: 'home_win', 'over_2_5').")
    market_key = models.CharField(max_length=100)
    selection_key = models.CharField(max_length=100)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Mapeamento Previsão ↔ Mercado"
        verbose_name_plural = "Mapeamentos Previsão ↔ Mercado"
        constraints = [
            models.UniqueConstraint(fields=["prediction_market_id_legado", "prediction_outcome_key"], name="prediction_market_mapping_unico"),
        ]
        indexes = [models.Index(fields=["market_key", "selection_key"])]

    def __str__(self) -> str:
        return f"{self.prediction_market_id_legado}:{self.prediction_outcome_key} → {self.market_key}:{self.selection_key}"
