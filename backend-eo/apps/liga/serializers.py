from rest_framework import serializers

from .models import (
    LigaConfigGlobal,
    LigaDivisao,
    LigaDivisaoConfig,
    LigaGrupo,
    LigaGrupoMembro,
    LigaHistoricoMovimentacao,
    LigaMembroAtual,
    LigaRecompensa,
    LigaRecord,
    LigaTemporada,
    LigaTitulo,
)


class LigaDivisaoConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaDivisaoConfig
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class LigaDivisaoSerializer(serializers.ModelSerializer):
    config = LigaDivisaoConfigSerializer(read_only=True)

    class Meta:
        model = LigaDivisao
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class LigaConfigGlobalSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaConfigGlobal
        fields = "__all__"
        read_only_fields = ["updated_at"]


class LigaTemporadaSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaTemporada
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class LigaGrupoSerializer(serializers.ModelSerializer):
    divisao_nome = serializers.CharField(source="divisao.nome", read_only=True)
    nome_liga = serializers.CharField(read_only=True)

    class Meta:
        model = LigaGrupo
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class LigaGrupoMembroSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = LigaGrupoMembro
        fields = "__all__"
        read_only_fields = [f.name for f in LigaGrupoMembro._meta.fields if f.name != "id"]  # só calculado — nunca editável via API


class LigaMembroAtualSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)
    divisao_nome = serializers.CharField(source="divisao.nome", read_only=True)
    nome_liga = serializers.CharField(read_only=True)

    class Meta:
        model = LigaMembroAtual
        fields = "__all__"
        read_only_fields = [f.name for f in LigaMembroAtual._meta.fields]


class LigaHistoricoMovimentacaoSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaHistoricoMovimentacao
        fields = "__all__"
        read_only_fields = [f.name for f in LigaHistoricoMovimentacao._meta.fields if f.name != "id"]


class LigaTituloSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = LigaTitulo
        fields = "__all__"
        read_only_fields = [f.name for f in LigaTitulo._meta.fields if f.name != "id"]


class LigaRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaRecord
        fields = "__all__"
        read_only_fields = ["id", "atingido_em"]


class LigaRecompensaSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigaRecompensa
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class ProcessarFimTemporadaSerializer(serializers.Serializer):
    """Resposta de `views.ProcessarFimTemporadaView` — sem campos de entrada, a temporada vem da URL."""

    grupos_processados = serializers.IntegerField()
    recompensas = serializers.IntegerField()
