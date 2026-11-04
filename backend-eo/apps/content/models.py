"""
Models do app `content`: o editorial do site — autores (jornalistas/analistas
que escrevem para o EntreOdds, DIFERENTE de `apps.catalog.Player`, que são
jogadores de futebol) e os artigos publicados.

Nota sobre campos de "lista" (tags, times citados, notas táticas): o schema
original (Postgres) usa `text[]` (array nativo). SQLite não tem um tipo de
array nativo, e mesmo o Postgres real que este projeto usaria em produção
não precisa estritamente de um array tipado aqui — trocamos por
`JSONField` guardando uma lista de strings (`["tag1", "tag2"]`). Isso mantém
o campo 100% funcional em QUALQUER banco suportado pelo Django (SQLite,
Postgres, MySQL...), ao custo de perder a validação "isso é uma coluna de
texto" a nível de banco — validamos o formato (lista de strings) no
serializer em vez disso.
"""

import uuid

from django.db import models

from .utils import slug_competicao


class AuthorStatus(models.TextChoices):
    ATIVO = "ativo", "Ativo"
    INATIVO = "inativo", "Inativo"


class Author(models.Model):
    """
    Autor editorial: quem ASSINA os artigos do site. Não tem nenhuma relação
    com contas de usuário (`apps.accounts.User`) — um autor pode existir só
    como um "cartão de crédito" editorial (nome + bio + redes sociais), sem
    nunca ter feito login no sistema. Se um dia um autor também precisar
    logar para escrever os próprios artigos, o caminho natural é adicionar
    um `ForeignKey` opcional para `User` aqui, não fundir os dois models.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=150)
    role = models.CharField(max_length=100, blank=True, default="", help_text="Cargo/função editorial (ex.: 'Analista de Odds').")
    bio = models.TextField(blank=True, default="")
    avatar = models.ImageField(upload_to="authors/", blank=True, null=True)

    # Redes sociais/contato — colunas fixas (não JSONField) porque a lista é
    # pequena, estável e cada uma tem semântica própria (diferente de
    # `Profile.social_links`, que é aberto a qualquer rede que apareça).
    twitter = models.CharField(max_length=100, blank=True, null=True)
    linkedin = models.CharField(max_length=100, blank=True, null=True)
    instagram = models.CharField(max_length=100, blank=True, null=True)
    github = models.CharField(max_length=100, blank=True, null=True)
    website = models.URLField(blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    status = models.CharField(max_length=10, choices=AuthorStatus.choices, default=AuthorStatus.ATIVO)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Autor"
        verbose_name_plural = "Autores"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ArticleCategory(models.TextChoices):
    """
    Categorias editoriais. Os valores espelham `SiteConfig`'s
    `config["categories"]` padrão (Notícias/Análises/Estatísticas/Odds) —
    mantidas como choices fixas aqui (em vez de uma tabela própria) porque,
    diferente das categorias de produto de uma loja, o conjunto de seções
    editoriais de um site de notícias muda raramente.
    """

    NOTICIA = "noticia", "Notícia"
    ANALISE = "analise", "Análise"
    ESTATISTICAS = "estatisticas", "Estatísticas"
    ODDS = "odds", "Odds"


class ArticleStatus(models.TextChoices):
    RASCUNHO = "rascunho", "Rascunho"
    PUBLICADO = "publicado", "Publicado"
    ARQUIVADO = "arquivado", "Arquivado"


class Article(models.Model):
    """
    Um artigo/matéria do editorial. Cobre desde uma notícia simples até uma
    "prévia de jogo" completa com projeção estatística — por isso os campos
    mais "de análise" (confidence_level, game_projection, metrics...) são
    opcionais: um artigo de notícia comum simplesmente não os preenche.
    """

    is_premium = models.BooleanField(default=False, help_text='Análise exclusiva para assinantes; resumo permanece público.')

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    slug = models.SlugField(max_length=220, unique=True, help_text="Identificador amigável usado na URL do artigo.")

    title = models.CharField(max_length=250, blank=True, default="")
    subtitle = models.CharField(max_length=300, blank=True, default="")
    summary = models.TextField(blank=True, default="", help_text="Resumo curto, usado em cards/listagens.")
    content = models.TextField(blank=True, default="", help_text="Corpo do artigo (Markdown, renderizado no frontend).")

    # `author` (texto livre) coexiste com `author_fk` (FK estruturada) de
    # propósito, replicando a evolução real do schema original: o campo de
    # texto veio primeiro (nome do autor digitado à mão) e o FK foi
    # adicionado depois, SEM migrar os artigos antigos — então mantemos os
    # dois: `author` como nome de exibição "congelado" (não quebra se o
    # Author correspondente for apagado) e `author_fk` como o vínculo
    # estruturado de verdade, usado por telas novas.
    author = models.CharField(max_length=150, blank=True, default="")
    author_bio = models.TextField(blank=True, null=True)
    author_fk = models.ForeignKey(
        Author,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="artigos",
        db_column="author_id",
        help_text="Vínculo estruturado com o autor (opcional, para retrocompatibilidade com artigos antigos).",
    )

    category = models.CharField(max_length=20, choices=ArticleCategory.choices, default=ArticleCategory.NOTICIA)
    competition = models.CharField(max_length=150, blank=True, default="", help_text="Competição relacionada, texto livre (ex.: 'Brasileirão Série A').")

    # Numeração amigável usada na URL pública `football/{categoria}/
    # {competicao}/{n}` (só Notícia/Análise — ver `save()`). Atribuída UMA
    # vez, na criação, e nunca recalculada depois — mudar a competição de um
    # artigo publicado não deve quebrar links já compartilhados. `None`
    # para as demais categorias (Estatísticas/Odds continuam acessíveis só
    # por `/artigo/{slug}`).
    sequence_number = models.PositiveIntegerField(
        null=True, blank=True, editable=False,
        help_text="Número sequencial dentro de (categoria, competição) — gerado automaticamente, usado na URL amigável.",
    )

    tags = models.JSONField(default=list, blank=True, help_text="Lista de strings, ex.: [\"mercado\", \"value-bet\"].")
    teams = models.JSONField(default=list, blank=True, help_text="Nomes dos times citados no artigo (lista de strings).")

    published_at = models.DateTimeField()
    read_time = models.PositiveIntegerField(default=5, help_text="Tempo estimado de leitura, em minutos.")
    featured = models.BooleanField(default=False, help_text="Se true, aparece em destaque na home.")
    status = models.CharField(max_length=12, choices=ArticleStatus.choices, default=ArticleStatus.RASCUNHO)

    image = models.ImageField(upload_to="articles/", blank=True, null=True)

    # ── Campos de análise/previsão (opcionais — só preenchidos em artigos
    #    do tipo "prévia de jogo") ──
    confidence_level = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Nível de confiança da análise (0-100), quando aplicável."
    )
    metrics = models.JSONField(default=dict, blank=True, help_text="Métricas livres usadas na matéria (dict aberto).")
    game_projection = models.JSONField(null=True, blank=True, help_text="Projeção estruturada do confronto, quando o artigo é uma prévia de jogo.")
    tactical_notes = models.JSONField(null=True, blank=True, help_text="Lista de observações táticas (lista de strings).")
    recent_form = models.JSONField(null=True, blank=True, help_text="Forma recente dos times citados (dict aberto).")
    market_analysis = models.JSONField(null=True, blank=True, help_text="Análise de mercado/odds relacionada ao artigo (dict aberto).")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Artigo"
        verbose_name_plural = "Artigos"
        ordering = ["-published_at"]
        indexes = [models.Index(fields=["status", "published_at"])]

    def save(self, *args, **kwargs):
        if self.sequence_number is None and self.category in (ArticleCategory.NOTICIA, ArticleCategory.ANALISE):
            alvo = slug_competicao(self.competition)
            existentes = Article.objects.filter(category=self.category).exclude(pk=self.pk).values_list("competition", "sequence_number")
            maior = max((num for comp, num in existentes if num and slug_competicao(comp) == alvo), default=0)
            self.sequence_number = maior + 1
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.title or self.slug


class SavedPost(models.Model):
    """
    "Salvar para ler depois". Guarda uma cópia (`article_title`,
    `article_image_url`) dos dados de exibição do artigo no momento em que
    foi salvo — chamado de "desnormalização" — para a lista de salvos do
    usuário renderizar sem precisar buscar o `Article` de novo a cada item
    (e continuar mostrando algo razoável mesmo se o artigo original for
    apagado depois).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="posts_salvos")
    article_slug = models.SlugField(max_length=220)
    article_title = models.CharField(max_length=250, blank=True, default="")
    article_image_url = models.URLField(blank=True, null=True)
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Artigo Salvo"
        verbose_name_plural = "Artigos Salvos"
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "article_slug"], name="saved_post_unico_por_usuario"),
        ]

    def __str__(self) -> str:
        return f"{self.user} → {self.article_slug}"
