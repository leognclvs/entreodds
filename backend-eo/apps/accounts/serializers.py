"""Serializers do app `accounts`."""

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.geo.models import GeoBairro

from .models import InviteLink, Profile, SiteConfig, SiteFlag, User
from .services import (
    CadastroInviteInvalidoError,
    CadastroInviteObrigatorioError,
    definir_origem_geografica,
)
from .services import register_user as register_user_service


class UserPublicoSerializer(serializers.ModelSerializer):
    """
    Representação MÍNIMA de um usuário, usada quando ele aparece "embutido"
    dentro de outro recurso (ex.: `created_by` de um bolão). Nunca inclui
    `email` nem qualquer dado sensível — só o suficiente pra exibir um link
    de perfil.
    """

    username = serializers.CharField(source="profile.username", read_only=True)
    name = serializers.CharField(source="profile.name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "name"]


class RegisterSerializer(serializers.Serializer):
    """
    Serializer de ENTRADA para o endpoint de cadastro. Não é um
    `ModelSerializer` porque não mapeia 1:1 para um único model — ele recebe
    dados que viram um `User` E um `Profile` de uma vez (através de
    `services.register_user`), então declaramos os campos manualmente.
    """

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    name = serializers.CharField(required=False, allow_blank=True, default="")
    invite_code = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Já existe uma conta com este email.")
        return value

    def validate_password(self, value):
        # Reaproveita os validadores configurados em AUTH_PASSWORD_VALIDATORS
        # (tamanho mínimo, não ser senha comum, etc.) — a mesma regra usada
        # pelo `createsuperuser` e pelo fluxo de troca de senha do admin.
        validate_password(value)
        return value

    def create(self, validated_data):
        try:
            return register_user_service(
                email=validated_data["email"],
                password=validated_data["password"],
                name=validated_data.get("name", ""),
                invite_code=validated_data.get("invite_code") or None,
            )
        except (CadastroInviteObrigatorioError, CadastroInviteInvalidoError) as exc:
            # Converte a exceção de domínio (services.py) numa
            # ValidationError do DRF, que a view transforma automaticamente
            # numa resposta 400 com a mensagem de erro.
            raise serializers.ValidationError({"invite_code": str(exc)}) from exc


class ChangePasswordSerializer(serializers.Serializer):
    """
    Entrada de `views.ChangePasswordView` — troca de senha pelo próprio
    usuário logado, exigindo a senha atual (equivalente ao reautenticar
    antes de trocar, mesmo espírito de fluxos de "alterar senha" comuns:
    evita que uma sessão esquecida aberta em um computador compartilhado
    baste para sequestrar a conta).
    """

    current_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Senha atual incorreta.")
        return value

    def validate_new_password(self, value):
        validate_password(value, user=self.context["request"].user)
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)

    def validate(self, attrs):
        from apps.core.promotion_policy import validate_no_betting_promotion
        for field in ('name', 'bio', 'social_links'):
            validate_no_betting_promotion(attrs.get(field))
        return attrs

    def to_representation(self, instance):
        from apps.core.promotion_policy import contains_betting_promotion
        data = super().to_representation(instance)
        if contains_betting_promotion(data.get('bio')):
            data['bio'] = ''
        data['social_links'] = {key: value for key, value in (data.get('social_links') or {}).items() if not contains_betting_promotion(value)}
        return data

    class Meta:
        model = Profile
        fields = [
            "user", "email", "name", "username", "bio", "avatar", "banner", "country",
            "social_links", "visibility", "geo_pais", "geo_estado", "geo_regional",
            "geo_cidade", "geo_bairro", "geo_origem_definida_em", "is_bot", "created_at",
        ]
        read_only_fields = [
            "user", "email", "geo_pais", "geo_estado", "geo_regional", "geo_cidade",
            "geo_bairro", "geo_origem_definida_em", "is_bot", "created_at",
        ]


class DefinirOrigemGeograficaSerializer(serializers.Serializer):
    """
    Entrada da action `ProfileViewSet.definir_origem` — só pede o bairro
    (nó mais específico); o restante da cadeia (cidade/regional/estado/país)
    é resolvido automaticamente a partir dele em `services.definir_origem_geografica`.
    """

    bairro_id = serializers.PrimaryKeyRelatedField(queryset=GeoBairro.objects.all())

    def save(self, **kwargs):
        # definir_origem_geografica levanta django.core.exceptions.ValidationError em caso de
        # erro (ex.: origem já definida antes) — convertida automaticamente em 400 pelo
        # exception handler global (ver apps/core/exceptions.py), não precisa de try/except aqui.
        profile: Profile = self.context["profile"]
        definir_origem_geografica(profile, self.validated_data["bairro_id"])
        return profile


class InviteLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = InviteLink
        fields = [
            "id", "code", "label", "created_by", "max_uses", "uses_count",
            "active", "expires_at", "created_at",
        ]
        read_only_fields = ["id", "code", "created_by", "uses_count", "created_at"]


class SiteConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteConfig
        fields = ["config", "updated_at"]
        read_only_fields = ["updated_at"]


class SiteFlagSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteFlag
        fields = ["key", "value"]


class InviteValidoSerializer(serializers.Serializer):
    """Resposta de `views.ValidateInviteCodeView` — só um booleano, nunca os dados do convite (ver docstring da view)."""

    valid = serializers.BooleanField()
