from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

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
from .serializers import (
    LigaConfigGlobalSerializer,
    LigaDivisaoConfigSerializer,
    LigaDivisaoSerializer,
    LigaGrupoMembroSerializer,
    LigaGrupoSerializer,
    LigaHistoricoMovimentacaoSerializer,
    LigaMembroAtualSerializer,
    LigaRecompensaSerializer,
    LigaRecordSerializer,
    LigaTemporadaSerializer,
    LigaTituloSerializer,
    ProcessarFimTemporadaSerializer,
)
from . import services


class LigaDivisaoViewSet(ModelViewSet):
    queryset = LigaDivisao.objects.select_related("config").all()
    serializer_class = LigaDivisaoSerializer
    permission_classes = [IsStaffOrReadOnly]


class LigaDivisaoConfigViewSet(ModelViewSet):
    """
    Parâmetros de funcionamento de uma divisão (tamanho de grupo, vagas de
    promoção/rebaixamento...) — ficava só de leitura aninhada em
    `LigaDivisaoSerializer.config`; esta rota é a que deixa EDITAR. Uma
    divisão nova precisa de um POST aqui logo depois de criada (não tem
    config default automática fora do seed inicial).
    """

    queryset = LigaDivisaoConfig.objects.select_related("divisao").all()
    serializer_class = LigaDivisaoConfigSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["divisao"]


class LigaConfigGlobalView(APIView):
    """Singleton — mesmo padrão de `PredictionSettingsView`/`SiteConfigView`."""

    serializer_class = LigaConfigGlobalSerializer

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsStaffOnly()]

    def get(self, request):
        return Response(LigaConfigGlobalSerializer(LigaConfigGlobal.carregar()).data)

    def patch(self, request):
        instance = LigaConfigGlobal.carregar()
        serializer = LigaConfigGlobalSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class LigaTemporadaViewSet(ModelViewSet):
    queryset = LigaTemporada.objects.all()
    serializer_class = LigaTemporadaSerializer
    permission_classes = [IsStaffOrReadOnly]

    def get_permissions(self):
        if self.action in ("formar_grupos", "processar_fim"):
            return [IsStaffOnly()]
        return super().get_permissions()

    @action(detail=True, methods=["post"], url_path="formar-grupos")
    def formar_grupos(self, request, pk=None):
        """POST /api/liga/temporadas/{id}/formar-grupos/ — aloca usuários com origem geográfica definida nos grupos da divisão bairro."""
        temporada = self.get_object()
        total = services.formar_grupos(temporada)
        return Response({"usuarios_alocados": total})

    @action(detail=True, methods=["post"], url_path="processar-fim")
    def processar_fim(self, request, pk=None):
        """POST /api/liga/temporadas/{id}/processar-fim/ — processa promoção/rebaixamento/títulos/recompensas (ver services.processar_fim_temporada)."""
        temporada = self.get_object()
        try:
            resultado = services.processar_fim_temporada(temporada)
        except ValueError as exc:
            raise DRFValidationError(str(exc)) from exc
        return Response(ProcessarFimTemporadaSerializer(resultado).data)


class LigaGrupoViewSet(ModelViewSet):
    """
    As ligas de verdade (uma por classificação + escopo geográfico, ver
    `LigaDivisao`/`apps.liga.models.nome_liga_completo`). Staff cria aqui
    (escolhendo temporada + classificação + geografia) ANTES de rodar
    `formar-grupos` — `services.obter_ou_criar_grupo` procura primeiro um
    grupo já existente com vaga pro escopo do usuário; só cria um novo
    sozinho (com o mesmo nome de exibição, sem curadoria) se não achar
    nenhum, como rede de segurança pra ninguém ficar sem alocação.
    """

    queryset = LigaGrupo.objects.select_related("divisao", "temporada").all()
    serializer_class = LigaGrupoSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["temporada", "divisao", "geo_bairro", "geo_cidade", "geo_regional", "geo_estado"]


class LigaGrupoMembroViewSet(ReadOnlyModelViewSet):
    """A "tabela de classificação" de um grupo — só leitura (nunca editada via API, sempre calculada por `services.registrar_pontos`)."""

    queryset = LigaGrupoMembro.objects.select_related("grupo", "user__profile").all()
    serializer_class = LigaGrupoMembroSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["grupo"]


class LigaMembroAtualViewSet(ReadOnlyModelViewSet):
    queryset = LigaMembroAtual.objects.select_related("divisao", "user__profile").all()
    serializer_class = LigaMembroAtualSerializer
    permission_classes = [AllowAny]
    lookup_field = "user_id"


class LigaHistoricoMovimentacaoViewSet(ReadOnlyModelViewSet):
    queryset = LigaHistoricoMovimentacao.objects.select_related("user__profile", "temporada").all()
    serializer_class = LigaHistoricoMovimentacaoSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["user", "temporada", "tipo"]


class LigaTituloViewSet(ReadOnlyModelViewSet):
    queryset = LigaTitulo.objects.select_related("user__profile", "temporada", "grupo").all()
    serializer_class = LigaTituloSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["user", "temporada", "tipo"]


class LigaRecordViewSet(ReadOnlyModelViewSet):
    queryset = LigaRecord.objects.select_related("user__profile").all()
    serializer_class = LigaRecordSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["user", "tipo"]


class LigaRecompensaViewSet(ModelViewSet):
    queryset = LigaRecompensa.objects.select_related("divisao").all()
    serializer_class = LigaRecompensaSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["divisao", "ativo"]
