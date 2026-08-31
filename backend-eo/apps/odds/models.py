"""
Models do app `odds`.

Vocabulário usado neste app (importante para entender os models):

- **Mercado (`Market`)**: uma "pergunta" que se pode apostar sobre uma
  partida — ex.: "Quem vence?" (Match Winner), "Total de gols acima/abaixo
  de X?" (Over/Under). NÃO é específico de uma partida — é um tipo de
  aposta genérico, catalogado uma vez e reaproveitado em qualquer jogo.
- **Seleção (`MarketSelection`)**: uma das respostas possíveis para a
  pergunta do mercado — ex.: para o mercado "Match Winner", as seleções são
  "Casa"/"Empate"/"Fora". Para mercados "com linha" (Over/Under, Handicap),
  a linha numérica fica dentro do próprio texto da seleção (ex.: "Over
  2.5") — não existe uma coluna separada para o valor da linha, porque
  linhas diferentes viram catálogo de mercados diferentes (ver
  `Market.name` = "Over/Under 2.5" como um mercado à parte de "Over/Under
  1.5"). Essa é uma decisão deliberada do projeto original: manter o
  catálogo 100% editável pelo admin em runtime, sem precisar de uma
  migração de banco toda vez que aparece uma linha nova.
- **Odd (`MatchMarketOdds`)**: o VALOR NUMÉRICO oferecido por uma casa de
  apostas para uma seleção específica, numa partida específica — ligando
  tudo: qual partida, qual seleção, qual foi a odd de abertura/máxima/
  mínima/fechamento.
"""

import uuid

from django.db import models


class StatusAtivoInativo(models.TextChoices):
    ATIVO = "ativo", "Ativo"
    INATIVO = "inativo", "Inativo"


class Bookmaker(models.Model):
    """Uma casa de apostas (ex.: Bet365, Pinnacle) — lista editável pelo admin, usada em formulários de cadastro de odds."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=100, unique=True)
    logo = models.ImageField(upload_to="bookmakers/", blank=True, null=True)
    active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Casa de Apostas"
        verbose_name_plural = "Casas de Apostas"
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class Market(models.Model):
    """Um mercado de apostas do catálogo (ver docstring do módulo)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    #: Único ignorando maiúsculas/minúsculas — réplica do índice
    #: `markets_name_unique_idx ON markets (lower(name))` do original (que
    #: usava uma expressão de índice para tornar "Match Winner" e "match
    #: winner" o MESMO mercado). O Django não tem um jeito direto e
    #: portátil entre bancos de fazer unicidade "case-insensitive" só com
    #: `unique=True` (que é case-sensitive por padrão até no Postgres) —
    #: reforçamos isso em `clean()`/no serializer em vez de depender de um
    #: índice de expressão específico do Postgres, para continuar
    #: funcionando igual no SQLite.
    name = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=StatusAtivoInativo.choices, default=StatusAtivoInativo.ATIVO)
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Mercado"
        verbose_name_plural = "Mercados"
        ordering = ["sort_order", "name"]

    def clean(self):
        from django.core.exceptions import ValidationError

        existe = Market.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists()
        if existe:
            raise ValidationError({"name": "Já existe um mercado com este nome (a comparação ignora maiúsculas/minúsculas)."})

    def __str__(self) -> str:
        return self.name


class MarketSelection(models.Model):
    """Uma resposta possível dentro de um mercado (ver docstring do módulo)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    market = models.ForeignKey(Market, on_delete=models.CASCADE, related_name="selecoes")
    label = models.CharField(max_length=100, help_text="Ex.: 'Casa', 'Over 2.5'. Linhas numéricas ficam embutidas no texto.")
    status = models.CharField(max_length=10, choices=StatusAtivoInativo.choices, default=StatusAtivoInativo.ATIVO)
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Seleção de Mercado"
        verbose_name_plural = "Seleções de Mercado"
        ordering = ["market", "sort_order"]
        constraints = [
            models.UniqueConstraint(fields=["market", "label"], name="market_selection_label_unico_por_mercado"),
        ]

    def __str__(self) -> str:
        return f"{self.market.name}: {self.label}"


class MatchMarketOdds(models.Model):
    """
    Odd histórica de UMA seleção, para UMA partida, vinda de uma fonte
    externa (Oddspedia). Guarda quatro "fotografias" do valor da odd ao
    longo do tempo até o apito inicial — abertura, máxima, mínima e
    fechamento — que juntas mostram como o mercado se moveu (ex.: uma odd
    que abre em 2.10 e fecha em 1.85 indica que o mercado passou a achar
    aquele resultado mais provável conforme mais informação chegou:
    escalação confirmada, notícias, volume de apostas).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey("catalog.Match", on_delete=models.CASCADE, related_name="odds_historicas")
    selection = models.ForeignKey(MarketSelection, on_delete=models.PROTECT, related_name="odds_historicas")

    opening_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    highest_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    lowest_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    closing_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)

    source = models.CharField(max_length=50, default="oddspedia")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Odd Histórica de Mercado"
        verbose_name_plural = "Odds Históricas de Mercado"
        constraints = [
            models.UniqueConstraint(fields=["match", "selection"], name="match_market_odds_par_unico"),
            models.CheckConstraint(condition=models.Q(opening_odds__isnull=True) | models.Q(opening_odds__gte=1), name="opening_odds_gte_1"),
            models.CheckConstraint(condition=models.Q(highest_odds__isnull=True) | models.Q(highest_odds__gte=1), name="highest_odds_gte_1"),
            models.CheckConstraint(condition=models.Q(lowest_odds__isnull=True) | models.Q(lowest_odds__gte=1), name="lowest_odds_gte_1"),
            models.CheckConstraint(condition=models.Q(closing_odds__isnull=True) | models.Q(closing_odds__gte=1), name="closing_odds_gte_1"),
        ]

    def __str__(self) -> str:
        return f"{self.match} — {self.selection}"


class BettingOpportunityStatus(models.TextChoices):
    PENDING = "pending", "Pendente"
    ACTIVE = "active", "Ativa"
    WON = "won", "Ganha"
    LOST = "lost", "Perdida"
    VOID = "void", "Anulada"


class BettingOpportunity(models.Model):
    """
    Uma "oportunidade de valor" publicada — uma aposta que a análise (manual
    ou do motor de previsão) considera ter EV positivo. Os campos de texto
    (`home_team`, `away_team`, `competition`) são desnormalizados de
    propósito: uma oportunidade já resolvida (`won`/`lost`/`void`) continua
    exibível como histórico mesmo que a partida vinculada seja removida do
    catálogo (por isso `match` é `SET_NULL`, não `CASCADE`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey("catalog.Match", on_delete=models.SET_NULL, null=True, blank=True, related_name="oportunidades")
    market_id_legado = models.CharField(
        max_length=100, blank=True, null=True, db_column="market_id",
        help_text="Identificador de mercado em formato legado (texto livre), anterior ao catálogo estruturado de Market/MarketSelection.",
    )
    outcome_label = models.CharField(max_length=150, blank=True, null=True)
    bookmaker = models.CharField(max_length=100, blank=True, null=True, help_text="Nome da casa de apostas, texto livre (não FK para `Bookmaker`).")

    home_team = models.CharField(max_length=150, blank=True, default="")
    away_team = models.CharField(max_length=150, blank=True, default="")
    competition = models.CharField(max_length=200, blank=True, default="")
    match_date = models.DateTimeField(blank=True, null=True)

    bet_label = models.CharField(max_length=200, blank=True, default="", help_text="Descrição da aposta, ex.: 'Flamengo vence'.")

    odds = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    implied_probability = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Probabilidade implícita pela odd, em % (inclui a margem da casa).")
    estimated_probability = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Probabilidade estimada pela análise/modelo, em %.")
    ev = models.DecimalField(max_digits=6, decimal_places=2, default=0, help_text="Valor esperado — ver apps.calculators.formulas.calculate_ev.")
    bankroll_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="% da banca sugerida para esta aposta.")

    status = models.CharField(max_length=10, choices=BettingOpportunityStatus.choices, default=BettingOpportunityStatus.PENDING)
    analysis_text = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Oportunidade de Aposta"
        verbose_name_plural = "Oportunidades de Aposta"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.bet_label} @ {self.odds}"
