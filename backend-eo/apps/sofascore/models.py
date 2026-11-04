import uuid

from django.db import models


class TrackedLeague(models.Model):
    """
    Uma liga+temporada que o site expõe na tela de Estatísticas, lendo do
    Sofascore (API pública não-documentada, sem chave — ver `client.py`). É
    só configuração — não guarda time/jogador/partida nenhum; aponta o
    `tournament_id` e o `season_id` do Sofascore a puxar. `name`/`country`/
    `logo` vêm da própria API no cadastro (ver `views.perform_create`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    tournament_id = models.PositiveIntegerField(
        help_text="ID do 'unique-tournament' no Sofascore (ex.: 325 = Brasileirão Série A)."
    )
    season_id = models.PositiveIntegerField(
        help_text="ID da temporada no Sofascore (ex.: 87678 = Brasileirão 2026)."
    )
    season_label = models.CharField(max_length=40, blank=True, default="", help_text="Rótulo da temporada (ex.: '2026').")

    name = models.CharField(max_length=150, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    logo = models.URLField(blank=True, default="", help_text="URL da imagem do torneio (endpoint de imagem do Sofascore).")

    slug = models.SlugField(max_length=160, unique=True, help_text="Usado na URL do site: /estatisticas/<slug>.")

    is_active = models.BooleanField(default=True, help_text="Se aparece na barra lateral da tela de Estatísticas.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    source_url = models.URLField(blank=True, default="", help_text="Página pública do campeonato no Sofascore.")
    sync_enabled = models.BooleanField(default=True)
    sync_interval_minutes = models.PositiveIntegerField(default=15)
    next_sync_at = models.DateTimeField(null=True, blank=True)
    sync_daily_time = models.TimeField(
        null=True, blank=True,
        help_text="Horário fixo (fuso do site) da atualização diária. Se preenchido, vale no lugar do intervalo em minutos.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Liga rastreada (Sofascore)"
        verbose_name_plural = "Ligas rastreadas (Sofascore)"
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["tournament_id", "season_id"], name="sofa_tracked_league_liga_temporada_unica"),
        ]

    def __str__(self) -> str:
        return f"{self.name or self.tournament_id} ({self.season_label or self.season_id})"


class ApiCache(models.Model):
    """
    Cache cru das respostas do Sofascore. A API é gratuita mas não-oficial
    (protegida por Cloudflare — ver `client.py`), então cada endpoint do
    site lê daqui e só rebusca quando passa do TTL (ver `client.TTL`) ou num
    refresh manual do admin — reduz tanto a chance de ser bloqueado quanto a
    latência pro usuário. Guarda o objeto cru; a transformação pro formato
    do frontend é feita na LEITURA (`apps.sofascore.transform`).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    cache_key = models.CharField(max_length=200, unique=True, help_text="Ex.: 'standings:87678', 'fixtures:87678:1', 'event:15237889'.")
    kind = models.CharField(max_length=30)
    payload = models.JSONField(default=dict)
    fetched_at = models.DateTimeField()

    class Meta:
        verbose_name = "Cache Sofascore"
        verbose_name_plural = "Cache Sofascore"
        ordering = ["cache_key"]

    def __str__(self) -> str:
        return self.cache_key


class SyncRun(models.Model):
    league = models.ForeignKey(TrackedLeague, on_delete=models.CASCADE, related_name="sync_runs")
    status = models.CharField(max_length=16, default="pending", choices=[
        (s, s) for s in ("pending", "running", "success", "partial", "failed")
    ])
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    progress = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    current = models.CharField(max_length=240, blank=True, default="")
    coverage = models.JSONField(default=dict)
    error = models.TextField(blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["league"], condition=models.Q(status__in=["pending", "running"]),
            name="sofa_one_active_run_per_league",
        )]


class CatalogImportState(models.Model):
    cache = models.OneToOneField(ApiCache, on_delete=models.CASCADE, related_name="catalog_import", primary_key=True)
    fingerprint = models.CharField(max_length=64)
    synced_at = models.DateTimeField(auto_now=True)
    counts = models.JSONField(default=dict)
