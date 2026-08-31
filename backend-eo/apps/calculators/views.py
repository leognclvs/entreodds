from dataclasses import asdict

from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsAuthenticatedReadStaffWrite, IsOwnerOrStaff, IsStaffOnly

from . import formulas, services
from .models import BetJournalEntry, PublicPrediction, SimulatedBet, StrategySimulation
from .serializers import (
    BacktestEntradaSerializer,
    BetJournalEntrySerializer,
    CalculoValorEntradaSerializer,
    CalculoValorSaidaSerializer,
    DevigEntradaSerializer,
    DevigSaidaSerializer,
    PublicPredictionSerializer,
    ResolverPalpiteSerializer,
    SimulatedBetSerializer,
    StrategySimulationSerializer,
)


class CalculadoraValorView(APIView):
    """
    POST /api/calculators/valor/

    Endpoint "sem estado": recebe uma probabilidade estimada + uma odd
    oferecida, devolve odd justa/EV/Kelly/se é aposta de valor — não lê nem
    grava nada no banco, é só uma fachada HTTP para `formulas.py`. Pública
    (`AllowAny`): é uma calculadora, não expõe dado nenhum de ninguém.
    """

    permission_classes = [AllowAny]
    serializer_class = CalculoValorSaidaSerializer

    def post(self, request):
        entrada = CalculoValorEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        p = entrada.validated_data["probabilidade_justa"]
        odd = entrada.validated_data["odd_oferecida"]

        saida = CalculoValorSaidaSerializer({
            "odd_justa": formulas.probabilidade_para_odd_justa(p),
            "probabilidade_implicita_na_odd": formulas.odd_para_probabilidade_implicita(odd),
            "ev": formulas.calcular_ev(p, odd),
            "eh_aposta_de_valor": formulas.eh_aposta_de_valor(p, odd),
            "fracao_kelly": formulas.calcular_fracao_kelly(p, odd),
        })
        return Response(saida.data)


class DevigView(APIView):
    """POST /api/calculators/devig/ — remove a margem da casa de um conjunto de odds do mesmo mercado."""

    permission_classes = [AllowAny]
    serializer_class = DevigSaidaSerializer

    def post(self, request):
        entrada = DevigEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        probabilidades = formulas.remover_margem_do_mercado(entrada.validated_data["odds"])
        return Response({"probabilidades_sem_margem": probabilidades})


class BetJournalEntryViewSet(ModelViewSet):
    """Diário de apostas — 100% privado, só o dono (ou staff) vê/edita."""

    serializer_class = BetJournalEntrySerializer
    # `IsOwnerOrStaff` sozinha libera LEITURA pra qualquer um (até anônimo) —
    # correto para recursos "público lê, dono escreve", mas o diário de
    # apostas é "100% privado" (ver docstring da classe acima). `IsAuthenticated`
    # na frente fecha essa brecha: sem isso, uma requisição anônima passava
    # de `has_permission` e quebrava em `get_queryset()` tentando comparar
    # `AnonymousUser` com uma FK de UUID (500 em vez do 401 esperado).
    permission_classes = [IsAuthenticated, IsOwnerOrStaff]

    def get_queryset(self):
        user = self.request.user
        base = BetJournalEntry.objects.select_related("match")
        return base.all() if user.is_staff else base.filter(user=user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class StrategySimulationViewSet(ModelViewSet):
    serializer_class = StrategySimulationSerializer
    # Mesmo motivo do `BetJournalEntryViewSet` acima — simulação de
    # estratégia também é privada por usuário, `IsOwnerOrStaff` sozinha não basta.
    permission_classes = [IsAuthenticated, IsOwnerOrStaff]

    def get_queryset(self):
        user = self.request.user
        return StrategySimulation.objects.all() if user.is_staff else StrategySimulation.objects.filter(user=user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SimulatedBetViewSet(ModelViewSet):
    """Ferramenta interna: qualquer logado lê, só staff cria/edita (ver `apps.core.permissions.IsAuthenticatedReadStaffWrite`)."""

    queryset = SimulatedBet.objects.prefetch_related("pernas").all()
    serializer_class = SimulatedBetSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]
    filterset_fields = ["bet_type", "result"]


class PublicPredictionViewSet(ModelViewSet):
    """
    Palpites públicos: leitura pública (é o feed de palpites), criação exige
    login (o próprio usuário só cria palpite em nome dele mesmo — reforçado
    em `perform_create`), resolução é ação separada restrita a staff.
    """

    queryset = PublicPrediction.objects.select_related("user__profile", "match").all()
    serializer_class = PublicPredictionSerializer
    filterset_fields = ["user", "match", "status", "competition"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        # `serializer.save()` chamaria `PublicPredictionSerializer.create()`,
        # que já lê `request.user` do contexto — não precisamos (nem
        # devemos) aceitar um `user` vindo do corpo da requisição, senão
        # qualquer um poderia criar palpites em nome de outra pessoa.
        serializer.save()

    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def resolver(self, request, pk=None):
        """POST /api/calculators/public-predictions/{id}/resolver/ — só staff."""
        prediction = self.get_object()
        serializer = ResolverPalpiteSerializer(data=request.data, context={"prediction": prediction})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(PublicPredictionSerializer(prediction).data)


class BacktestView(APIView):
    """
    POST /api/calculators/backtest/

    Reprocessa TODAS as `SimulatedBet` já resolvidas (ganhou/perdeu/anulada)
    com um método de stake escolhido agora — nunca altera as apostas
    salvas, é um "e se" (ver `services.run_backtest`). Ferramenta interna,
    mesma restrição de acesso de `SimulatedBetViewSet`.
    """

    permission_classes = [IsAuthenticatedReadStaffWrite]
    serializer_class = BacktestEntradaSerializer

    def post(self, request):
        entrada = BacktestEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        resultado = services.run_backtest(
            SimulatedBet.objects.all(),
            initial_bankroll=dados["initial_bankroll"],
            stake_mode=dados["stake_mode"],
            fixed_stake_units=dados["fixed_stake_units"],
        )
        return Response(asdict(resultado))
