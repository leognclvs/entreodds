"""Models do app `calculators`: diário de apostas, simulador de estratégia, apostas simuladas e palpites públicos."""

import uuid

from django.db import models


class ResultadoAposta(models.TextChoices):
    """Status comum a apostas reais/simuladas em todo o app."""

    PENDENTE = "pendente", "Pendente"
    GANHOU = "ganhou", "Ganhou"
    PERDEU = "perdeu", "Perdeu"
    ANULADA = "anulada", "Anulada"


class BetJournalEntry(models.Model):
    """
    Uma entrada do diário de apostas PESSOAL do usuário — apostas reais que
    ele fez (fora da plataforma, em qualquer casa de apostas), registradas
    aqui só para acompanhamento próprio. Totalmente privado: só o dono e a
    staff enxergam (ver `views.BetJournalEntryViewSet`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="diario_apostas")

    event_description = models.CharField(max_length=250, help_text="Descrição livre do evento (ex.: 'Flamengo x Palmeiras').")
    market = models.CharField(max_length=150, blank=True, null=True)
    odds = models.DecimalField(max_digits=8, decimal_places=3)
    stake = models.DecimalField(max_digits=10, decimal_places=2)
    result = models.CharField(max_length=10, choices=ResultadoAposta.choices, default=ResultadoAposta.PENDENTE)
    profit = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    match = models.ForeignKey("catalog.Match", on_delete=models.SET_NULL, null=True, blank=True, related_name="entradas_diario")
    notes = models.TextField(blank=True, null=True)

    placed_at = models.DateTimeField(help_text="Quando a aposta foi feita de fato (pode ser retroativo).")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Entrada do Diário de Apostas"
        verbose_name_plural = "Entradas do Diário de Apostas"
        ordering = ["-placed_at"]
        indexes = [models.Index(fields=["user", "-placed_at"])]

    def __str__(self) -> str:
        return f"{self.event_description} ({self.get_result_display()})"


class StrategyMethod(models.TextChoices):
    FIXED = "fixed", "Stake fixa"
    PERCENTAGE = "percentage", "Percentual da banca"
    KELLY = "kelly", "Critério de Kelly"
    MARTINGALE = "martingale", "Martingale"


class StrategySource(models.TextChoices):
    REAL_MATCHES = "real_matches", "Partidas reais do catálogo"
    WIN_PROBABILITY = "win_probability", "Probabilidade de vitória informada"


class StrategySimulation(models.Model):
    """
    Um "e se": simula como uma estratégia de gestão de banca (`method`) teria
    se saído ao longo de várias apostas (`num_bets`), a partir de partidas
    reais já finalizadas OU de uma probabilidade de vitória fixa informada
    manualmente. O RESULTADO da simulação (`result_summary`) é calculado
    fora do banco (numa view/serviço, iterando aposta a aposta) e só
    guardado aqui — este model é o registro do experimento, não o motor de
    cálculo em si.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="simulacoes_estrategia")

    name = models.CharField(max_length=150, default="Simulação")
    method = models.CharField(max_length=12, choices=StrategyMethod.choices)
    initial_bankroll = models.DecimalField(max_digits=12, decimal_places=2)
    stake_value = models.DecimalField(max_digits=10, decimal_places=2, help_text="Valor da stake — interpretado conforme `method` (valor fixo, % da banca, etc.).")
    min_odds = models.DecimalField(max_digits=6, decimal_places=2, default=1.01)
    num_bets = models.PositiveIntegerField()

    source = models.CharField(max_length=20, choices=StrategySource.choices, default=StrategySource.REAL_MATCHES)
    win_probability = models.DecimalField(max_digits=5, decimal_places=4, blank=True, null=True, help_text="Usado só quando source=win_probability.")
    competition = models.CharField(max_length=200, blank=True, null=True)

    result_summary = models.JSONField(help_text="Resultado agregado da simulação (evolução da banca, ROI, maior sequência de perdas, etc.).")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Simulação de Estratégia"
        verbose_name_plural = "Simulações de Estratégia"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_method_display()})"


class SimulatedBetType(models.TextChoices):
    SIMPLES = "simples", "Simples"
    MULTIPLA = "multipla", "Múltipla"
    SISTEMA = "sistema", "Sistema"


class SimulatedBetStakeType(models.TextChoices):
    UNIDADES = "unidades", "Unidades fixas"
    PERCENTUAL_BANCA = "percentual_banca", "Percentual da banca"
    KELLY = "kelly", "Kelly integral"
    KELLY_MEIO = "kelly_meio", "Meio Kelly"
    KELLY_QUARTO = "kelly_quarto", "Quarto de Kelly"


class SimulatedBet(models.Model):
    """
    Ferramenta interna (admin) de "Central de Inteligência": aposta
    hipotética montada sobre partidas JÁ FINALIZADAS, para estudar EV/Kelly/
    retorno antes de apostar de verdade. Não é um recurso do usuário comum —
    ver `apps.core.permissions.IsAuthenticatedReadStaffWrite` (qualquer
    logado lê, só staff cria/edita).

    Suporta três formatos, todos guardados neste mesmo model (diferenciados
    por `bet_type`):
    - `simples`: uma perna só.
    - `multipla`: várias pernas, TODAS precisam ganhar.
    - `sistema`: escolhe N seleções, mas só K delas precisam bater —
      internamente isso é tratado como C(N,K) combinações independentes
      (uma combinação = uma múltipla de K pernas), com a stake total
      dividida igualmente entre as combinações. `system_k`/
      `system_combinations` só são preenchidos quando `bet_type=sistema`
      (reforçado em `clean()`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bet_type = models.CharField(max_length=10, choices=SimulatedBetType.choices)
    stake_type = models.CharField(max_length=20, choices=SimulatedBetStakeType.choices)
    stake = models.DecimalField(max_digits=10, decimal_places=2)
    bankroll_at_creation = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    combined_odds = models.DecimalField(max_digits=10, decimal_places=3, help_text="Produto das odds de todas as pernas (para múltipla/sistema).")
    combined_probability = models.DecimalField(max_digits=6, decimal_places=4, blank=True, null=True)
    potential_return = models.DecimalField(max_digits=12, decimal_places=2)
    result = models.CharField(max_length=10, choices=ResultadoAposta.choices, default=ResultadoAposta.PENDENTE)
    profit = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    label = models.CharField(max_length=200, blank=True, null=True)

    system_k = models.PositiveSmallIntegerField(blank=True, null=True, help_text="Quantas das N seleções precisam bater (só para bet_type=sistema).")
    system_combinations = models.PositiveIntegerField(blank=True, null=True, help_text="C(N, K) — número de combinações geradas (só para bet_type=sistema).")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Aposta Simulada"
        verbose_name_plural = "Apostas Simuladas"
        ordering = ["-created_at"]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.bet_type == SimulatedBetType.SISTEMA:
            if self.system_k is None or self.system_combinations is None:
                raise ValidationError("Apostas do tipo 'sistema' exigem system_k e system_combinations.")

    def __str__(self) -> str:
        return self.label or f"{self.get_bet_type_display()} @ {self.combined_odds}"


class SimulatedBetLeg(models.Model):
    """
    Uma "perna" (seleção individual) de uma `SimulatedBet`. Aponta para uma
    partida real e uma seleção do catálogo de mercados (`apps.odds`) — uma
    múltipla combina várias pernas, cada uma podendo ser de uma partida
    diferente.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    bet = models.ForeignKey(SimulatedBet, on_delete=models.CASCADE, related_name="pernas")
    match = models.ForeignKey("catalog.Match", on_delete=models.CASCADE, related_name="pernas_simuladas")
    selection = models.ForeignKey("odds.MarketSelection", on_delete=models.PROTECT, related_name="pernas_simuladas")

    odds_used = models.DecimalField(max_digits=8, decimal_places=3)
    model_probability = models.DecimalField(max_digits=6, decimal_places=4, blank=True, null=True)
    won = models.BooleanField(blank=True, null=True, help_text="Nulo enquanto pendente; True/False após a partida ser resolvida.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Perna de Aposta Simulada"
        verbose_name_plural = "Pernas de Apostas Simuladas"
        ordering = ["bet", "sort_order"]

    def __str__(self) -> str:
        return f"{self.match} — {self.selection}"


class PublicPrediction(models.Model):
    """
    Um palpite PÚBLICO de verdade (não simulado) do usuário sobre uma
    partida real — a base do sistema de reputação/ranking (ver
    `apps.social.UserStats`) e da Liga geográfica (ver `apps.liga`).
    Diferente de `BetJournalEntry` (privado) e `SimulatedBet` (ferramenta
    admin), este é o "eu acho que vai ser assim" público que outros usuários
    veem no feed/perfil.

    A partida vem da aba Previsões da tela de Estatísticas (SportMonks —
    ver `apps.sportmonks`), NÃO de `apps.catalog.Match` (aposentado): por
    isso `sm_fixture_id` é texto livre, não FK — a exibição nunca depende de
    JOIN nenhum (mesmo espírito de `apps.boloes.BolaoMatch`), os dados da
    partida (times/data/competição) são copiados pra cá no momento do
    palpite e não mudam depois.

    Regras de negócio (replicadas em `services.place_public_prediction`):
    odd mínima 1.01, stake_units entre 1 e 10, só antes do jogo começar
    (`match_date` no futuro), e um usuário não pode dar dois palpites para a
    MESMA seleção da mesma partida (`unique_together`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="palpites")

    sm_fixture_id = models.CharField(max_length=40, help_text="ID da partida na SportMonks (apps.sportmonks) — não é FK.")
    home_team_name = models.CharField(max_length=150)
    away_team_name = models.CharField(max_length=150)
    match_date = models.DateTimeField(help_text="Horário do jogo (UTC) no momento do palpite — usado pra impedir palpite em jogo já começado.")

    market_id_legado = models.CharField(max_length=100, db_column="market_id", help_text="Identificador do mercado (ex.: id do mercado de previsão da SportMonks).")
    outcome_label = models.CharField(max_length=150)

    odds = models.DecimalField(max_digits=8, decimal_places=3)
    fair_odds = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True, help_text="Odd justa segundo a probabilidade estimada no momento do palpite (ver apps.calculators.formulas).")
    stake_units = models.DecimalField(max_digits=4, decimal_places=1, default=1, help_text="\"Unidades\" apostadas (1 a 10) — não é dinheiro real, é uma escala de confiança usada no ranking.")

    status = models.CharField(max_length=10, choices=ResultadoAposta.choices, default=ResultadoAposta.PENDENTE)
    profit_units = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    competition = models.CharField(max_length=200, blank=True, null=True)

    resolved_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Palpite Público"
        verbose_name_plural = "Palpites Públicos"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "sm_fixture_id", "market_id_legado", "outcome_label"], name="public_prediction_unico"),
        ]
        indexes = [
            models.Index(fields=["user"]),
            models.Index(fields=["sm_fixture_id"]),
            models.Index(fields=["status"]),
            models.Index(fields=["competition"]),
        ]

    def __str__(self) -> str:
        return f"{self.user} → {self.outcome_label} @ {self.odds}"
