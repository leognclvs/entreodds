from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from .models import Bolao, BolaoMatch, BolaoParticipant, BolaoPrediction
from .serializers import (
    BolaoMatchSerializer,
    BolaoParticipantSerializer,
    BolaoPredictionSerializer,
    BolaoSerializer,
    FinalizeBolaoSerializer,
    JoinBolaoSerializer,
    PlaceBolaoPredictionSerializer,
    PuxarPartidasSerializer,
    ResolveBolaoMarketSerializer,
)
from .services import resolve_bolao_prediction


class BolaoViewSet(ModelViewSet):
    """
    Leitura pública. Escrita: staff sempre pode; um usuário Premium também
    pode CRIAR (a checagem de "é Premium mesmo?" vive em `apps.billing`,
    consultada aqui via `apps.billing.services.can_create_bolao` para não
    duplicar a regra de negócio — ver `perform_create`).
    """

    queryset = Bolao.objects.select_related("season", "created_by").all()
    serializer_class = BolaoSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name", "competition"]
    filterset_fields = ["status", "season"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return super().get_permissions()

    def perform_create(self, serializer):
        user = self.request.user
        if user.is_staff:
            serializer.save(created_by=user)
            return

        from apps.billing.services import can_create_bolao

        if not can_create_bolao(user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Sua assinatura não permite criar bolões.")
        # Usuário Premium (não-admin) nunca pode definir premiação em Tackle
        # — reforça na escrita o mesmo limite que a policy original
        # impunha (`prize_config = '[]'`), não só documentado.
        serializer.save(created_by=user, prize_config=[])

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def entrar(self, request, pk=None):
        """POST /api/boloes/boloes/{id}/entrar/ — inscreve o usuário autenticado no bolão."""
        bolao = self.get_object()
        serializer = JoinBolaoSerializer(data={}, context={"request": request, "bolao": bolao})
        serializer.is_valid(raise_exception=True)
        participant = serializer.save()
        return Response(BolaoParticipantSerializer(participant).data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def finalizar(self, request, pk=None):
        """POST /api/boloes/boloes/{id}/finalizar/ — encerra o bolão e devolve o ranking final (dispara a distribuição de prêmios em apps.billing)."""
        bolao = self.get_object()
        serializer = FinalizeBolaoSerializer(data={}, context={"bolao": bolao})
        serializer.is_valid(raise_exception=True)
        ranking = serializer.save()
        return Response(BolaoParticipantSerializer(ranking, many=True).data)

    @action(detail=True, methods=["post"], url_path="puxar-partidas", permission_classes=[IsStaffOnly])
    def puxar_partidas(self, request, pk=None):
        """
        POST /api/boloes/boloes/{id}/puxar-partidas/  body: {"match_ids": [...]}

        Puxa partidas reais do catálogo (`apps.catalog.Match`) pra dentro do
        bolão, gerando odds de até 5 mercados via motor de previsão (ver
        `services.pull_matches_into_bolao`) — a curadoria que faltava para
        popular um bolão sem digitar odds manualmente uma a uma.
        """
        bolao = self.get_object()
        serializer = PuxarPartidasSerializer(data=request.data, context={"bolao": bolao})
        serializer.is_valid(raise_exception=True)
        resultado = serializer.save()
        return Response(resultado)


class BolaoMatchViewSet(ModelViewSet):
    queryset = BolaoMatch.objects.select_related("bolao", "source_match").prefetch_related("odds").all()
    serializer_class = BolaoMatchSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["bolao", "status"]

    @action(detail=True, methods=["post"], url_path="resolver-mercado", permission_classes=[IsStaffOnly])
    def resolver_mercado(self, request, pk=None):
        """
        POST /api/boloes/matches/{id}/resolver-mercado/  body: {"market_id": "1x2", "winning_outcome_label": "Casa"}

        Resolve TODOS os palpites pendentes de UM mercado desta partida do
        bolão de uma vez, a partir do resultado real (ver
        `services.resolve_bolao_market`) — em vez de resolver palpite por
        palpite. `winning_outcome_label` ausente/nulo anula o mercado
        inteiro.
        """
        match = self.get_object()
        serializer = ResolveBolaoMarketSerializer(data=request.data, context={"match": match})
        serializer.is_valid(raise_exception=True)
        resultado = serializer.save()
        return Response(resultado)


class BolaoParticipantViewSet(ReadOnlyModelViewSet):
    queryset = BolaoParticipant.objects.select_related("bolao", "user__profile").all()
    serializer_class = BolaoParticipantSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["bolao", "user"]


class BolaoPredictionViewSet(ModelViewSet):
    """Leitura: qualquer autenticado (mesmo padrão do original — nunca anônimo). Criação/resolução via actions dedicadas."""

    serializer_class = BolaoPredictionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["bolao", "match", "user", "status"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return BolaoPrediction.objects.select_related("bolao", "match", "user__profile").all()

    def create(self, request, *args, **kwargs):
        """POST /api/boloes/predictions/ — registra (ou substitui) o palpite do usuário num mercado."""
        serializer = PlaceBolaoPredictionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        prediction = serializer.save()
        return Response(BolaoPredictionSerializer(prediction).data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def resolver(self, request, pk=None):
        """POST /api/boloes/predictions/{id}/resolver/ — só staff (ver services.resolve_bolao_prediction)."""
        prediction = self.get_object()
        status_ = request.data.get("status")
        points = int(request.data.get("points_earned") or 0)
        resolve_bolao_prediction(prediction=prediction, status=status_, points_earned=points)
        return Response(BolaoPredictionSerializer(prediction).data)
