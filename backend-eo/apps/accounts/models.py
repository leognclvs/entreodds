"""
Models do app `accounts`.

No projeto original (Supabase), existiam duas tabelas separadas para "quem é
o usuário": `auth.users` (gerenciada pelo próprio Supabase Auth — email,
senha, tokens) e `public.profiles` (dados de exibição da aplicação — nome,
bio, avatar, username público), ligadas 1:1 pelo mesmo UUID. Reproduzimos
essa mesma separação de responsabilidades aqui, só que dentro do próprio
Django:

- `User`: o model de autenticação (login/senha/permissões) — equivalente a
  `auth.users`. É o model apontado por `AUTH_USER_MODEL` em `config/settings.py`.
- `Profile`: os dados públicos/de exibição — equivalente a `public.profiles`.
  Ligado a `User` por um `OneToOneField` cuja PRÓPRIA chave primária é o
  usuário (`user = OneToOneField(..., primary_key=True)`), exatamente como
  `profiles.id REFERENCES auth.users(id)` no original: não existe um "id de
  perfil" separado do "id de usuário", são o mesmo valor.

Separar assim (em vez de colocar tudo num único model de usuário) mantém o
model de autenticação enxuto e deixa claro, na leitura do código, quais
campos são "identidade/segurança" (User) e quais são "conteúdo público"
(Profile) — a mesma distinção que o RLS do projeto original reforçava com
políticas diferentes para cada tabela.
"""

import uuid

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """
    Usuário do sistema — identidade de autenticação (login/senha) e
    permissões. NÃO guarda dados de exibição (nome, bio, avatar); isso é
    responsabilidade de `Profile`, criado automaticamente logo após o
    cadastro (ver `services.register_user`).

    Herda de duas classes do Django, cada uma contribuindo uma parte:

    - `AbstractBaseUser`: dá a infraestrutura mínima de autenticação —
      campo `password` (já armazenado como hash), `last_login`, e os
      métodos `set_password()`/`check_password()`. NÃO inclui campo de
      username nem permissões — é a base "crua", sem o `username` que o
      `django.contrib.auth.models.AbstractUser` traria (não queremos esse
      campo aqui: o "nome de usuário público" mora em `Profile.username`,
      não neste model).
    - `PermissionsMixin`: adiciona `is_superuser`, `groups`,
      `user_permissions` e os métodos `has_perm()`/`has_module_perms()` —
      o sistema de permissões granulares do Django (não usamos permissões
      por objeto neste projeto, mas o mixin também é o que faz
      `is_superuser=True` liberar geral no /admin/, então mantemos).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Identificador único do usuário, igual em espírito ao id de auth.users do projeto original.",
    )

    email = models.EmailField(
        unique=True,
        help_text="Endereço de email — é o que o usuário usa para logar (não existe campo de username aqui).",
    )

    #: Controla se o usuário PODE logar. `False` é usado para "desativar"
    #: uma conta sem apagar o histórico associado a ela (apostas, palpites,
    #: comentários) — apagar de verdade quebraria todas as chaves
    #: estrangeiras que apontam para este usuário.
    is_active = models.BooleanField(default=True)

    #: Equivalente direto ao `is_admin()` do projeto original (que consultava
    #: a tabela `admins`). Em vez de recriar essa tabela separada, usamos o
    #: flag nativo do Django: `is_staff=True` dá acesso ao /admin/ E é o que
    #: as permissões da API (`apps.core.permissions.IsStaffOrReadOnly`)
    #: checam para liberar escrita em conteúdo administrativo.
    is_staff = models.BooleanField(
        default=False,
        help_text="Marca o usuário como administrador (substitui a tabela 'admins' do projeto original).",
    )

    date_joined = models.DateTimeField(auto_now_add=True)

    # Diz ao Django "para autenticar, peça email+senha" (em vez do padrão
    # username+senha). REQUIRED_FIELDS é a lista de campos extras exigidos
    # pelo comando `createsuperuser` além do USERNAME_FIELD e da senha — como
    # não temos mais nenhum campo obrigatório em User, fica vazia.
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.email


class ProfileVisibility(models.TextChoices):
    """
    Quem pode ver o perfil público de um usuário. Réplica exata dos valores
    aceitos pela constraint `profiles_visibility_check` do banco original.
    """

    PUBLIC = "public", "Público (qualquer pessoa)"
    MEMBERS = "members", "Só usuários logados"
    PRIVATE = "private", "Privado (só o próprio usuário)"


class Profile(models.Model):
    """
    Dados públicos/de exibição de um usuário. Ver docstring do módulo para o
    porquê de existir separado de `User`.
    """

    #: A MESMA chave primária do usuário — não existe um id de perfil
    #: independente. `primary_key=True` num OneToOneField é o jeito Django
    #: de dizer "esta tabela COMPARTILHA a chave primária da tabela
    #: relacionada", equivalente a `profiles.id REFERENCES auth.users(id)`
    #: no original (onde profiles.id não é gerado sozinho — é sempre igual
    #: ao id do usuário correspondente).
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="profile",
        help_text="Usuário dono deste perfil. Apagar o usuário apaga o perfil junto (CASCADE).",
    )

    name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Nome de exibição escolhido no cadastro (pode ser alterado livremente).",
    )

    username = models.CharField(
        max_length=50,
        unique=True,
        help_text=(
            "Identificador público único (ex.: usado em URLs de perfil, @menções). Gerado "
            "automaticamente a partir do nome no cadastro (ver services.gerar_username_unico) "
            "e pode ser editado pelo próprio usuário depois, desde que continue único."
        ),
    )

    bio = models.TextField(blank=True, null=True, help_text="Biografia curta, opcional.")

    avatar = models.ImageField(
        upload_to="avatars/",
        blank=True,
        null=True,
        help_text="Foto de perfil. Campo de arquivo (não URL) — o Django serve o caminho completo via MEDIA_URL.",
    )

    banner = models.ImageField(
        upload_to="banners/",
        blank=True,
        null=True,
        help_text="Imagem de capa exibida no topo do perfil público.",
    )

    country = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="País do usuário, texto livre (não é uma chave estrangeira — igual ao campo original).",
    )

    #: Dicionário livre de redes sociais (ex.: {"twitter": "...", "instagram": "..."}).
    #: Usar JSONField em vez de colunas fixas (twitter_url, instagram_url...)
    #: evita uma migração de banco toda vez que uma rede social nova é
    #: suportada — o preço é perder a validação estrutural que colunas
    #: fixas dariam, então a validação de formato fica a cargo do serializer.
    social_links = models.JSONField(default=dict, blank=True)

    visibility = models.CharField(
        max_length=10,
        choices=ProfileVisibility.choices,
        default=ProfileVisibility.PUBLIC,
    )

    # ── Origem geográfica permanente (usada pela Liga, ver apps.liga) ──────
    # `on_delete=PROTECT`: impede apagar um nó geográfico enquanto algum
    # perfil ainda referencia ele — mesmo comportamento do Postgres original
    # (a FK não tinha `ON DELETE CASCADE`/`SET NULL` explícito, então o
    # padrão do Postgres é bloquear o DELETE nesse caso).
    geo_pais = models.ForeignKey("geo.GeoPais", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    geo_estado = models.ForeignKey("geo.GeoEstado", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    geo_regional = models.ForeignKey("geo.GeoRegional", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    geo_cidade = models.ForeignKey("geo.GeoCidade", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    geo_bairro = models.ForeignKey(
        "geo.GeoBairro",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="perfis",
        help_text="Bairro de origem — base da posição inicial do usuário na Liga geográfica.",
    )

    geo_origem_definida_em = models.DateTimeField(
        null=True,
        blank=True,
        help_text=(
            "Quando a origem geográfica foi definida. É PERMANENTE: uma vez definida (este campo "
            "deixa de ser nulo), não pode mais ser alterada — ver services.definir_origem_geografica, "
            "que é o único caminho suportado para preencher os campos geo_* acima."
        ),
    )

    #: Marca perfis "de robô" — usados pela Liga para preencher grupos
    #: geográficos vazios (bairros com poucos usuários reais). Nunca fazem
    #: login de verdade (senha inutilizável) e são excluídos de rankings
    #: públicos voltados para humanos, quando fizer sentido.
    is_bot = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Perfil"
        verbose_name_plural = "Perfis"
        ordering = ["username"]

    def __str__(self) -> str:
        return f"@{self.username}"


def gerar_codigo_convite() -> str:
    """
    Gera um código curto e razoavelmente imprevisível para um link de
    convite (ex.: "a3f9c1e02b7d"). Réplica do
    `substr(md5(random()::text || clock_timestamp()::text), 1, 12)` do SQL
    original — troca "md5 de valores aleatórios" por `secrets.token_hex`,
    que é a forma recomendada em Python de gerar tokens imprevisíveis
    (usa uma fonte de aleatoriedade adequada para segurança, ao contrário de
    `random`).
    """
    import secrets

    return secrets.token_hex(6)  # 6 bytes = 12 caracteres hexadecimais


class InviteLink(models.Model):
    """
    Link de convite para cadastro fechado. Quando
    `SiteConfig.config["registrationInviteOnly"]` é `True`, um novo cadastro
    só é aceito se vier acompanhado de um `code` válido — ver
    `services.register_user`, que reproduz a checagem que no original vivia
    dentro do trigger `handle_new_user()`.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    code = models.CharField(max_length=32, unique=True, default=gerar_codigo_convite)

    label = models.CharField(
        max_length=150, blank=True, null=True, help_text="Rótulo interno para identificar o convite (ex.: 'Beta fechado - grupo 1')."
    )

    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="invites_created"
    )

    max_uses = models.PositiveIntegerField(
        null=True, blank=True, help_text="Limite de usos. Deixe em branco para ilimitado."
    )

    uses_count = models.PositiveIntegerField(default=0, help_text="Quantas vezes este código já foi usado.")

    active = models.BooleanField(default=True)

    expires_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Link de Convite"
        verbose_name_plural = "Links de Convite"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.label or self.code

    def esta_valido(self) -> bool:
        """
        Réplica exata da função SQL `validate_invite_code()`: o convite
        precisa estar ativo, não ter expirado (ou não ter data de expiração)
        e ainda ter usos disponíveis (ou não ter limite de usos).
        """
        from django.utils import timezone

        if not self.active:
            return False
        if self.expires_at is not None and self.expires_at <= timezone.now():
            return False
        if self.max_uses is not None and self.uses_count >= self.max_uses:
            return False
        return True


# Configuração padrão usada quando a linha singleton de SiteConfig ainda não
# existe (primeiro acesso ao sistema). Espelha o seed do banco original.
DEFAULT_SITE_CONFIG = {
    "siteName": "Entre Odds",
    "institutionalText": (
        "Entre Odds é um editorial independente dedicado a análises profundas de futebol, "
        "estatísticas avançadas, probabilidades e mercados de aposta."
    ),
    "followedCompetitions": [
        "Brasileirão Série A", "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
    ],
    "categories": ["Notícias", "Análises", "Estatísticas", "Odds"],
    "maintenanceMode": False,
    "registrationInviteOnly": False,
    # Pesos/limiares da fórmula de reputação (ver `apps.social.services.
    # calcular_reputacao_config`) — chaves em snake_case de propósito,
    # réplica exata do `site_config` original (as demais chaves acima são
    # camelCase porque o resto do schema original também é).
    "reputation_weights": {"roi": 0.35, "odds": 0.15, "consistency": 0.20, "tenure": 0.05, "recent": 0.25},
    "reputation_min_predictions": 20,
    "reputation_thresholds": {
        "bronze": 0, "prata": 15, "ouro": 30, "platina": 45,
        "diamante": 60, "mestre": 70, "elite": 80, "lendario": 90,
    },
}


class SiteConfig(models.Model):
    """
    Configuração global do site, guardada como uma única linha ("padrão
    singleton": a tabela sempre tem exatamente 1 registro, com `id` fixo em
    1). Usar um blob JSON (`config`) em vez de uma coluna por configuração
    permite adicionar/remover chaves de config sem migração de banco — o
    mesmo trade-off de `Profile.social_links`.
    """

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    config = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuração do Site"
        verbose_name_plural = "Configuração do Site"

    def save(self, *args, **kwargs):
        # Força SEMPRE gravar na mesma linha (pk=1), não importa o que o
        # código que chamou `.save()` tenha passado — é isso que garante o
        # padrão singleton (impossível existir uma segunda linha).
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def carregar(cls) -> "SiteConfig":
        """Busca a config global, criando-a com os valores padrão se for o primeiro acesso."""
        obj, _created = cls.objects.get_or_create(pk=1, defaults={"config": DEFAULT_SITE_CONFIG})
        return obj

    def __str__(self) -> str:
        return "Configuração do Site"


class SiteFlag(models.Model):
    """
    Tabela genérica de flags booleanas simples (chave → valor), de leitura
    pública. Diferente de `SiteConfig` (um blob JSON só, para configurações
    "de conteúdo"), esta tabela guarda estados operacionais pontuais que
    fazem sentido consultar individualmente — no original, por exemplo,
    `admin_setup_done` (se o primeiro admin já foi configurado).

    Nota de design: com `is_staff` substituindo a tabela `admins` (ver
    `User.is_staff`), o estado "existe algum admin?" agora é consultado
    diretamente (`User.objects.filter(is_staff=True).exists()`) em vez de
    precisar de uma flag cacheada — mas a tabela continua aqui, genérica,
    para qualquer outro flag operacional futuro que só precise ser um
    booleano simples e público.
    """

    key = models.CharField(max_length=100, primary_key=True)
    value = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Flag do Site"
        verbose_name_plural = "Flags do Site"
        ordering = ["key"]

    def __str__(self) -> str:
        return f"{self.key} = {self.value}"
