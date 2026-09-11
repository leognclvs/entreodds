"""
Hierarquia geográfica administrativa da plataforma: País → Estado → Regional
→ Cidade → Bairro.

Por que existe uma hierarquia geográfica própria, separada da tabela
`countries` (ver `apps.catalog`, usada só como lista de seleção em times e
competições)? Porque esta hierarquia tem um propósito completamente
diferente: é a base territorial da "Liga" (ver `apps.liga`), o sistema de
promoção/rebaixamento onde usuários competem dentro do próprio bairro e sobem
de divisão geográfica (bairro → cidade → regional → estadual → nacional)
conforme acertam palpites. Acoplar as duas coisas faria o simples toggle
"ativar/desativar um país no dropdown de times" interferir sem querer nas
regras da Liga.

Importante: "cidade" aqui é um agrupamento administrativo DA PLATAFORMA, não
necessariamente um município oficial do IBGE — pode ser uma região maior ou
menor, dependendo de como o admin organiza a Liga. O vínculo com municípios
reais (para exibição/busca) é feito manualmente via `GeoMunicipioBairro`.
"""

import uuid

from django.db import models


class StatusAtivoInativo(models.TextChoices):
    """
    Estado de um nó da hierarquia geográfica. Um nó `inativo` continua no
    banco (preserva o histórico de quem já jogou ali), mas some das opções
    oferecidas a novos usuários/nós filhos.
    """

    ATIVO = "ativo", "Ativo"
    INATIVO = "inativo", "Inativo"


class GeoNodeBase(models.Model):
    """
    Campos comuns a todo nível da hierarquia (país/estado/regional/cidade/
    bairro), extraídos para uma classe abstrata para não repetir a mesma
    definição de campo cinco vezes. Uma "classe abstrata" do Django não vira
    uma tabela própria no banco — cada subclasse concreta (GeoPais, GeoEstado
    etc.) ganha os campos daqui somados aos seus próprios.
    """

    #: UUID como chave primária (em vez do inteiro auto-incremento padrão do
    #: Django), replicando a convenção do banco original (Postgres/Supabase)
    #: e evitando expor "quantos registros existem" via IDs sequenciais numa
    #: API pública.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    nome = models.CharField(max_length=150, help_text="Nome de exibição deste nó geográfico.")

    codigo = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Sigla/código curto opcional (ex.: 'PR' para Paraná). Usado para evitar duplicatas dentro do mesmo pai.",
    )

    ordem = models.IntegerField(
        default=0,
        help_text="Posição de exibição em listas (menor número aparece primeiro).",
    )

    status = models.CharField(
        max_length=10,
        choices=StatusAtivoInativo.choices,
        default=StatusAtivoInativo.ATIVO,
        help_text="Nós inativos ficam ocultos de novas seleções, mas preservam o histórico já vinculado a eles.",
    )

    observacoes = models.TextField(blank=True, null=True, help_text="Notas administrativas livres (uso interno).")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["ordem", "nome"]

    def __str__(self) -> str:
        return self.nome


class GeoPais(GeoNodeBase):
    """Nível 1 da hierarquia: país. Ex.: Brasil."""

    #: Código único GLOBALMENTE (não há "pai" acima do país para restringir
    #: o escopo da unicidade, diferente dos demais níveis).
    codigo = models.CharField(max_length=50, unique=True, blank=True, null=True)

    class Meta(GeoNodeBase.Meta):
        verbose_name = "País (Liga)"
        verbose_name_plural = "Países (Liga)"


class GeoEstado(GeoNodeBase):
    """Nível 2: estado/província, sempre vinculado a um país."""

    pais = models.ForeignKey(
        GeoPais,
        on_delete=models.CASCADE,
        related_name="estados",
        help_text="País ao qual este estado pertence.",
    )

    class Meta(GeoNodeBase.Meta):
        verbose_name = "Estado (Liga)"
        verbose_name_plural = "Estados (Liga)"
        # Código único DENTRO do país (dois estados de países diferentes
        # podem compartilhar o mesmo código sem conflito).
        constraints = [
            models.UniqueConstraint(fields=["pais", "codigo"], name="geo_estado_unico_por_pais"),
        ]


class GeoRegional(GeoNodeBase):
    """Nível 3: agrupamento regional dentro de um estado (ex.: 'Regional Curitiba')."""

    estado = models.ForeignKey(
        GeoEstado,
        on_delete=models.CASCADE,
        related_name="regionais",
        help_text="Estado ao qual esta regional pertence.",
    )

    class Meta(GeoNodeBase.Meta):
        verbose_name = "Regional (Liga)"
        verbose_name_plural = "Regionais (Liga)"
        constraints = [
            models.UniqueConstraint(fields=["estado", "codigo"], name="geo_regional_unica_por_estado"),
        ]


class GeoCidade(GeoNodeBase):
    """
    Nível 4, exibido como "Microrregião": agrupamento administrativo da
    plataforma — não é necessariamente igual a uma cidade ou divisão
    municipal oficial (pode ser mais amplo, agrupando várias cidades — ver
    docstring do módulo). O nome do campo/model (`cidade`/`GeoCidade`) ficou
    como estava por baixo; só o rótulo mostrado pra staff/usuário mudou.
    """

    regional = models.ForeignKey(
        GeoRegional,
        on_delete=models.CASCADE,
        related_name="cidades",
        help_text="Regional à qual esta microrregião pertence.",
    )

    class Meta(GeoNodeBase.Meta):
        verbose_name = "Microrregião (Liga)"
        verbose_name_plural = "Microrregiões (Liga)"
        constraints = [
            models.UniqueConstraint(fields=["regional", "codigo"], name="geo_cidade_unica_por_regional"),
        ]


class GeoBairro(GeoNodeBase):
    """
    Nível 5 (folha da hierarquia), exibido como "Domicílio": é o nível mais
    granular — a divisão "bairro"/Domicílio da Liga (`apps.liga.LigaDivisao`)
    agrupa usuários exatamente por este campo, e é também o destino da
    origem geográfica permanente gravada em `apps.accounts.Profile`. Pode
    representar várias cidades, bairros reais ou regiões menores dentro de
    uma microrregião grande — não é um "bairro" literal.
    """

    cidade = models.ForeignKey(
        GeoCidade,
        on_delete=models.CASCADE,
        related_name="bairros",
        help_text="Microrregião à qual este domicílio pertence.",
    )

    class Meta(GeoNodeBase.Meta):
        verbose_name = "Domicílio (Liga)"
        verbose_name_plural = "Domicílios (Liga)"
        constraints = [
            models.UniqueConstraint(fields=["cidade", "codigo"], name="geo_bairro_unico_por_cidade"),
        ]


class GeoMunicipio(models.Model):
    """
    Município oficial (IBGE), usado SÓ para referência/exibição/busca — não
    participa de nenhuma regra da Liga diretamente. O vínculo com o(s)
    bairro(s) da plataforma que cobrem esse município é manual, feito pelo
    admin via `GeoMunicipioBairro`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    nome = models.CharField(max_length=150)

    uf = models.CharField(max_length=2, blank=True, null=True, help_text="Sigla da unidade federativa (ex.: 'SP').")

    ibge_codigo = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text="Código oficial do IBGE. Único quando preenchido (municípios sem código podem se repetir).",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Município"
        verbose_name_plural = "Municípios"
        ordering = ["nome"]
        constraints = [
            # Índice único "parcial": só entra em vigor quando ibge_codigo
            # não é nulo. Réplica exata do índice parcial Postgres original
            # (`WHERE ibge_codigo IS NOT NULL`) — permite múltiplos
            # municípios sem código, mas nunca dois com o mesmo código.
            models.UniqueConstraint(
                fields=["ibge_codigo"],
                condition=models.Q(ibge_codigo__isnull=False),
                name="geo_municipio_ibge_codigo_unico",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nome}/{self.uf}" if self.uf else self.nome


class GeoMunicipioBairro(models.Model):
    """
    Tabela de junção N:N entre município oficial e bairro da plataforma.

    Um único município real pode abranger vários bairros diferentes da
    plataforma (áreas grandes), e um único bairro da plataforma pode conter
    vários municípios reais (áreas pequenas/rurais agrupadas). A primeira
    versão desta tabela no projeto original era N:1 (um município só podia
    apontar pra um bairro) e foi corrigida para N:N depois, exatamente por
    esse motivo — mantemos aqui já na forma corrigida.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    municipio = models.ForeignKey(GeoMunicipio, on_delete=models.CASCADE, related_name="vinculos_bairro")
    bairro = models.ForeignKey(GeoBairro, on_delete=models.CASCADE, related_name="vinculos_municipio")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Vínculo Município ↔ Bairro"
        verbose_name_plural = "Vínculos Município ↔ Bairro"
        constraints = [
            # Impede duplicar o MESMO par (município, bairro), mas permite
            # livremente o mesmo município em bairros diferentes e vice-versa.
            models.UniqueConstraint(fields=["municipio", "bairro"], name="geo_municipio_bairro_par_unico"),
        ]

    def __str__(self) -> str:
        return f"{self.municipio.nome} ↔ {self.bairro.nome}"
