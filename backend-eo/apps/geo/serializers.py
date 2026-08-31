"""
Serializers do app `geo`.

Um "serializer" do Django REST Framework faz duas conversões, uma em cada
direção:

1. **Saída (model → JSON):** pega uma instância do model (um objeto Python
   vindo do banco) e converte em algo que dá para transformar em JSON
   (números, strings, listas, dicts).
2. **Entrada (JSON → model):** faz o caminho inverso — recebe dados vindos de
   uma requisição (POST/PUT/PATCH), valida (tipos corretos? campos
   obrigatórios presentes? respeitam as constraints do model, como
   `unique_together`?) e, se tudo estiver certo, sabe criar/atualizar a
   instância do model correspondente.

Usamos aqui `ModelSerializer`, que olha para o `model` indicado e gera
automaticamente um campo de serializer para cada campo do model — evita
reescrever manualmente "nome é CharField, ordem é IntegerField..." de novo,
já que o model já declarou isso tudo.
"""

from rest_framework import serializers

from .models import (
    GeoBairro,
    GeoCidade,
    GeoEstado,
    GeoMunicipio,
    GeoMunicipioBairro,
    GeoPais,
    GeoRegional,
)


class GeoPaisSerializer(serializers.ModelSerializer):
    class Meta:
        model = GeoPais
        fields = ["id", "nome", "codigo", "ordem", "status", "observacoes", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class GeoEstadoSerializer(serializers.ModelSerializer):
    # `pais_nome` é um campo "calculado" (não existe uma coluna `pais_nome`
    # no banco): `source="pais.nome"` diz ao DRF para navegar até o objeto
    # relacionado e pegar o atributo `.nome` dele. É só leitura
    # (`read_only=True`) porque não faz sentido "escrever" no nome do país
    # através deste serializer — só serve para o frontend não precisar fazer
    # uma segunda chamada à API pra descobrir o nome do país de cada estado.
    pais_nome = serializers.CharField(source="pais.nome", read_only=True)

    class Meta:
        model = GeoEstado
        fields = [
            "id", "pais", "pais_nome", "nome", "codigo", "ordem", "status",
            "observacoes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GeoRegionalSerializer(serializers.ModelSerializer):
    estado_nome = serializers.CharField(source="estado.nome", read_only=True)

    class Meta:
        model = GeoRegional
        fields = [
            "id", "estado", "estado_nome", "nome", "codigo", "ordem", "status",
            "observacoes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GeoCidadeSerializer(serializers.ModelSerializer):
    regional_nome = serializers.CharField(source="regional.nome", read_only=True)

    class Meta:
        model = GeoCidade
        fields = [
            "id", "regional", "regional_nome", "nome", "codigo", "ordem", "status",
            "observacoes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GeoBairroSerializer(serializers.ModelSerializer):
    cidade_nome = serializers.CharField(source="cidade.nome", read_only=True)

    class Meta:
        model = GeoBairro
        fields = [
            "id", "cidade", "cidade_nome", "nome", "codigo", "ordem", "status",
            "observacoes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GeoMunicipioSerializer(serializers.ModelSerializer):
    class Meta:
        model = GeoMunicipio
        fields = ["id", "nome", "uf", "ibge_codigo", "created_at"]
        read_only_fields = ["id", "created_at"]


class GeoMunicipioBairroSerializer(serializers.ModelSerializer):
    municipio_nome = serializers.CharField(source="municipio.nome", read_only=True)
    bairro_nome = serializers.CharField(source="bairro.nome", read_only=True)

    class Meta:
        model = GeoMunicipioBairro
        fields = ["id", "municipio", "municipio_nome", "bairro", "bairro_nome", "created_at"]
        read_only_fields = ["id", "created_at"]


class CriarBotsSerializer(serializers.Serializer):
    """Entrada+saída de `GeoBairroViewSet.criar_bots` — ver `apps.liga.services.criar_bots`."""

    quantidade = serializers.IntegerField(min_value=1, max_value=500, write_only=True)
    pontos_min = serializers.IntegerField(required=False, default=0, write_only=True)
    pontos_max = serializers.IntegerField(required=False, default=10, write_only=True)

    def save(self, **kwargs):
        from apps.liga.services import criar_bots

        return criar_bots(
            bairro=self.context["bairro"],
            quantidade=self.validated_data["quantidade"],
            pontos_min=self.validated_data["pontos_min"],
            pontos_max=self.validated_data["pontos_max"],
        )
