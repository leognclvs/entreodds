"""
Models do app `liga`: um sistema de promoção/rebaixamento territorial, no
espírito de uma liga de futebol — mas o "campeonato" é a plataforma, os
"times" são usuários, e o critério de desempenho é acertar palpites
públicos (ver `apps.calculators.PublicPrediction`).

Vocabulário:

- **Divisão** (`LigaDivisao`): um nível geográfico de competição — da mais
  granular (`bairro`, exibido como "Domicílio") até a mais ampla
  (`nacional`), passando por `cidade` (exibido como "Microrregião") →
  `regional` → `estadual`. Os valores internos dos níveis (`bairro`/
  `cidade`/...) continuam os mesmos por trás — só o RÓTULO exibido mudou
  (ver `LigaNivel` abaixo e `apps.geo.GeoBairro`/`GeoCidade`). Um usuário
  sempre começa na divisão `bairro` (a mais próxima da sua origem
  geográfica) e sobe conforme se destaca.
- **Grupo** (`LigaGrupo`): dentro de uma divisão e temporada, os usuários de
  uma mesma região são divididos em grupos de tamanho limitado (ex.: no
  máximo 20 por grupo) — existe mais de um grupo simultâneo na divisão
  `bairro` (Domicílio) de uma microrregião grande, um por domicílio real
  (que pode agrupar várias cidades/bairros/regiões menores).
- **Temporada** (`LigaTemporada`): um ciclo de duração fixa (configurável,
  ex.: 7 dias) ao final do qual os melhores de cada grupo sobem de divisão
  (`promovido`) e os piores descem (`rebaixado`).
"""

import uuid

from django.db import models


class LigaNivel(models.TextChoices):
    """
    Do mais granular ao mais amplo — a ORDEM importa (usada para saber
    "subir" ou "descer" um nível). Os valores internos ("bairro"/"cidade")
    ficam como estavam de propósito — só o rótulo exibido mudou (Domicílio/
    Microrregião), pra não precisar renomear campo/FK em nenhum outro app
    (`apps.geo`, `apps.accounts.Profile.geo_bairro`...).
    """

    BAIRRO = "bairro", "Domicílio"
    CIDADE = "cidade", "Microrregião"
    REGIONAL = "regional", "Regional"
    ESTADUAL = "estadual", "Estadual"
    NACIONAL = "nacional", "Nacional"


#: Ordem numérica de cada nível — usada por `services.py` para calcular "o
#: próximo nível acima/abaixo" sem precisar de uma cadeia de if/elif.
ORDEM_NIVEL = {
    LigaNivel.BAIRRO: 0, LigaNivel.CIDADE: 1, LigaNivel.REGIONAL: 2,
    LigaNivel.ESTADUAL: 3, LigaNivel.NACIONAL: 4,
}


class LigaDivisao(models.Model):
    """
    Uma CLASSIFICAÇÃO (degrau de dificuldade) dentro de um nível geográfico —
    NÃO é uma liga específica. Ex.: "Bairro IV" é o degrau de entrada do
    nível Domicílio; dentro dele existem MUITAS ligas reais e concretas, uma
    por domicílio (ver `LigaGrupo`/`LigaMembroAtual` e `nome_liga_completo`
    abaixo) — "Liga Araucária IV", "Liga Curitiba IV", "Liga São Paulo IV"
    etc., todas usando a mesma config desta classificação mas com
    participantes e classificação próprios. `nome` guarda só o rótulo da
    classificação (ex.: "Bairro IV", "Municipal III", "Série A" — sem
    prefixo "Liga", que só aparece no nome da liga real e concreta).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    nivel = models.CharField(max_length=10, choices=LigaNivel.choices)
    codigo = models.SlugField(max_length=50, unique=True)
    nome = models.CharField(max_length=100)
    ordem = models.PositiveSmallIntegerField(help_text="Posição de exibição dentro do mesmo nível.")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Divisão da Liga"
        verbose_name_plural = "Divisões da Liga"
        ordering = ["nivel", "ordem"]
        constraints = [models.UniqueConstraint(fields=["nivel", "ordem"], name="liga_divisao_ordem_unica_por_nivel")]

    def __str__(self) -> str:
        return self.nome


def nome_liga_completo(nivel: str, divisao_nome: str, *, geo_bairro=None, geo_cidade=None, geo_regional=None, geo_estado=None) -> str:
    """
    Nome da liga REAL e concreta (a que o usuário de fato disputa) a partir
    da classificação (`LigaDivisao.nome`) + escopo geográfico — ex.:
    nivel="bairro", divisao_nome="Bairro IV", geo_bairro="Araucária" →
    "Liga Araucária IV". O sufixo do nome real vem da ÚLTIMA palavra da
    classificação (o degrau: "IV"/"III"/.../"Elite"/"Master"), já que a
    palavra do meio ("Bairro"/"Municipal"/...) é redundante com o nome da
    cidade/região. Nível `nacional` não tem recorte geográfico — é uma liga
    única, já com nome final (`nome_liga_completo` devolve o próprio
    `divisao_nome`, ex.: "Série A").
    """
    geo_por_nivel = {
        LigaNivel.BAIRRO: geo_bairro,
        LigaNivel.CIDADE: geo_cidade,
        LigaNivel.REGIONAL: geo_regional,
        LigaNivel.ESTADUAL: geo_estado,
    }
    local = geo_por_nivel.get(nivel)
    if local is None:
        return divisao_nome
    sufixo = divisao_nome.rsplit(" ", 1)[-1]
    return f"Liga {local.nome} {sufixo}"


class LigaDivisaoConfig(models.Model):
    """Parâmetros de funcionamento de uma divisão: tamanho dos grupos, quantas vagas de promoção/rebaixamento, critério de desempate."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    divisao = models.OneToOneField(LigaDivisao, on_delete=models.CASCADE, related_name="config")

    max_participantes_por_grupo = models.PositiveSmallIntegerField(default=20)
    min_participantes_para_abrir_grupo = models.PositiveSmallIntegerField(default=6, help_text="Abaixo deste número, o grupo é preenchido com bots (ver apps.liga.services) em vez de ficar vazio demais para ser competitivo.")
    vagas_promocao = models.PositiveSmallIntegerField(default=2, help_text="Quantos dos melhores colocados de cada grupo sobem de divisão ao fim da temporada.")
    vagas_rebaixamento = models.PositiveSmallIntegerField(default=2, help_text="Quantos dos piores colocados descem de divisão.")
    rebaixa_para_origem = models.BooleanField(default=False, help_text="Se true, o rebaixamento nesta divisão manda o usuário direto de volta à origem geográfica (bairro), pulando níveis intermediários.")
    rebaixa_origem_apenas_fim_temporada = models.BooleanField(default=False)
    criterio_desempate = models.JSONField(default=list, blank=True, help_text="Ordem de critérios de desempate, ex.: ['pontos', 'vitorias', 'total_previsoes'].")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuração de Divisão"
        verbose_name_plural = "Configurações de Divisão"

    def __str__(self) -> str:
        return f"Config: {self.divisao.nome}"


class LigaConfigGlobal(models.Model):
    """Configuração global da Liga (singleton, `id` fixo em 1 — mesmo padrão de `accounts.SiteConfig`)."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)

    duracao_temporada_dias = models.PositiveSmallIntegerField(default=7)
    horario_movimentacao_diaria = models.TimeField(default="03:00:00", help_text="Horário (servidor) em que o processamento diário/de fim de temporada deveria rodar — ver comando de management `processar_fim_temporada_liga`.")
    recompensas_ativas = models.BooleanField(default=True)
    formula_pontos = models.JSONField(
        default=dict, blank=True,
        help_text="Parâmetros da fórmula de pontuação: pontos_do_palpite = multiplicador_odd × odd (só se ganhou). {'multiplicador_odd': 10} é o padrão — quanto mais difícil o palpite (odd maior), mais pontos.",
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuração Global da Liga"
        verbose_name_plural = "Configuração Global da Liga"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def carregar(cls) -> "LigaConfigGlobal":
        return cls.objects.get_or_create(pk=1, defaults={"formula_pontos": {"multiplicador_odd": 10}})[0]

    def __str__(self) -> str:
        return "Configuração Global da Liga"


class LigaTemporadaStatus(models.TextChoices):
    PLANEJADA = "planejada", "Planejada"
    ATIVA = "ativa", "Ativa"
    ENCERRADA = "encerrada", "Encerrada"


class LigaTemporada(models.Model):
    """Um ciclo da Liga, com início/fim definidos. Só pode haver o processamento de fim de temporada (`services.processar_fim_temporada`) numa temporada `ativa`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    numero = models.PositiveIntegerField(unique=True)
    is_honorific = models.BooleanField(default=False, help_text='Pontuação recreativa 3/5, sem fichas ou prêmios econômicos.')
    data_inicio = models.DateTimeField()
    data_fim = models.DateTimeField()
    duracao_dias = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=10, choices=LigaTemporadaStatus.choices, default=LigaTemporadaStatus.ATIVA)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Temporada da Liga"
        verbose_name_plural = "Temporadas da Liga"
        ordering = ["-numero"]

    def __str__(self) -> str:
        return f"Temporada {self.numero}"


class LigaGrupoStatus(models.TextChoices):
    ATIVO = "ativo", "Ativo"
    ENCERRADO = "encerrado", "Encerrado"


class LigaGrupo(models.Model):
    """
    Um grupo concreto = temporada × divisão × escopo geográfico × número
    sequencial do grupo (quando uma região tem gente demais para um grupo
    só, abre-se o grupo 2, 3... — ver `services.obter_ou_criar_grupo`). Os
    campos `geo_*` ficam mais específicos quanto mais granular o nível da
    divisão (um grupo de divisão `bairro` preenche todos os 5; um grupo de
    divisão `nacional` não preenche nenhum).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    temporada = models.ForeignKey(LigaTemporada, on_delete=models.CASCADE, related_name="grupos")
    divisao = models.ForeignKey(LigaDivisao, on_delete=models.PROTECT, related_name="grupos")

    geo_pais = models.ForeignKey("geo.GeoPais", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_estado = models.ForeignKey("geo.GeoEstado", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_regional = models.ForeignKey("geo.GeoRegional", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_cidade = models.ForeignKey("geo.GeoCidade", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_bairro = models.ForeignKey("geo.GeoBairro", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    grupo_numero = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=LigaGrupoStatus.choices, default=LigaGrupoStatus.ATIVO)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Grupo da Liga"
        verbose_name_plural = "Grupos da Liga"
        constraints = [
            models.UniqueConstraint(
                fields=["temporada", "divisao", "geo_pais", "geo_estado", "geo_regional", "geo_cidade", "geo_bairro", "grupo_numero"],
                name="liga_grupo_escopo_unico",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nome_liga} #{self.grupo_numero} — {self.temporada}"

    @property
    def nome_liga(self) -> str:
        return nome_liga_completo(
            self.divisao.nivel, self.divisao.nome,
            geo_bairro=self.geo_bairro, geo_cidade=self.geo_cidade,
            geo_regional=self.geo_regional, geo_estado=self.geo_estado,
        )


class LigaMembroAtual(models.Model):
    """
    Posição ATUAL de um usuário na Liga — a "foto de agora", independente
    de temporada (é atualizada a cada movimentação). Separado de
    `LigaGrupoMembro` (que é o registro histórico de desempenho DENTRO de
    uma temporada específica) para consultas de "onde este usuário está
    hoje" não precisarem descobrir qual é a temporada ativa primeiro.
    """

    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, primary_key=True, related_name="posicao_liga")
    divisao = models.ForeignKey(LigaDivisao, on_delete=models.PROTECT, related_name="membros_atuais")
    grupo = models.ForeignKey(LigaGrupo, on_delete=models.SET_NULL, null=True, blank=True, related_name="membros_atuais")

    geo_pais = models.ForeignKey("geo.GeoPais", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_estado = models.ForeignKey("geo.GeoEstado", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_regional = models.ForeignKey("geo.GeoRegional", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_cidade = models.ForeignKey("geo.GeoCidade", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    geo_bairro = models.ForeignKey("geo.GeoBairro", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    ultimo_pontos = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Pontuação da última temporada em que participou — referência rápida sem precisar consultar o histórico.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Posição Atual na Liga"
        verbose_name_plural = "Posições Atuais na Liga"

    def __str__(self) -> str:
        return f"{self.user} — {self.nome_liga}"

    @property
    def nome_liga(self) -> str:
        return nome_liga_completo(
            self.divisao.nivel, self.divisao.nome,
            geo_bairro=self.geo_bairro, geo_cidade=self.geo_cidade,
            geo_regional=self.geo_regional, geo_estado=self.geo_estado,
        )


class LigaResultadoMovimentacao(models.TextChoices):
    PROMOVIDO = "promovido", "Promovido"
    REBAIXADO = "rebaixado", "Rebaixado"
    REBAIXADO_ORIGEM = "rebaixado_origem", "Rebaixado à origem"
    MANTIDO = "mantido", "Mantido"


class LigaGrupoMembro(models.Model):
    """Desempenho de UM usuário DENTRO de UM grupo, ao longo da temporada daquele grupo — a "tabela de classificação" propriamente dita."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    grupo = models.ForeignKey(LigaGrupo, on_delete=models.CASCADE, related_name="membros")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="participacoes_liga")

    pontos = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vitorias = models.PositiveIntegerField(default=0)
    derrotas = models.PositiveIntegerField(default=0)
    anuladas = models.PositiveIntegerField(default=0)
    total_previsoes = models.PositiveIntegerField(default=0)

    posicao = models.PositiveSmallIntegerField(blank=True, null=True, help_text="Posição final no grupo — preenchida só ao processar o fim da temporada.")
    resultado = models.CharField(max_length=20, choices=LigaResultadoMovimentacao.choices, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Membro do Grupo da Liga"
        verbose_name_plural = "Membros dos Grupos da Liga"
        ordering = ["-pontos"]
        constraints = [models.UniqueConstraint(fields=["grupo", "user"], name="liga_grupo_membro_unico")]

    def __str__(self) -> str:
        return f"{self.user} — {self.pontos} pts"


class LigaHistoricoMovimentacao(models.Model):
    """Registro histórico de UMA movimentação (promoção/rebaixamento) de um usuário entre divisões/grupos — auditoria e "linha do tempo" de carreira na Liga."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="historico_liga")
    temporada = models.ForeignKey(LigaTemporada, on_delete=models.CASCADE, related_name="movimentacoes")
    tipo = models.CharField(max_length=20, choices=[
        (LigaResultadoMovimentacao.PROMOVIDO, "Promovido"),
        (LigaResultadoMovimentacao.REBAIXADO, "Rebaixado"),
        (LigaResultadoMovimentacao.REBAIXADO_ORIGEM, "Rebaixado à origem"),
    ])

    divisao_origem = models.ForeignKey(LigaDivisao, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    divisao_destino = models.ForeignKey(LigaDivisao, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    grupo_origem = models.ForeignKey(LigaGrupo, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    grupo_destino = models.ForeignKey(LigaGrupo, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    posicao_final_origem = models.PositiveSmallIntegerField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Movimentação da Liga"
        verbose_name_plural = "Histórico de Movimentações da Liga"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_tipo_display()}"


class LigaTituloTipo(models.TextChoices):
    CAMPEAO = "campeao", "Campeão"
    VICE = "vice", "Vice-campeão"
    TERCEIRO = "terceiro", "Terceiro lugar"


class LigaTitulo(models.Model):
    """Um título conquistado por um usuário (1º/2º/3º lugar de um grupo, numa temporada)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="titulos_liga")
    temporada = models.ForeignKey(LigaTemporada, on_delete=models.CASCADE, related_name="titulos")
    grupo = models.ForeignKey(LigaGrupo, on_delete=models.CASCADE, related_name="titulos")
    divisao = models.ForeignKey(LigaDivisao, on_delete=models.PROTECT, related_name="titulos")
    tipo = models.CharField(max_length=10, choices=LigaTituloTipo.choices)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Título da Liga"
        verbose_name_plural = "Títulos da Liga"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user}: {self.get_tipo_display()} ({self.grupo})"


class LigaRecord(models.Model):
    """Um recorde pessoal do usuário na Liga (ex.: maior pontuação numa temporada só, mais temporadas seguidas promovido). `tipo` é texto livre — o catálogo de tipos de recorde é definido pela aplicação, não pelo banco."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="recordes_liga")
    tipo = models.CharField(max_length=50)
    valor = models.IntegerField(default=0)
    contexto = models.JSONField(blank=True, null=True, help_text="Detalhes extras do recorde (ex.: em qual temporada/grupo foi batido).")
    atingido_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Recorde da Liga"
        verbose_name_plural = "Recordes da Liga"
        constraints = [models.UniqueConstraint(fields=["user", "tipo"], name="liga_record_unico_por_tipo")]

    def __str__(self) -> str:
        return f"{self.user}: {self.tipo} = {self.valor}"


class LigaRecompensa(models.Model):
    """Faixa de premiação em Tackle por posição final numa divisão (ex.: posições 1-3 de qualquer grupo da divisão 'estadual' ganham 200 Tackle)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    divisao = models.ForeignKey(LigaDivisao, on_delete=models.CASCADE, related_name="recompensas")
    posicao_min = models.PositiveSmallIntegerField()
    posicao_max = models.PositiveSmallIntegerField()
    tackle_amount = models.PositiveIntegerField(default=0)
    gera_classificacao_continental = models.BooleanField(default=False, help_text="Marca simbólica de destaque máximo (ex.: campeão nacional) — só exibição/badge, não altera a mecânica da Liga.")
    ativo = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Recompensa da Liga"
        verbose_name_plural = "Recompensas da Liga"
        ordering = ["divisao", "posicao_min"]

    def __str__(self) -> str:
        return f"{self.divisao.nome}: {self.posicao_min}-{self.posicao_max} → {self.tackle_amount} Tackle"
