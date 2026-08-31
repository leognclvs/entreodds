"""
Camada de serviço do app `accounts`.

Reúne as regras de negócio que, no projeto original, viviam dentro de
funções/triggers do Postgres (`handle_new_user()`,
`definir_origem_geografica()`, `validate_invite_code()`). Colocamos essa
lógica aqui — funções Python simples, chamadas pelas views — em vez de
dentro de `models.py`, para manter os models focados só na estrutura dos
dados, e em vez de espalhada pelas views, para poder ser reutilizada (e
testada) independentemente de qual view a chama.
"""

import re
import unicodedata

from django.db import transaction
from django.utils import timezone

from .models import InviteLink, Profile, SiteConfig, User


def slugify_username(base: str) -> str:
    """
    Transforma um texto livre (o nome escolhido no cadastro) num slug
    minúsculo, só com letras ASCII/números/hífen — a base do username
    público. Réplica do trecho SQL:

        lower(regexp_replace(unaccent(nome), '[^a-zA-Z0-9]+', '-', 'g'))

    Passo a passo:
    1. `unicodedata.normalize("NFKD", base)` decompõe caracteres acentuados
       em (letra base + acento combinante) — ex.: "é" vira "e" + "´".
    2. `.encode("ascii", "ignore").decode()` descarta tudo que não é ASCII
       puro, ou seja, descarta os acentos combinantes sobrando do passo 1,
       resultando no texto "sem acento" (equivalente à extensão `unaccent`
       do Postgres usada no original).
    3. `re.sub(r"[^a-zA-Z0-9]+", "-", ...)` troca qualquer sequência de
       caracteres que não seja letra/número por um único hífen.
    4. `.strip("-")` remove hífens sobrando nas pontas.
    """
    sem_acento = unicodedata.normalize("NFKD", base or "").encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", sem_acento).strip("-").lower()
    return slug or "usuario"


def gerar_username_unico(nome_base: str) -> str:
    """
    Gera um `username` que ainda não existe em `Profile`, adicionando um
    sufixo numérico em caso de colisão ("joao", "joao-2", "joao-3", ...).
    Réplica do loop `WHILE EXISTS (...) LOOP ... END LOOP` do
    `handle_new_user()` original.
    """
    base = slugify_username(nome_base)
    candidato = base
    sufixo = 1
    while Profile.objects.filter(username=candidato).exists():
        sufixo += 1
        candidato = f"{base}-{sufixo}"
    return candidato


class CadastroInviteObrigatorioError(Exception):
    """Levantado quando o site exige um código de convite e nenhum foi enviado."""


class CadastroInviteInvalidoError(Exception):
    """Levantado quando o código de convite enviado não existe/expirou/esgotou os usos."""


@transaction.atomic
def register_user(*, email: str, password: str, name: str = "", invite_code: str | None = None) -> User:
    """
    Cria um novo usuário + seu perfil correspondente, numa única transação
    (`@transaction.atomic`: se qualquer passo falhar, TUDO é desfeito — nunca
    fica um `User` órfão sem `Profile`, ou vice-versa).

    Réplica o comportamento do trigger `handle_new_user()` original,
    incluindo o gate de convite:

    - Se `SiteConfig.config["registrationInviteOnly"]` é `True` **e** já
      existe pelo menos um administrador no sistema (equivalente a `EXISTS
      (SELECT 1 FROM admins)` no original — antes do primeiro admin existir,
      o cadastro nunca é bloqueado, senão ninguém conseguiria configurar o
      site do zero), então um `invite_code` válido é obrigatório.
    - O uso do convite é contabilizado (`uses_count += 1`) dentro da mesma
      transação da criação do usuário — se a criação do usuário falhar por
      qualquer motivo, o convite não é consumido.
    """
    config = SiteConfig.carregar().config
    invite_only = bool(config.get("registrationInviteOnly", False))
    existe_admin = User.objects.filter(is_staff=True).exists()

    invite: InviteLink | None = None
    if invite_only and existe_admin:
        if not invite_code:
            raise CadastroInviteObrigatorioError("Este site exige um código de convite para se cadastrar.")

        # select_for_update() trava a linha do convite até o fim da
        # transação — sem isso, duas requisições simultâneas usando o
        # ÚLTIMO uso disponível do mesmo convite poderiam ambas passar na
        # checagem "uses_count < max_uses" antes de qualquer uma delas
        # gravar o incremento (condição de corrida clássica).
        invite = (
            InviteLink.objects.select_for_update()
            .filter(code=invite_code)
            .first()
        )
        if invite is None or not invite.esta_valido():
            raise CadastroInviteInvalidoError("Código de convite inválido, expirado ou esgotado.")

    user = User.objects.create_user(email=email, password=password)

    username = gerar_username_unico(name or email.split("@")[0])
    Profile.objects.create(user=user, name=name or "", username=username)

    if invite is not None:
        invite.uses_count += 1
        invite.save(update_fields=["uses_count"])

    return user


def definir_origem_geografica(profile: Profile, bairro) -> None:
    """
    Define a origem geográfica (país/estado/regional/cidade/bairro) de um
    perfil, UMA ÚNICA VEZ — réplica da função SQL `definir_origem_geografica`
    + do trigger de imutabilidade `enforce_geo_origin_immutable`.

    Recebe só o `bairro` (o nó mais específico) e sobe a cadeia sozinho
    (bairro → cidade → regional → estado → país) através dos relacionamentos
    de FK — não precisa que o chamador passe os cinco IDs manualmente nem
    valide a consistência entre eles, porque a cadeia de FKs já garante que
    um bairro só pode apontar para uma cidade real, que só aponta para uma
    regional real, etc. (no original, essa validação de consistência era
    feita "na mão" com um JOIN, porque os 5 IDs vinham soltos do cliente).
    """
    from django.core.exceptions import ValidationError

    if profile.geo_bairro_id is not None:
        raise ValidationError("Origem geográfica já foi definida anteriormente e não pode ser alterada.")

    if bairro.status != "ativo" or bairro.cidade.status != "ativo" or bairro.cidade.regional.status != "ativo" \
            or bairro.cidade.regional.estado.status != "ativo" or bairro.cidade.regional.estado.pais.status != "ativo":
        raise ValidationError("Origem geográfica inválida: algum nível da hierarquia está inativo.")

    profile.geo_bairro = bairro
    profile.geo_cidade = bairro.cidade
    profile.geo_regional = bairro.cidade.regional
    profile.geo_estado = bairro.cidade.regional.estado
    profile.geo_pais = bairro.cidade.regional.estado.pais
    profile.geo_origem_definida_em = timezone.now()
    profile.save(update_fields=[
        "geo_bairro", "geo_cidade", "geo_regional", "geo_estado", "geo_pais", "geo_origem_definida_em",
    ])
