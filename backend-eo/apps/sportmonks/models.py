import uuid

from django.db import models


class TrackedLeague(models.Model):
    """
    Uma liga+temporada que o site expõe na tela de Estatísticas, lendo da
    SportMonks. É só configuração — não guarda time/jogador/partida; aponta
    o `league_id` e o `season_id` da SportMonks a puxar. `name`/`country`/
    `logo` vêm da própria API no cadastro (ver `views.perform_create`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    sm_league_id = models.PositiveIntegerField(
        help_text="ID da liga na SportMonks (ex.: 648 = Brasileirão Série A, 8 = Premier League, 2 = Champions League)."
    )
    sm_season_id = models.PositiveBigIntegerField(
        help_text="ID da temporada na SportMonks (ex.: 23265 = Brasileirão 2024). Só as 3 últimas temporadas estão no plano."
    )
    season_label = models.CharField(max_length=40, blank=True, default="", help_text="Rótulo da temporada (ex.: '2024').")

    name = models.CharField(max_length=150, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    logo = models.URLField(blank=True, default="")

    slug = models.SlugField(max_length=160, unique=True, help_text="Usado na URL do site: /estatisticas/<slug>.")

    is_active = models.BooleanField(default=True, help_text="Se aparece na barra lateral da tela de Estatísticas.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Liga rastreada (SportMonks)"
        verbose_name_plural = "Ligas rastreadas (SportMonks)"
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["sm_league_id", "sm_season_id"], name="sm_tracked_league_liga_temporada_unica"),
        ]

    def __str__(self) -> str:
        return f"{self.name or self.sm_league_id} ({self.season_label or self.sm_season_id})"


class ApiCache(models.Model):
    """
    Cache cru das respostas da SportMonks. O plano é pago mas tem teto de
    chamadas (trial = 50k) e latência alta com includes grandes, então cada
    endpoint do site lê daqui e só rebusca quando passa do TTL (ver
    `apps.sportmonks.client.TTL`) ou num refresh manual do admin. Guarda o
    array/objeto cru; a transformação pro formato do frontend é feita na
    LEITURA (`apps.sportmonks.transform`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    cache_key = models.CharField(max_length=200, unique=True, help_text="Ex.: 'standings:23265', 'fixtures:23265', 'odds:19095072'.")
    endpoint = models.CharField(max_length=200)
    payload = models.JSONField(default=dict)
    fetched_at = models.DateTimeField()

    class Meta:
        verbose_name = "Cache SportMonks"
        verbose_name_plural = "Cache SportMonks"
        ordering = ["cache_key"]

    def __str__(self) -> str:
        return self.cache_key


class PlayerFixtureStat(models.Model):
    """
    ÚNICO dado de domínio que a integração SportMonks persiste. Motivo: a API
    entrega as stats por partida de um jogador (`player.latest[].details`),
    mas NÃO deixa resolver adversário/placar/data dessas partidas (as
    fixtures voltam "fora da assinatura"). Sem guardar, a aba "Últimas
    Partidas" do jogador fica sem contexto.

    Preenchido de graça (sem chamada extra) sempre que uma tela de partida é
    aberta (`FixtureDetailView`), e em massa pelo comando
    `sync_player_fixture_stats <slug-da-liga>`. É cache derivado: pode ser
    apagado e reconstruído a qualquer momento.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    player_id = models.PositiveBigIntegerField(db_index=True, help_text="ID do jogador na SportMonks.")
    fixture_id = models.PositiveBigIntegerField(help_text="ID da partida na SportMonks.")

    date = models.DateTimeField(null=True, blank=True)
    competition_name = models.CharField(max_length=150, blank=True, default="")
    home_team_name = models.CharField(max_length=150, blank=True, default="")
    away_team_name = models.CharField(max_length=150, blank=True, default="")
    home_score = models.PositiveSmallIntegerField(default=0)
    away_score = models.PositiveSmallIntegerField(default=0)
    is_home = models.BooleanField(default=True, help_text="Se o jogador atuou pelo time da casa nesta partida.")

    minutes_played = models.PositiveSmallIntegerField(default=0)
    goals = models.PositiveSmallIntegerField(default=0)
    assists = models.PositiveSmallIntegerField(default=0)
    shots = models.PositiveSmallIntegerField(default=0)
    shots_on_target = models.PositiveSmallIntegerField(default=0)
    yellow_cards = models.PositiveSmallIntegerField(default=0)
    rating = models.FloatField(default=0)
    xg = models.FloatField(default=0)
    xa = models.FloatField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Stat de jogador por partida (SportMonks)"
        verbose_name_plural = "Stats de jogador por partida (SportMonks)"
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["player_id", "fixture_id"], name="sm_player_fixture_unico"),
        ]
        indexes = [models.Index(fields=["player_id", "-date"])]

    def __str__(self) -> str:
        return f"player {self.player_id} @ fixture {self.fixture_id}"
