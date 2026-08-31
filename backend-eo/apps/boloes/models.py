"""
Models do app `boloes`: réplica da versão REDESENHADA do sistema de bolões
(a versão final do projeto original — a primeira versão, mais simples, com
1 mercado só e partidas digitadas à mão, foi substituída por esta antes de
qualquer bolão real existir, então já nasce aqui na forma final).

Ideia central: um bolão puxa partidas REAIS do catálogo (`apps.catalog.Match`),
gera odds para até 5 mercados por partida usando o motor de previsão
(`apps.predictions.engine`) e deixa os participantes apostarem fichas
VIRTUAIS (não dinheiro real) nesses mercados. Ao final, quem tem mais pontos
ganha prêmios em Tackle (moeda virtual da plataforma — ver `apps.billing`) e/
ou, opcionalmente, um prêmio informativo em dinheiro real organizado FORA da
plataforma (`money_prize_distribution` — a plataforma nunca intermedia esse
valor, só ajuda a calcular/exibir, mesmo espírito de um "bolão de escritório").
"""

import uuid

from django.db import models


class BolaoStatus(models.TextChoices):
    AGUARDANDO = "aguardando", "Aguardando início"
    ATIVO = "ativo", "Ativo"
    FINALIZADO = "finalizado", "Finalizado"
    PAUSADO = "pausado", "Pausado"


class Bolao(models.Model):
    """Um bolão — a "sala" onde os participantes apostam fichas nas partidas de uma temporada/competição."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to="boloes/", blank=True, null=True)
    competition = models.CharField(max_length=200, blank=True, null=True, help_text="Nome da competição, texto livre — só para exibição.")
    season = models.ForeignKey("catalog.Season", on_delete=models.SET_NULL, null=True, blank=True, related_name="boloes")

    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    status = models.CharField(max_length=10, choices=BolaoStatus.choices, default=BolaoStatus.AGUARDANDO)

    initial_fichas = models.PositiveIntegerField(default=1000, help_text="Saldo de fichas virtuais com que cada participante começa.")
    prize_config = models.JSONField(default=list, blank=True, help_text="Premiação em Tackle por posição final: lista de {position, tackle}. Só admin define.")

    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="boloes_criados",
        help_text="Dono do bolão quando criado por um usuário Premium (ver apps.billing.can_create_bolao). Nulo = criado pelo admin.",
    )
    entry_fee_brl = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Valor de entrada em R$, informativo — cobrado fora da plataforma.")
    money_prize_distribution = models.JSONField(default=list, blank=True, help_text="Distribuição percentual do prêmio em dinheiro real por posição: lista de {position, percent}. Só exibição.")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Bolão"
        verbose_name_plural = "Bolões"
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.name


class BolaoMatchStatus(models.TextChoices):
    AGUARDANDO = "aguardando", "Aguardando"
    ENCERRADO = "encerrado", "Encerrado"


class BolaoMatch(models.Model):
    """
    Uma partida REAL puxada para dentro de um bolão. `home_team`/`away_team`/
    `match_date` são cópias desnormalizadas do momento em que a partida foi
    puxada (a exibição do bolão nunca depende de um JOIN em `catalog.Match`
    continuar existindo).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bolao = models.ForeignKey(Bolao, on_delete=models.CASCADE, related_name="partidas")
    source_match = models.ForeignKey(
        "catalog.Match", on_delete=models.SET_NULL, null=True, blank=True, related_name="entradas_bolao",
        help_text="Partida real de origem. SET_NULL (não CASCADE): apagar a partida do catálogo não deve apagar o histórico de palpites já feitos no bolão.",
    )
    home_team = models.CharField(max_length=150)
    away_team = models.CharField(max_length=150)
    match_date = models.DateTimeField()
    status = models.CharField(max_length=10, choices=BolaoMatchStatus.choices, default=BolaoMatchStatus.AGUARDANDO)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Partida do Bolão"
        verbose_name_plural = "Partidas do Bolão"
        ordering = ["match_date"]
        constraints = [
            # Evita puxar a MESMA partida real pro mesmo bolão duas vezes;
            # não se aplica quando source_match é nulo (partida sem vínculo
            # estruturado, permitida existir mais de uma vez).
            models.UniqueConstraint(
                fields=["bolao", "source_match"],
                condition=models.Q(source_match__isnull=False),
                name="bolao_match_fonte_unica",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.home_team} x {self.away_team} ({self.bolao})"


class BolaoMatchOdds(models.Model):
    """
    Uma linha de odd (mercado + resultado) para uma `BolaoMatch`, gerada uma
    única vez pelo motor de previsão ao puxar a partida para o bolão (nunca
    editada à mão). Uma partida típica tem ~11 linhas: 1X2 (3) + Ambos
    Marcam (2) + Over/Under Total (2) + Escanteios (2) + Cartões (2).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bolao_match = models.ForeignKey(BolaoMatch, on_delete=models.CASCADE, related_name="odds")
    market_id_legado = models.CharField(max_length=100, db_column="market_id", help_text="ID do mercado no motor de previsão (ex.: '1x2', 'btts').")
    market_name = models.CharField(max_length=150)
    outcome_label = models.CharField(max_length=150)
    odds = models.DecimalField(max_digits=6, decimal_places=2)
    fair_probability = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Odd do Bolão"
        verbose_name_plural = "Odds do Bolão"
        constraints = [
            models.UniqueConstraint(fields=["bolao_match", "market_id_legado", "outcome_label"], name="bolao_match_odds_unica"),
            models.CheckConstraint(condition=models.Q(odds__gte=1.01), name="bolao_match_odds_minima"),
        ]

    def __str__(self) -> str:
        return f"{self.bolao_match}: {self.outcome_label} @ {self.odds}"


class BolaoPredictionStatus(models.TextChoices):
    PENDENTE = "pendente", "Pendente"
    GANHOU = "ganhou", "Ganhou"
    PERDEU = "perdeu", "Perdeu"
    ANULADA = "anulada", "Anulada"


class BolaoPrediction(models.Model):
    """
    Um palpite de um participante em UM mercado de uma `BolaoMatch`. Um
    usuário pode apostar em vários mercados da MESMA partida (até 5 —
    um por mercado disponível), mas só um palpite por (partida, mercado).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bolao = models.ForeignKey(Bolao, on_delete=models.CASCADE, related_name="palpites")
    match = models.ForeignKey(BolaoMatch, on_delete=models.CASCADE, related_name="palpites")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="palpites_bolao")

    market_id_legado = models.CharField(max_length=100, db_column="market_id")
    outcome_label = models.CharField(max_length=150)

    fichas_wager = models.PositiveIntegerField()
    odds_at_time = models.DecimalField(max_digits=6, decimal_places=2, help_text="Odd copiada de BolaoMatchOdds no momento do palpite — nunca informada pelo cliente.")

    status = models.CharField(max_length=10, choices=BolaoPredictionStatus.choices, default=BolaoPredictionStatus.PENDENTE)
    points_earned = models.IntegerField(blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Palpite do Bolão"
        verbose_name_plural = "Palpites do Bolão"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["match", "user", "market_id_legado"], name="bolao_prediction_unica"),
        ]
        indexes = [
            models.Index(fields=["match"]),
            models.Index(fields=["user"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self) -> str:
        return f"{self.user} → {self.outcome_label} ({self.match})"


class BolaoParticipant(models.Model):
    """Saldo de fichas e pontuação de UM usuário em UM bolão."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bolao = models.ForeignKey(Bolao, on_delete=models.CASCADE, related_name="participantes")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="participacoes_bolao")

    fichas_balance = models.PositiveIntegerField(default=0)
    total_points = models.IntegerField(default=0)
    total_correct = models.PositiveIntegerField(default=0)
    total_predictions = models.PositiveIntegerField(default=0)

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Participante do Bolão"
        verbose_name_plural = "Participantes do Bolão"
        ordering = ["-total_points"]
        constraints = [models.UniqueConstraint(fields=["bolao", "user"], name="bolao_participante_unico")]

    def __str__(self) -> str:
        return f"{self.user} em {self.bolao} ({self.total_points} pts)"
