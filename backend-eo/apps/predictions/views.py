from dataclasses import asdict

from django.shortcuts import get_object_or_404
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.catalog.models import Match
from apps.core.permissions import IsAuthenticatedReadStaffWrite, IsStaffOnly

from . import engine
from .services import gerar_previsao_partida
from .models import (
    CalibrationObjectiveConfig,
    CalibrationProfile,
    CalibrationScopeConfig,
    ModelVersion,
    OddsBandConfig,
    PredictionLog,
    PredictionMarketMapping,
    PredictionSettings,
)
from .serializers import (
    CalibrationObjectiveConfigSerializer,
    CalibrationProfileSerializer,
    CalibrationScopeConfigSerializer,
    GerarMercadosEntradaSerializer,
    ModelVersionSerializer,
    OddsBandConfigSerializer,
    PredictionLogSerializer,
    PredictionMarketMappingSerializer,
    PredictionSettingsSerializer,
    ResolverPredictionLogSerializer,
)


class PredictionSettingsView(APIView):
    """
    GET  /api/predictions/settings/ — pública (o motor de previsão do
    frontend também lê essa config, réplica de `anon_select_prediction_settings`).
    PATCH /api/predictions/settings/ — só staff; a cada PATCH, um novo
    `ModelVersion` é criado automaticamente com o snapshot resultante.
    """

    serializer_class = PredictionSettingsSerializer

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsStaffOnly()]

    def get(self, request):
        return Response(PredictionSettingsSerializer(PredictionSettings.carregar()).data)

    def patch(self, request):
        instance = PredictionSettings.carregar()
        serializer = PredictionSettingsSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        proxima_versao = (ModelVersion.objects.order_by("-version").values_list("version", flat=True).first() or 0) + 1
        ModelVersion.objects.create(version=proxima_versao, settings=serializer.data, label=request.data.get("label"))

        return Response(serializer.data)


class ModelVersionViewSet(ReadOnlyModelViewSet):
    """Só leitura — versões são criadas automaticamente por `PredictionSettingsView.patch`, nunca manualmente."""

    queryset = ModelVersion.objects.all()
    serializer_class = ModelVersionSerializer
    permission_classes = [AllowAny]


class PredictionLogViewSet(ModelViewSet):
    """Leitura/criação públicas (previsões são logadas pelo próprio cliente, ao gerar um palpite); resolução é ação separada, só staff."""

    queryset = PredictionLog.objects.select_related("season").all()
    serializer_class = PredictionLogSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["match_id", "market_id", "competition", "model_version"]

    def get_permissions(self):
        if self.request.method == "DELETE" or self.request.method == "PUT" or self.request.method == "PATCH":
            return [IsStaffOnly()]
        return [AllowAny()]

    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def resolver(self, request, pk=None):
        """POST /api/predictions/prediction-log/{id}/resolver/ — marca o resultado real e calcula o Brier Score (ver models.PredictionLog.resolve)."""
        log = self.get_object()
        serializer = ResolverPredictionLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log.resolve(serializer.validated_data["actual_outcome"])
        return Response(PredictionLogSerializer(log).data)


class CalibrationProfileViewSet(ModelViewSet):
    queryset = CalibrationProfile.objects.all()
    serializer_class = CalibrationProfileSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]


class CalibrationObjectiveConfigView(APIView):
    """Singleton — mesmo padrão de `PredictionSettingsView`, mas 100% interno (nunca lido pelo motor ao vivo)."""

    permission_classes = [IsAuthenticatedReadStaffWrite]
    serializer_class = CalibrationObjectiveConfigSerializer

    def get(self, request):
        return Response(CalibrationObjectiveConfigSerializer(CalibrationObjectiveConfig.carregar()).data)

    def patch(self, request):
        instance = CalibrationObjectiveConfig.carregar()
        serializer = CalibrationObjectiveConfigSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CalibrationScopeConfigViewSet(ModelViewSet):
    queryset = CalibrationScopeConfig.objects.select_related("season", "profile").all()
    serializer_class = CalibrationScopeConfigSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]
    filterset_fields = ["scope_level", "competition_name", "season", "active"]


class OddsBandConfigViewSet(ModelViewSet):
    queryset = OddsBandConfig.objects.all()
    serializer_class = OddsBandConfigSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]


class PredictionMarketMappingViewSet(ModelViewSet):
    queryset = PredictionMarketMapping.objects.all()
    serializer_class = PredictionMarketMappingSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]
    filterset_fields = ["market_key", "selection_key", "active"]


class GerarMercadosView(APIView):
    """
    POST /api/predictions/gerar-mercados/

    Endpoint "ao vivo" que exercita o motor de previsão completo
    (`engine.py`) ponta a ponta: recebe estatísticas agregadas dos dois
    times (ver `TeamAggregatedStatsInputSerializer`), calcula a força de
    cada um, os gols esperados (λ), a matriz de placares e devolve TODOS os
    mercados suportados com probabilidade e odd justa. Pública — é uma
    calculadora, não expõe dado de ninguém.

    Não depende de uma partida real no catálogo: os times podem ser
    hipotéticos, o que também o torna útil como ferramenta de "e se" (o
    mesmo papel que o simulador de estratégia cumpre no nível de apostas
    individuais).
    """

    permission_classes = [AllowAny]

    def post(self, request):
        entrada = GerarMercadosEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data

        settings_atual = PredictionSettings.carregar()
        settings_motor = engine.PredictionSettingsData(
            weight_xg=settings_atual.weight_xg,
            weight_goals=settings_atual.weight_goals,
            weight_recent_form=settings_atual.weight_recent_form,
            weight_home_advantage=settings_atual.weight_home_advantage,
            weight_head_to_head=settings_atual.weight_head_to_head,
            weight_defense=settings_atual.weight_defense,
            weight_possession=settings_atual.weight_possession,
            weight_shots=settings_atual.weight_shots,
            decay_factor=float(settings_atual.decay_factor),
            home_advantage_factor=float(settings_atual.home_advantage_factor),
        )
        league_avg = engine.LeagueAverages(
            goals_per_game=dados["league_goals_per_game"],
            xg_per_game=dados["league_xg_per_game"],
            shots_per_game=dados["league_shots_per_game"],
        )

        home_stats = engine.TeamAggregatedStats(**dados["home"])
        away_stats = engine.TeamAggregatedStats(**dados["away"])
        home_context = engine.TeamAggregatedStats(**dados["home_context"])
        away_context = engine.TeamAggregatedStats(**dados["away_context"])

        home_strength = engine.calculate_team_strength(home_stats, home_context, league_avg, settings_motor)
        away_strength = engine.calculate_team_strength(away_stats, away_context, league_avg, settings_motor)

        lambda_home, lambda_away = engine.calculate_lambdas(
            home_strength, away_strength, league_avg, settings_motor.home_advantage_factor,
        )
        score_matrix = engine.build_score_matrix(lambda_home, lambda_away)

        markets = engine.generate_all_markets(
            score_matrix, home_strength, away_strength, home_stats.team_name, away_stats.team_name,
        )

        return Response({
            "lambda_home": lambda_home,
            "lambda_away": lambda_away,
            "home_strength": asdict(home_strength),
            "away_strength": asdict(away_strength),
            "markets": [
                {
                    "id": mkt.id,
                    "name": mkt.name,
                    "category": mkt.category,
                    "outcomes": [
                        {"label": o.label, "probability": o.probability, "fair_odd": o.fair_odd}
                        for o in mkt.outcomes
                    ],
                }
                for mkt in markets
            ],
        })


class MatchPredictionView(APIView):
    """
    GET /api/predictions/matches/{id}/predict/

    "Botão de previsão" para uma partida REAL do catálogo: coleta o
    histórico de partidas finalizadas de cada time ANTES desta (na mesma
    competição/temporada, quando a partida tiver uma — ver `collector.py`),
    monta as estatísticas agregadas exigidas pelo motor, roda o pipeline
    completo (`engine.py`) e devolve os mesmos mercados/probabilidades de
    `GerarMercadosView` — sem o cliente precisar montar esse payload na mão.
    Alimenta a aba "Previsões" da página de partida do frontend.
    """

    permission_classes = [AllowAny]

    #: Mínimo de partidas encerradas anteriores, de cada time, para a
    #: coleta não virar "quase só zero" (o motor até lida com isso — ver
    #: `_safe_div`/`_clamp` em `engine.py` — mas o resultado fica sem
    #: sentido estatístico com uma amostra tão pequena).
    MINIMO_PARTIDAS = 2

    def get(self, request, pk):
        match = get_object_or_404(Match, pk=pk)
        previsao = gerar_previsao_partida(match)
        if previsao is not None:
            from . import hibrido        # chave PREDICTION_EXACT_SCORE_ENGINE; desligada = nada muda
            previsao = hibrido.aplicar_placar_exato(previsao, match.competition_id, match.date)
        if previsao is None:
            return Response(
                {"detail": f"Histórico insuficiente para gerar uma previsão (mínimo {self.MINIMO_PARTIDAS} partidas encerradas de cada time)."},
                status=404,
            )

        return Response({
            "home_team": previsao.home_team,
            "away_team": previsao.away_team,
            "matches_used": previsao.matches_used,
            "lambda_home": previsao.lambda_home,
            "lambda_away": previsao.lambda_away,
            "home_strength": asdict(previsao.home_strength),
            "away_strength": asdict(previsao.away_strength),
            "markets": [
                {
                    "id": mkt.id,
                    "name": mkt.name,
                    "category": mkt.category,
                    "outcomes": [
                        {"label": o.label, "probability": o.probability, "fair_odd": o.fair_odd}
                        for o in mkt.outcomes
                    ],
                    **({"model": mkt.model} if getattr(mkt, "model", None) else {}),
                }
                for mkt in previsao.markets
            ],
        })
