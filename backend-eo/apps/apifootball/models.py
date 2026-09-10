import uuid

from django.db import models


class TrackedLeague(models.Model):
    """
    Uma liga+temporada que o site expõe na tela de Estatísticas, lendo da
    api-football. Substitui o antigo catálogo editável (`apps.catalog`) como
    fonte de classificação/partidas/artilheiros — aqui não se cadastra
    time/jogador/partida à mão, só se aponta qual liga (`api_league_id`) e
    temporada (`season`) puxar da API. `name`/`country`/`logo` vêm da própria
    API na primeira sincronização.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    api_league_id = models.PositiveIntegerField(
        help_text="ID da liga na api-football (ex.: 71 = Brasileirão Série A, 39 = Premier League, 2 = Champions League)."
    )
    season = models.PositiveIntegerField(help_text="Ano da temporada na api-football (o plano free só serve 2022–2024).")

    name = models.CharField(max_length=150, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    logo = models.URLField(blank=True, default="")

    slug = models.SlugField(max_length=160, unique=True, help_text="Usado na URL do site: /estatisticas/<slug>.")

    is_active = models.BooleanField(default=True, help_text="Se aparece na barra lateral da tela de Estatísticas.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Liga rastreada (api-football)"
        verbose_name_plural = "Ligas rastreadas (api-football)"
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["api_league_id", "season"], name="tracked_league_liga_temporada_unica"),
        ]

    def __str__(self) -> str:
        return f"{self.name or self.api_league_id} ({self.season})"


class ApiCache(models.Model):
    """
    Cache bruto das respostas da api-football. Plano free = 100 req/dia,
    então NUNCA se chama a API a cada visita: cada endpoint do site lê daqui,
    e só busca de novo quando o dado passa do TTL (ver
    `apps.apifootball.client.TTL`) ou um admin força um refresh. Guarda o
    array `response` cru da API — a transformação pro formato que o frontend
    espera é feita na LEITURA (`apps.apifootball.transform`), não na
    gravação, pra dar pra ajustar o mapeamento sem re-baixar tudo.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    cache_key = models.CharField(max_length=200, unique=True, help_text="Ex.: 'standings:71:2024', 'fixtures:39:2024', 'status'.")
    endpoint = models.CharField(max_length=100, help_text="Caminho na api-football (ex.: '/standings').")
    payload = models.JSONField(default=list)
    fetched_at = models.DateTimeField()

    class Meta:
        verbose_name = "Cache api-football"
        verbose_name_plural = "Cache api-football"
        ordering = ["cache_key"]

    def __str__(self) -> str:
        return self.cache_key
