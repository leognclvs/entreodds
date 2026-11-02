"""
Models do app `catalog`: o catálogo esportivo completo — países (lista de
apoio), competições, times, jogadores, temporadas (e as tabelas de junção
entre eles) e partidas, incluindo todas as estatísticas coletadas por
partida e por jogador.

Convenções seguidas em TODO este arquivo (documentadas uma vez aqui para não
repetir em cada campo):

- **IDs externos (`sofascore_id`, `oddspedia_*`)**: o catálogo é alimentado
  em grande parte por um scraper externo (Sofascore para partidas/
  estatísticas/escalações, Oddspedia para odds históricas — ver
  `apps.odds`). Esses campos guardam o ID do mesmo registro nesses sistemas
  externos, permitindo ao scraper fazer "upsert" (atualizar se já existe,
  criar se não existe) sem duplicar dados a cada coleta.
- **Campos "_name" ao lado de ForeignKeys** (ex.: `Match.home_team_name` ao
  lado de `Match.home_team`): são cópias desnormalizadas do nome no momento
  do cadastro. Existem para dois motivos: (1) retrocompatibilidade — o
  schema original começou só com texto livre e ganhou as FKs estruturadas
  depois, sem migrar os registros antigos; (2) performance/resiliência —
  uma listagem consegue mostrar "Flamengo 2 x 1 Palmeiras" sem precisar
  fazer JOIN nenhum, e o nome continua correto mesmo que o time seja
  renomeado ou apagado depois.
- **`numeric`/`Decimal` vs. `float`**: todo valor que representa
  porcentagem, média ou taxa (posse de bola, precisão de passe, xG, rating)
  usa `DecimalField`, não `FloatField`. Ponto flutuante binário (`float`)
  não representa exatamente números decimais como 45.5 — pode virar
  45.499999999994 depois de algumas operações, o que é inaceitável para
  números exibidos diretamente ao usuário ou usados em comparações exatas.
  `Decimal` é mais lento, mas para os volumes deste projeto isso é
  irrelevante perto do ganho de correção.
"""

import uuid

from django.core.exceptions import ValidationError
from django.db import models


# ═══════════════════════════════════════════════════════════════════════════
# País (lista de apoio para os dropdowns de Time/Competição)
# ═══════════════════════════════════════════════════════════════════════════

class Country(models.Model):
    """
    Lista de países usada como sugestão nos formulários de cadastro de
    Time/Competição. IMPORTANTE: não é uma chave estrangeira de
    `Team.country`/`Competition.country` — aqueles campos são texto livre
    (réplica exata do schema original, onde o mesmo padrão existe: a tabela
    `countries` é só uma fonte de sugestões para o dropdown, preenchida e
    mantida manualmente, enquanto o campo salvo em cada time/competição é
    texto solto). Migrar para uma FK de verdade exigiria normalizar todos os
    valores de texto já salvos — deixado como possível melhoria futura.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    svg_icon = models.TextField(blank=True, null=True, help_text="Ícone da bandeira em SVG bruto (não é uma URL de imagem).")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "País"
        verbose_name_plural = "Países"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


# ═══════════════════════════════════════════════════════════════════════════
# Competição
# ═══════════════════════════════════════════════════════════════════════════

class CompetitionFormat(models.TextChoices):
    """
    Formato de disputa da competição — afeta como `apps.predictions` e a
    tela de classificação interpretam os resultados:

    - `liga`: pontos corridos, todos jogam contra todos (ex.: Brasileirão).
    - `copa`: mata-mata (ex.: Copa do Brasil) — não tem "tabela de
      classificação" no sentido tradicional, só confrontos eliminatórios.
    - `misto`: fase de grupos + mata-mata (ex.: Champions League).
    """

    LIGA = "liga", "Liga (pontos corridos)"
    COPA = "copa", "Copa (mata-mata)"
    MISTO = "misto", "Misto (grupos + mata-mata)"


class Competition(models.Model):
    """Uma competição/campeonato (ex.: Brasileirão Série A, Champions League)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=200, unique=True)
    short_name = models.CharField(max_length=50, blank=True, default="")
    sofascore_id = models.BigIntegerField(blank=True, null=True, unique=True)
    country = models.CharField(max_length=100, blank=True, default="", help_text="Texto livre — ver docstring do módulo sobre `Country`.")

    #: Campo legado (`season` do schema original, texto livre tipo "2024/25"
    #: preenchido antes do model `Season` estruturado existir). Mantido só
    #: para retrocompatibilidade de exibição — o vínculo real com temporadas
    #: hoje é feito por `CompetitionSeason`/`Season.competition`.
    season_label = models.CharField(max_length=50, blank=True, default="", db_column="season")

    logo = models.ImageField(upload_to="competitions/", blank=True, null=True)
    logo_source_url = models.URLField(max_length=500, blank=True, default="")

    format = models.CharField(max_length=10, choices=CompetitionFormat.choices, default=CompetitionFormat.LIGA)
    format_config = models.JSONField(
        default=dict, blank=True,
        help_text="Configuração específica do formato (ex.: número de grupos, vagas de mata-mata). Estrutura livre, definida pelo admin.",
    )
    level = models.PositiveSmallIntegerField(default=1, help_text="Nível/divisão da competição dentro do país (1 = elite).")

    # IDs de sistemas externos usados pelo scraper para fazer upsert sem duplicar.
    oddspedia_url = models.URLField(blank=True, null=True)
    oddspedia_league_id = models.IntegerField(blank=True, null=True)
    oddspedia_season_id = models.IntegerField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Competição"
        verbose_name_plural = "Competições"
        ordering = ["level", "name"]

    def __str__(self) -> str:
        return self.name


# ═══════════════════════════════════════════════════════════════════════════
# Time e Jogador
# ═══════════════════════════════════════════════════════════════════════════

class Team(models.Model):
    """Um time/clube de futebol."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=150)
    short_name = models.CharField(max_length=50, blank=True, default="")
    country = models.CharField(
        max_length=100, blank=True, default="",
        help_text="País da COMPETIÇÃO em que o time disputa (não a nacionalidade do clube) — ver histórico em `fix_team_country_grouping` no schema original.",
    )
    logo = models.ImageField(upload_to="teams/", blank=True, null=True)
    logo_source_url = models.URLField(max_length=500, blank=True, default="")

    history = models.TextField(blank=True, default="")
    founded_year = models.PositiveSmallIntegerField(blank=True, null=True)
    stadium = models.CharField(max_length=150, blank=True, default="")
    colors = models.CharField(max_length=100, blank=True, default="", help_text="Cores do time, texto livre (ex.: 'Vermelho e Preto').")

    sofascore_id = models.BigIntegerField(
        blank=True, null=True, unique=True,
        help_text="ID deste time na Sofascore, usado pelo scraper para upsert. Único quando preenchido; times cadastrados manualmente ficam sem esse valor.",
    )
    oddspedia_team_id = models.IntegerField(blank=True, null=True)
    oddspedia_team_name = models.CharField(max_length=150, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Time"
        verbose_name_plural = "Times"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Player(models.Model):
    """Um jogador de futebol (não confundir com `apps.content.Author`, autor editorial)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=150)
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="jogadores")
    position = models.CharField(max_length=30, blank=True, default="", help_text="Posição (texto livre, ex.: 'Atacante', 'Zagueiro').")
    nationality = models.CharField(max_length=100, blank=True, default="")
    age = models.PositiveSmallIntegerField(blank=True, null=True)
    number = models.PositiveSmallIntegerField(blank=True, null=True, help_text="Número da camisa.")
    photo = models.ImageField(upload_to="players/", blank=True, null=True)

    sofascore_id = models.BigIntegerField(blank=True, null=True, unique=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Jogador"
        verbose_name_plural = "Jogadores"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class PlayerTransfer(models.Model):
    """Registro histórico de uma transferência de jogador entre times."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="transferencias")
    from_team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="saidas")
    to_team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="chegadas")
    season = models.ForeignKey("Season", on_delete=models.SET_NULL, null=True, blank=True, related_name="transferencias")

    transfer_date = models.DateField(blank=True, null=True)
    notes = models.TextField(blank=True, default="")
    source_key = models.CharField(max_length=180, blank=True, null=True, unique=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Transferência de Jogador"
        verbose_name_plural = "Transferências de Jogadores"
        ordering = ["-transfer_date", "-created_at"]

    def __str__(self) -> str:
        de = self.from_team.name if self.from_team else "?"
        para = self.to_team.name if self.to_team else "?"
        return f"{self.player.name}: {de} → {para}"


# ═══════════════════════════════════════════════════════════════════════════
# Temporada e tabelas de junção (competição×temporada, time×temporada, jogador×temporada)
# ═══════════════════════════════════════════════════════════════════════════

class SeasonStatus(models.TextChoices):
    UPCOMING = "upcoming", "Programada"
    ACTIVE = "active", "Em andamento"
    FINISHED = "finished", "Encerrada"


class Season(models.Model):
    """
    Uma temporada/edição de uma competição (ex.: "Brasileirão 2025").

    Os campos `format`/`format_config` DUPLICAM os de mesmo nome em
    `Competition` de propósito — réplica de uma migração real do projeto
    original (`season_format_config`) que moveu o formato para o nível de
    temporada (cada EDIÇÃO de uma competição pode ter regras próprias,
    ex.: um ano com grupos + mata-mata e outro só pontos corridos), mas sem
    remover os campos antigos de `Competition` (o comentário da migração
    original deixa explícito: "Phase 2 (future, manual): remove format from
    competitions" — nunca chegou a acontecer). Ao ler os dados, o valor de
    `Season.format` deve ter prioridade sobre `Competition.format` quando
    ambos estiverem preenchidos.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=50, help_text="Ex.: '2024/25' ou '2025'.")
    sofascore_id = models.BigIntegerField(blank=True, null=True, unique=True)
    year_start = models.PositiveSmallIntegerField()
    year_end = models.PositiveSmallIntegerField()
    is_current = models.BooleanField(default=False)

    competition = models.ForeignKey(Competition, on_delete=models.SET_NULL, null=True, blank=True, related_name="temporadas_diretas")

    format = models.CharField(max_length=10, choices=CompetitionFormat.choices, blank=True, null=True)
    format_config = models.JSONField(blank=True, null=True)

    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)
    status = models.CharField(max_length=10, choices=SeasonStatus.choices, default=SeasonStatus.UPCOMING)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Temporada"
        verbose_name_plural = "Temporadas"
        ordering = ["-year_start"]

    def __str__(self) -> str:
        return self.name


class CompetitionSeason(models.Model):
    """Junção N:N — quais temporadas uma competição já teve."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="edicoes")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="competicoes")

    class Meta:
        verbose_name = "Competição × Temporada"
        verbose_name_plural = "Competições × Temporadas"
        constraints = [models.UniqueConstraint(fields=["competition", "season"], name="competition_season_unico")]

    def __str__(self) -> str:
        return f"{self.competition.name} — {self.season.name}"


class TeamSeason(models.Model):
    """Junção N:N — em quais temporadas/competições um time participou, e em qual divisão."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="participacoes")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="times")
    competition = models.ForeignKey(Competition, on_delete=models.SET_NULL, null=True, blank=True, related_name="times_por_temporada")
    division = models.CharField(max_length=50, blank=True, null=True, help_text="Divisão/grupo dentro da temporada, quando aplicável (ex.: 'Grupo A').")

    class Meta:
        verbose_name = "Time × Temporada"
        verbose_name_plural = "Times × Temporadas"
        constraints = [models.UniqueConstraint(fields=["team", "season", "competition"], name="team_season_unico")]

    def __str__(self) -> str:
        return f"{self.team.name} — {self.season.name}"


class PlayerSeason(models.Model):
    """Junção — em qual time um jogador atuou em cada temporada (um jogador tem no máximo 1 vínculo por temporada)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="temporadas")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="elencos_por_temporada")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="jogadores")
    jersey_number = models.PositiveSmallIntegerField(blank=True, null=True)

    class Meta:
        verbose_name = "Jogador × Temporada"
        verbose_name_plural = "Jogadores × Temporadas"
        constraints = [models.UniqueConstraint(fields=["player", "season"], name="player_season_unico")]

    def __str__(self) -> str:
        return f"{self.player.name} — {self.season.name}"


# ═══════════════════════════════════════════════════════════════════════════
# Regras de classificação e ajustes manuais de tabela
# ═══════════════════════════════════════════════════════════════════════════

class CompetitionRuleType(models.TextChoices):
    """
    Categoria semântica de uma zona da tabela — não muda o CÁLCULO em
    `apps.catalog.standings.assign_zones` (toda zona por faixa de posição é
    tratada igual, seja qual for o tipo; só `cup_winner` tem comportamento
    próprio, ver docstring de `CompetitionRule`), serve para o admin
    escolher o rótulo certo sem precisar inventar uma descrição do zero e
    para telas que algum dia quiserem filtrar/agrupar regras por tipo.
    Coberta com base numa pesquisa das ligas sul-americanas e europeias mais
    relevantes (ver `RegrasTab.tsx` no frontend para os exemplos usados como
    referência de cada categoria):

    - Times como Brasileirão/Premier League/La Liga têm zona de
      classificação (`classification`, vaga em copa continental) e
      rebaixamento DIRETO (`relegation`).
    - Bundesliga (16º lugar) e Ligue 1 (16º) decidem o último rebaixado
      numa repescagem de ida e volta contra um time da 2ª divisão —
      `relegation_playoff`, diferente de simplesmente cair.
    - A 2ª divisão inglesa (Championship) promove os 2 primeiros direto e
      decide a 3ª vaga numa repescagem entre 3º-6º colocados —
      `promotion`/`promotion_playoff`, a mesma dualidade do rebaixamento,
      espelhada do lado de cima da tabela (comum em divisões de acesso na
      Europa e América do Sul).
    - Fase de grupos (Champions/Europa/Conference League, Libertadores,
      Sul-Americana) usa `qualification` pra "avança para o mata-mata da
      mesma competição" — diferente de `classification`, que é vaga para
      OUTRA competição.
    - Copa do Brasil/Copa Libertadores/Copa Sul-Americana dão vaga por
      TÍTULO, não por posição — `cup_winner` (via `CompetitionChampion`).
    """

    CLASSIFICATION = "classification", "Classificação (vaga em competição continental/nacional)"
    QUALIFICATION = "qualification", "Classificação para a fase seguinte (mesma competição)"
    RELEGATION = "relegation", "Rebaixamento direto"
    RELEGATION_PLAYOFF = "relegation_playoff", "Repescagem de rebaixamento"
    PROMOTION = "promotion", "Acesso direto (promoção)"
    PROMOTION_PLAYOFF = "promotion_playoff", "Repescagem de acesso"
    CUP_WINNER = "cup_winner", "Campeão de outra competição"


class CompetitionRule(models.Model):
    """
    Regra visual/semântica de uma zona da tabela de classificação (ex.:
    "posições 1-4 = zona de Libertadores", pintada de verde).

    Tem DUAS formas mutuamente exclusivas, controladas por `rule_type`
    (réplica da constraint `competition_rules_shape_check` do original,
    aplicada em `clean()` abaixo):

    1. **Por faixa de posição** (`rule_type` != `cup_winner`):
       `position_from`/`position_to` são obrigatórios — "quem terminar
       entre a posição X e Y cai nesta zona".
    2. **Por campeão de outra competição** (`rule_type` == `cup_winner`):
       `source_competition` é obrigatório — "quem for CAMPEÃO da competição
       X (independente da posição aqui) cai nesta zona". Caso de uso real:
       o campeão da Copa do Brasil garante vaga na Libertadores do ano
       seguinte mesmo terminando o Brasileirão fora da zona de classificação
       normal — ver `CompetitionChampion`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="regras")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, null=True, blank=True, related_name="regras")

    position_from = models.PositiveSmallIntegerField(blank=True, null=True)
    position_to = models.PositiveSmallIntegerField(blank=True, null=True)

    rule_type = models.CharField(max_length=20, choices=CompetitionRuleType.choices, default=CompetitionRuleType.CLASSIFICATION)

    target_competition = models.ForeignKey(
        Competition, on_delete=models.SET_NULL, null=True, blank=True, related_name="regras_de_origem",
        help_text="Para qual competição esta zona dá vaga (só informativo/exibição).",
    )
    target_stage = models.CharField(
        max_length=100, blank=True, default="",
        help_text=(
            "Fase específica de `target_competition`, quando a vaga não é direto pra fase de "
            "grupos (ex.: 'Qualificação 3', 'Playoff') — comum em zonas de Libertadores/"
            "Sul-Americana, onde posições diferentes do mesmo campeonato entram em fases "
            "diferentes da competição continental. Só informativo, igual a `target_competition`."
        ),
    )
    source_competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE, null=True, blank=True, related_name="regras_de_campeonato",
        help_text="Obrigatório quando rule_type=cup_winner: a competição cujo campeão dispara esta regra.",
    )

    description = models.CharField(max_length=200, blank=True, default="")
    color = models.CharField(max_length=7, default="#10b981", help_text="Cor hexadecimal usada para pintar a zona na tabela.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Regra de Classificação"
        verbose_name_plural = "Regras de Classificação"
        ordering = ["sort_order"]

    def clean(self):
        if self.rule_type == CompetitionRuleType.CUP_WINNER:
            if self.source_competition_id is None:
                raise ValidationError("Regras do tipo 'cup_winner' exigem source_competition.")
        else:
            if self.position_from is None or self.position_to is None:
                raise ValidationError("Regras por posição exigem position_from e position_to.")

    def __str__(self) -> str:
        return self.description or f"{self.competition.name} ({self.rule_type})"


class CompetitionChampion(models.Model):
    """Campeão declarado de uma competição numa temporada — usado por `CompetitionRule` do tipo `cup_winner`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="campeoes")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="campeoes")
    team_name = models.CharField(max_length=150, help_text="Nome do time campeão (texto, não FK — mesmo padrão de `Match.home_team_name`).")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Campeão de Competição"
        verbose_name_plural = "Campeões de Competição"
        constraints = [models.UniqueConstraint(fields=["competition", "season"], name="competition_champion_unico")]

    def __str__(self) -> str:
        return f"{self.team_name} — {self.competition.name} {self.season.name}"


class StandingsAdjustment(models.Model):
    """
    Ajuste manual de pontos na tabela de classificação (punição disciplinar,
    correção de erro de arbitragem julgado em tribunal esportivo, etc.) — um
    valor somado/subtraído por fora do cálculo normal (vitórias/empates).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="ajustes_tabela")
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="ajustes_tabela")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="ajustes_tabela")

    points_delta = models.IntegerField(default=0, help_text="Positivo = bônus de pontos, negativo = punição.")
    reason = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ajuste de Tabela"
        verbose_name_plural = "Ajustes de Tabela"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        sinal = "+" if self.points_delta >= 0 else ""
        return f"{self.team.name}: {sinal}{self.points_delta} pts"


# ═══════════════════════════════════════════════════════════════════════════
# Partida
# ═══════════════════════════════════════════════════════════════════════════

class MatchStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Agendada"
    LIVE = "live", "Ao vivo"
    FINISHED = "finished", "Encerrada"


class Match(models.Model):
    """
    Uma partida. É o model mais "gordo" do projeto: além dos dados básicos
    (times, placar, data), acumula todas as estatísticas agregadas
    coletadas pelo scraper — posse de bola, finalizações, xG, escanteios,
    faltas, cartões, passes (casa/fora, e quebrado em 1º/2º tempo via
    `stats_first_half`/`stats_second_half`), formação tática, informações
    de partida (árbitro, estádio, técnicos) e rastreamento ao vivo.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    competition = models.ForeignKey(Competition, on_delete=models.CASCADE, null=True, blank=True, related_name="partidas")
    competition_name = models.CharField(max_length=200, blank=True, default="", help_text="Nome da competição desnormalizado (ver docstring do módulo).")
    season = models.ForeignKey(Season, on_delete=models.SET_NULL, null=True, blank=True, related_name="partidas")
    group_name = models.CharField(max_length=50, blank=True, null=True, help_text="Nome do grupo, em competições com fase de grupos (ex.: 'Grupo A').")

    home_team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="partidas_casa")
    away_team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="partidas_fora")
    home_team_name = models.CharField(max_length=150, blank=True, default="")
    away_team_name = models.CharField(max_length=150, blank=True, default="")

    home_score = models.SmallIntegerField(default=0)
    away_score = models.SmallIntegerField(default=0)
    #: Placar de pênaltis, só preenchido quando o confronto foi decidido
    #: assim (mata-mata empatado no tempo normal/prorrogação).
    home_penalties = models.SmallIntegerField(blank=True, null=True)
    away_penalties = models.SmallIntegerField(blank=True, null=True)

    date = models.DateTimeField()
    matchday = models.PositiveSmallIntegerField(default=1, help_text="Rodada, quando a competição é de pontos corridos.")
    status = models.CharField(max_length=10, choices=MatchStatus.choices, default=MatchStatus.FINISHED)

    home_formation = models.CharField(max_length=20, blank=True, null=True, help_text="Ex.: '4-3-3'.")
    away_formation = models.CharField(max_length=20, blank=True, null=True)

    # ── Estatísticas agregadas (tempo integral) ─────────────────────────────
    home_possession = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    away_possession = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    home_shots = models.PositiveSmallIntegerField(default=0)
    away_shots = models.PositiveSmallIntegerField(default=0)
    home_shots_on_target = models.PositiveSmallIntegerField(default=0)
    away_shots_on_target = models.PositiveSmallIntegerField(default=0)
    home_xg = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Expected Goals do time da casa.")
    away_xg = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    home_corners = models.PositiveSmallIntegerField(default=0)
    away_corners = models.PositiveSmallIntegerField(default=0)
    home_fouls = models.PositiveSmallIntegerField(default=0)
    away_fouls = models.PositiveSmallIntegerField(default=0)
    home_yellow_cards = models.PositiveSmallIntegerField(default=0)
    away_yellow_cards = models.PositiveSmallIntegerField(default=0)
    home_red_cards = models.PositiveSmallIntegerField(default=0)
    away_red_cards = models.PositiveSmallIntegerField(default=0)
    home_passes = models.PositiveIntegerField(default=0)
    away_passes = models.PositiveIntegerField(default=0)
    home_pass_accuracy = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    away_pass_accuracy = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    #: Blobs de estatística "crua" por período, no formato que a fonte
    #: original (Sofascore) devolve — guardados como JSON em vez de colunas
    #: fixas porque o conjunto exato de estatísticas varia entre
    #: competições/temporadas, e os campos acima já cobrem as estatísticas
    #: "estáveis" mais usadas pelo motor de previsão.
    stats_total = models.JSONField(default=dict, blank=True)
    stats_first_half = models.JSONField(default=dict, blank=True)
    stats_second_half = models.JSONField(default=dict, blank=True)

    # ── Informações da partida ──────────────────────────────────────────────
    referee_name = models.CharField(max_length=150, blank=True, null=True)
    venue_name = models.CharField(max_length=150, blank=True, null=True)
    venue_city = models.CharField(max_length=100, blank=True, null=True)
    home_coach = models.CharField(max_length=150, blank=True, null=True)
    away_coach = models.CharField(max_length=150, blank=True, null=True)

    #: Odds 1X2 "simples" (fixas no momento do cadastro) — o histórico
    #: completo de odds por mercado/casa de aposta vive em
    #: `apps.odds.MatchMarketOdds`; estes três campos são um atalho rápido
    #: usado por telas que só precisam do 1X2 sem juntar outra tabela.
    odds_home = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    odds_draw = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    odds_away = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)

    # ── Rastreamento ao vivo ────────────────────────────────────────────────
    live_tracking_enabled = models.BooleanField(default=False, help_text="Se o scraper deve monitorar esta partida em tempo real.")
    live_period = models.CharField(max_length=30, blank=True, null=True, help_text="Ex.: '1st_half', 'halftime', '2nd_half'.")
    live_period_start = models.DateTimeField(blank=True, null=True)
    live_tracking_delay_until = models.DateTimeField(
        blank=True, null=True,
        help_text="Pausa temporária do monitoramento ao vivo até este instante (ex.: após um erro de coleta, para não martelar a fonte).",
    )
    finished_at = models.DateTimeField(blank=True, null=True, help_text="Quando a partida foi marcada como encerrada.")

    # ── Integração externa ──────────────────────────────────────────────────
    sofascore_id = models.BigIntegerField(blank=True, null=True, unique=True)
    source_coverage = models.JSONField(default=dict, blank=True, help_text="Recursos efetivamente recebidos da fonte; ausência não significa zero.")
    oddspedia_url = models.URLField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Partida"
        verbose_name_plural = "Partidas"
        ordering = ["-date"]
        indexes = [
            models.Index(fields=["status", "date"]),
            models.Index(fields=["competition", "season"]),
        ]

    def __str__(self) -> str:
        casa = self.home_team_name or (self.home_team.name if self.home_team else "?")
        fora = self.away_team_name or (self.away_team.name if self.away_team else "?")
        return f"{casa} {self.home_score} x {self.away_score} {fora}"


class MatchEventType(models.TextChoices):
    GOAL = "goal", "Gol"
    OWN_GOAL = "own_goal", "Gol contra"
    YELLOW_CARD = "yellow_card", "Cartão amarelo"
    RED_CARD = "red_card", "Cartão vermelho"
    SUBSTITUTION = "substitution", "Substituição"
    PENALTY = "penalty", "Pênalti"


class MatchSide(models.TextChoices):
    HOME = "home", "Casa"
    AWAY = "away", "Fora"


class MatchEvent(models.Model):
    """Um evento pontual de uma partida (gol, cartão, substituição...), com o minuto em que ocorreu."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="eventos")
    type = models.CharField(max_length=20, choices=MatchEventType.choices)
    minute = models.PositiveSmallIntegerField()
    team = models.CharField(max_length=4, choices=MatchSide.choices)

    player_name = models.CharField(max_length=150, blank=True, default="")
    player = models.ForeignKey(Player, on_delete=models.SET_NULL, null=True, blank=True, related_name="eventos")
    assist_player_name = models.CharField(max_length=150, blank=True, null=True)
    description = models.CharField(max_length=250, blank=True, null=True)
    source_key = models.CharField(max_length=180, blank=True, null=True, unique=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Evento de Partida"
        verbose_name_plural = "Eventos de Partida"
        ordering = ["match", "minute"]

    def __str__(self) -> str:
        return f"{self.minute}' {self.get_type_display()} — {self.player_name}"


class PlayerMatchStat(models.Model):
    """
    Estatística de UM jogador em UMA partida específica. Os campos variam
    conforme a posição jogada (`position`) — um goleiro preenche
    `saves`/`goals_conceded`/`punches`, um defensor/meio preenche
    `tackles`/`interceptions`/`clearances`, um atacante preenche
    `big_chances`/`touches_in_box` — todos os campos ficam disponíveis no
    mesmo model (em vez de subclasses por posição) porque é assim que a
    fonte de dados (Sofascore) já entrega, e simplifica muito a
    query/serialização; campos não aplicáveis à posição do jogador
    simplesmente ficam no valor padrão (0).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="estatisticas_jogadores")
    player = models.ForeignKey(Player, on_delete=models.CASCADE, null=True, blank=True, related_name="estatisticas_partidas")
    player_name = models.CharField(max_length=150, blank=True, default="")
    position = models.CharField(max_length=30, blank=True, default="")
    jersey_number = models.PositiveSmallIntegerField(blank=True, null=True)

    team = models.CharField(max_length=4, choices=MatchSide.choices)
    team_name = models.CharField(max_length=150, blank=True, default="")

    is_starter = models.BooleanField(default=True)
    is_captain = models.BooleanField(default=False)
    minutes_played = models.PositiveSmallIntegerField(default=0)
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0, help_text="Nota de desempenho (0.0–10.0), segundo a fonte de dados.")

    # ── Geral / ataque ──
    goals = models.PositiveSmallIntegerField(default=0)
    assists = models.PositiveSmallIntegerField(default=0)
    shots = models.PositiveSmallIntegerField(default=0)
    shots_on_target = models.PositiveSmallIntegerField(default=0)
    xg = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    xa = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Expected Assists.")
    key_passes = models.PositiveSmallIntegerField(default=0)
    passes = models.PositiveSmallIntegerField(default=0)
    pass_accuracy = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    dribbles = models.PositiveSmallIntegerField(default=0)
    dribbles_won = models.PositiveSmallIntegerField(default=0)
    duels_won = models.PositiveSmallIntegerField(default=0)
    big_chances = models.PositiveSmallIntegerField(default=0)
    big_chances_scored = models.PositiveSmallIntegerField(default=0)
    big_chances_missed = models.PositiveSmallIntegerField(default=0)
    touches_in_box = models.PositiveSmallIntegerField(default=0)
    offsides = models.PositiveSmallIntegerField(default=0)

    # ── Goleiro ──
    saves = models.PositiveSmallIntegerField(default=0)
    goals_conceded = models.PositiveSmallIntegerField(default=0)
    goals_prevented = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Gols evitados vs. o esperado (xG sofrido - gols sofridos).")
    big_saves = models.PositiveSmallIntegerField(default=0)
    accurate_passes = models.PositiveSmallIntegerField(default=0)
    accurate_long_balls = models.PositiveSmallIntegerField(default=0)
    punches = models.PositiveSmallIntegerField(default=0)

    # ── Defesa / meio-campo ──
    tackles = models.PositiveSmallIntegerField(default=0)
    interceptions = models.PositiveSmallIntegerField(default=0)
    clearances = models.PositiveSmallIntegerField(default=0)
    duels_won_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    aerial_duels_won_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    ball_losses = models.PositiveSmallIntegerField(default=0)
    fouls_committed = models.PositiveSmallIntegerField(default=0)
    fouls_suffered = models.PositiveSmallIntegerField(default=0)
    accurate_crosses = models.PositiveSmallIntegerField(default=0)
    passes_final_third = models.PositiveSmallIntegerField(default=0)

    yellow_cards = models.PositiveSmallIntegerField(default=0)
    red_cards = models.PositiveSmallIntegerField(default=0)

    #: Qualquer estatística adicional que a fonte de dados forneça e não
    #: tenha uma coluna dedicada acima — evita perder dado novo até que uma
    #: coluna própria seja criada para ele.
    extra_stats = models.JSONField(default=dict, blank=True)
    source_key = models.CharField(max_length=180, blank=True, null=True, unique=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Estatística de Jogador na Partida"
        verbose_name_plural = "Estatísticas de Jogadores na Partida"
        ordering = ["match", "team", "-rating"]

    def __str__(self) -> str:
        return f"{self.player_name} ({self.match_id})"
