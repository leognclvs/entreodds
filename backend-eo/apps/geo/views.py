"""
Views (ViewSets) do app `geo`.

Um `ModelViewSet` do DRF é uma classe que, sozinha, já implementa as cinco
operações de um CRUD REST completo para um model:

    GET    /recurso/       → list()    (lista, paginada)
    POST   /recurso/       → create()
    GET    /recurso/{id}/  → retrieve()
    PUT    /recurso/{id}/  → update()
    PATCH  /recurso/{id}/  → partial_update()
    DELETE /recurso/{id}/  → destroy()

Não precisamos escrever cada uma dessas manualmente — basta apontar o
`queryset` (de onde vêm os dados) e o `serializer_class` (como converter
esses dados de/para JSON), e opcionalmente customizar o resto.

Todos os ViewSets deste app usam `IsStaffOrReadOnly` (ver
`apps.core.permissions`): qualquer pessoa pode consultar a hierarquia
geográfica (necessário, por exemplo, para o usuário escolher seu bairro de
origem no cadastro), mas só a equipe (staff) pode criar/editar/apagar nós —
mesmo padrão de RLS do banco original (`_select_all` público,
`_insert/update/delete_admin` restrito).
"""

from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from .models import (
    GeoBairro,
    GeoCidade,
    GeoEstado,
    GeoMunicipio,
    GeoMunicipioBairro,
    GeoPais,
    GeoRegional,
)
from .serializers import (
    CriarBotsSerializer,
    GeoBairroSerializer,
    GeoCidadeSerializer,
    GeoEstadoSerializer,
    GeoMunicipioBairroSerializer,
    GeoMunicipioSerializer,
    GeoPaisSerializer,
    GeoRegionalSerializer,
)


class GeoPaisViewSet(ModelViewSet):
    queryset = GeoPais.objects.all()
    serializer_class = GeoPaisSerializer
    permission_classes = [IsStaffOrReadOnly]
    # Habilita `?search=brasil` (busca textual) e `?ordering=nome` (reordena
    # a lista) usando os filtros globais configurados em REST_FRAMEWORK.
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "ordem", "created_at"]
    filterset_fields = ["status"]


class GeoEstadoViewSet(ModelViewSet):
    # `select_related("pais")` faz o Django buscar o país junto, num único
    # JOIN SQL, em vez de uma query extra por linha ao serializar
    # `pais_nome` — evita o problema clássico de performance "N+1 queries"
    # (1 query pra listar estados + N queries, uma por estado, pra buscar o
    # país de cada um).
    queryset = GeoEstado.objects.select_related("pais").all()
    serializer_class = GeoEstadoSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "ordem", "created_at"]
    filterset_fields = ["pais", "status"]


class GeoRegionalViewSet(ModelViewSet):
    queryset = GeoRegional.objects.select_related("estado", "estado__pais").all()
    serializer_class = GeoRegionalSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "ordem", "created_at"]
    filterset_fields = ["estado", "status"]


class GeoCidadeViewSet(ModelViewSet):
    queryset = GeoCidade.objects.select_related("regional", "regional__estado").all()
    serializer_class = GeoCidadeSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "ordem", "created_at"]
    filterset_fields = ["regional", "status"]


class GeoBairroViewSet(ModelViewSet):
    queryset = GeoBairro.objects.select_related("cidade", "cidade__regional").all()
    serializer_class = GeoBairroSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "ordem", "created_at"]
    filterset_fields = ["cidade", "status"]

    @action(detail=True, methods=["post"], url_path="criar-bots", permission_classes=[IsStaffOnly])
    def criar_bots(self, request, pk=None):
        """
        POST /api/geo/bairros/{id}/criar-bots/  body: {"quantidade": 10, "pontos_min"?: 0, "pontos_max"?: 10}

        Réplica em endpoint da ação "criar 10 bots" do Django Admin
        (`apps.geo.admin.GeoBairroAdmin`), mas com quantidade/pontuação
        configuráveis em vez de fixas em 10 — ver `apps.liga.services.
        criar_bots`.
        """
        bairro = self.get_object()
        serializer = CriarBotsSerializer(data=request.data, context={"bairro": bairro})
        serializer.is_valid(raise_exception=True)
        criados = serializer.save()
        return Response({"criados": criados})

    @action(detail=True, methods=["post"], url_path="apagar-bots", permission_classes=[IsStaffOnly])
    def apagar_bots(self, request, pk=None):
        """POST /api/geo/bairros/{id}/apagar-bots/ — apaga TODOS os bots deste bairro de uma vez (ver `apps.liga.services.apagar_bots_do_bairro`)."""
        from apps.liga.services import apagar_bots_do_bairro

        bairro = self.get_object()
        apagados = apagar_bots_do_bairro(bairro)
        return Response({"apagados": apagados})


class GeoMunicipioViewSet(ModelViewSet):
    queryset = GeoMunicipio.objects.all()
    serializer_class = GeoMunicipioSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["nome", "ibge_codigo"]
    ordering_fields = ["nome", "created_at"]


class GeoMunicipioBairroViewSet(ModelViewSet):
    queryset = GeoMunicipioBairro.objects.select_related("municipio", "bairro").all()
    serializer_class = GeoMunicipioBairroSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["municipio", "bairro"]
