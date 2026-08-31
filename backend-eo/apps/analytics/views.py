from dataclasses import asdict

from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsAuthenticatedReadStaffWrite, IsStaffOnly, IsStaffOrReadOnly

from . import comparator, overview, patterns, visualizations
from .dataset import (
    METRIC_FIELDS,
    METRIC_FIELDS_BY_KEY,
    build_filtered_queryset,
    compute_filter_options,
    compute_grouped_metric,
    fetch_rows,
)
from .filters import extract_filters
from .models import AlertRule, AnalyticsQueryHistory, AnalyticsSavedQuery, ChecklistItem, MatchChecklistCompletion, MatchNote
from .serializers import (
    AlertRuleSerializer,
    AnalyticsQueryHistorySerializer,
    AnalyticsSavedQuerySerializer,
    AnovaEntradaSerializer,
    ChecklistItemSerializer,
    ChiSquareEntradaSerializer,
    CompareAggregateEntradaSerializer,
    ConfidenceIntervalEntradaSerializer,
    CorrelationEntradaSerializer,
    MatchChecklistCompletionSerializer,
    MatchNoteSerializer,
    MonteCarloEntradaSerializer,
    QueryBuilderEntradaSerializer,
    ScatterEntradaSerializer,
    TTestEntradaSerializer,
)
from .stats_engine import (
    bootstrap_mean_ci,
    chi_square_goodness_of_fit,
    confidence_interval_mean,
    linear_regression,
    one_way_anova,
    pearson_correlation,
    run_monte_carlo_from_averages,
    spearman_correlation,
    t_test_two_sample,
)


class AnalyticsSavedQueryViewSet(ModelViewSet):
    """Consultas salvas: `visibility=public` aparece para qualquer staff; `admin` só para o próprio autor (ou outro staff, via `is_staff` — não há "staff comum" vs "staff sênior" neste projeto)."""

    serializer_class = AnalyticsSavedQuerySerializer
    permission_classes = [IsStaffOnly]

    def get_queryset(self):
        return AnalyticsSavedQuery.objects.select_related("user").all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AnalyticsQueryHistoryViewSet(ModelViewSet):
    queryset = AnalyticsQueryHistory.objects.select_related("user", "saved_query").all()
    serializer_class = AnalyticsQueryHistorySerializer
    permission_classes = [IsStaffOnly]
    http_method_names = ["get", "post", "head", "options"]  # histórico é só acrescentado, nunca editado

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ChecklistItemViewSet(ModelViewSet):
    queryset = ChecklistItem.objects.all()
    serializer_class = ChecklistItemSerializer
    permission_classes = [IsStaffOrReadOnly]


class MatchChecklistCompletionViewSet(ModelViewSet):
    queryset = MatchChecklistCompletion.objects.select_related("match", "checklist_item").all()
    serializer_class = MatchChecklistCompletionSerializer
    permission_classes = [IsAuthenticatedReadStaffWrite]
    filterset_fields = ["match", "checklist_item", "completed"]


class AlertRuleViewSet(ModelViewSet):
    queryset = AlertRule.objects.all()
    serializer_class = AlertRuleSerializer
    permission_classes = [IsStaffOnly]


class MatchNoteViewSet(ModelViewSet):
    queryset = MatchNote.objects.select_related("match").all()
    serializer_class = MatchNoteSerializer
    permission_classes = [IsStaffOnly]
    filterset_fields = ["match"]


# ═══════════════════════════════════════════════════════════════════════════
# Central de Análises — endpoints CALCULADOS (nenhum destes é CRUD de model;
# todos leem `apps.catalog.Match`/`MatchEvent`/`PlayerMatchStat` sob demanda
# e devolvem o resultado já pronto, mesmo espírito de
# `apps.catalog.views.CompetitionStandingsView`). Só staff — é uma
# ferramenta interna de análise, não conteúdo público do site.
# ═══════════════════════════════════════════════════════════════════════════


class MetricFieldsView(APIView):
    """GET /api/analytics/metric-fields/ — catálogo de métricas disponíveis no Construtor de Consultas."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        return Response([{"key": f.key, "label": f.label, "category": f.category} for f in METRIC_FIELDS])


class FilterOptionsView(APIView):
    """GET /api/analytics/filter-options/ — valores distintos pra popular os dropdowns de filtro."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        return Response(compute_filter_options())


class OverviewView(APIView):
    """GET /api/analytics/overview/?&lt;filtros&gt; — KPIs e gráficos da aba Visão Geral."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        rows = fetch_rows(extract_filters(request.query_params))
        return Response(overview.compute_overview(rows))


class PatternsView(APIView):
    """GET /api/analytics/patterns/?&lt;filtros&gt; — os 7 relatórios de padrões, sobre o dataset filtrado."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        rows = fetch_rows(extract_filters(request.query_params))
        resultados = patterns.compute_all_patterns(rows)
        return Response([asdict(r) for r in resultados])


class AnalyticsQueryView(APIView):
    """
    POST /api/analytics/query/ — o Construtor de Consultas: filtra, extrai a
    métrica escolhida, agrupa pela dimensão escolhida e aplica a
    visualização pedida (barra = só a agregação; histograma/boxplot/pivot
    reformatam o mesmo resultado agrupado).
    """

    permission_classes = [IsStaffOnly]
    serializer_class = QueryBuilderEntradaSerializer

    def post(self, request):
        entrada = QueryBuilderEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data

        rows = fetch_rows(extract_filters(dados["filters"]))
        field = METRIC_FIELDS_BY_KEY[dados["metric_key"]]
        agrupado = compute_grouped_metric(rows, field, dados["group_dimension"])

        resposta = {
            "result_count": len(rows),
            "grouped": [{"group": r.group, "stats": asdict(r.stats)} for r in agrupado],
        }
        if dados["visualization"] == "histogram":
            resposta["histogram"] = visualizations.compute_histogram(rows, field, dados["bins"])
        elif dados["visualization"] == "boxplot":
            resposta["box_plot"] = visualizations.compute_box_plot_data(agrupado)
        elif dados["visualization"] == "pivot":
            resposta["pivot"] = visualizations.compute_pivot_table(rows, dados["pivot_row_dimension"], dados["pivot_col_dimension"], field)
        return Response(resposta)


class ScatterView(APIView):
    """POST /api/analytics/scatter/ — dispersão entre duas métricas, uma partida por ponto."""

    permission_classes = [IsStaffOnly]
    serializer_class = ScatterEntradaSerializer

    def post(self, request):
        entrada = ScatterEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        rows = fetch_rows(extract_filters(dados["filters"]))
        pontos = visualizations.compute_scatter_data(rows, METRIC_FIELDS_BY_KEY[dados["metric_x"]], METRIC_FIELDS_BY_KEY[dados["metric_y"]])
        return Response(pontos)


class GoalsHeatmapView(APIView):
    """GET /api/analytics/goals-heatmap/?&lt;filtros&gt; — mapa de calor de gols por rodada × faixa de minuto."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        rows = fetch_rows(extract_filters(request.query_params))
        return Response(visualizations.compute_goals_heatmap_by_matchday_and_minute(rows))


# ─── Comparador ───────────────────────────────────────────────────────────────


class CompareTeamView(APIView):
    """GET /api/analytics/compare/team/?a=&b=&competition= — perfil + radar comparativo de 2 times."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        team_a, team_b = request.query_params.get("a"), request.query_params.get("b")
        if not team_a or not team_b:
            return Response({"detail": "Informe os times 'a' e 'b'."}, status=400)
        matches = list(build_filtered_queryset(extract_filters(request.query_params)))
        perfil_a = comparator.build_team_profile(matches, team_a)
        perfil_b = comparator.build_team_profile(matches, team_b)
        return Response({
            "a": asdict(perfil_a), "b": asdict(perfil_b),
            "radar": comparator.build_comparison_radar(perfil_a, perfil_b),
        })


class CompareCoachView(APIView):
    """GET /api/analytics/compare/coach/?a=&b= — perfil + radar comparativo de 2 técnicos."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        coach_a, coach_b = request.query_params.get("a"), request.query_params.get("b")
        if not coach_a or not coach_b:
            return Response({"detail": "Informe os técnicos 'a' e 'b'."}, status=400)
        matches = list(build_filtered_queryset(extract_filters(request.query_params)))
        perfil_a = comparator.build_coach_profile(matches, coach_a)
        perfil_b = comparator.build_coach_profile(matches, coach_b)
        return Response({
            "a": asdict(perfil_a), "b": asdict(perfil_b),
            "radar": comparator.build_comparison_radar(perfil_a, perfil_b),
        })


class ComparePlayerView(APIView):
    """GET /api/analytics/compare/player/?a=&b= — perfil + radar comparativo de 2 jogadores."""

    permission_classes = [IsStaffOnly]

    def get(self, request):
        player_a, player_b = request.query_params.get("a"), request.query_params.get("b")
        if not player_a or not player_b:
            return Response({"detail": "Informe os jogadores 'a' e 'b'."}, status=400)
        perfil_a = comparator.build_player_profile(player_a)
        perfil_b = comparator.build_player_profile(player_b)
        return Response({
            "a": asdict(perfil_a), "b": asdict(perfil_b),
            "radar": comparator.build_player_comparison_radar(perfil_a, perfil_b),
        })


class CompareAggregateView(APIView):
    """POST /api/analytics/compare/aggregate/ — compara duas temporadas/competições/árbitros numa métrica."""

    permission_classes = [IsStaffOnly]
    serializer_class = CompareAggregateEntradaSerializer

    def post(self, request):
        entrada = CompareAggregateEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        rows = fetch_rows(extract_filters(dados["filters"]))
        field = METRIC_FIELDS_BY_KEY[dados["metric_key"]]
        resultado = comparator.compare_aggregate_entities(rows, dados["dimension"], dados["entity_a"], dados["entity_b"], field)
        return Response([{"label": r["label"], "stats": asdict(r["stats"])} for r in resultado])


# ─── Ferramentas Estatísticas ─────────────────────────────────────────────────


def _values_for(metric_key: str, filters: dict) -> list[float]:
    rows = fetch_rows(extract_filters(filters))
    field = METRIC_FIELDS_BY_KEY[metric_key]
    return [v for r in rows if (v := field.get(r)) is not None]


class CorrelationView(APIView):
    """POST /api/analytics/stats/correlation/ — Pearson, Spearman e regressão linear entre duas métricas."""

    permission_classes = [IsStaffOnly]
    serializer_class = CorrelationEntradaSerializer

    def post(self, request):
        entrada = CorrelationEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        rows = fetch_rows(extract_filters(dados["filters"]))
        fx, fy = METRIC_FIELDS_BY_KEY[dados["metric_x"]], METRIC_FIELDS_BY_KEY[dados["metric_y"]]
        pares = [(fx.get(r), fy.get(r)) for r in rows]
        pares = [(x, y) for x, y in pares if x is not None and y is not None]
        xs, ys = [p[0] for p in pares], [p[1] for p in pares]
        return Response({
            "n": len(pares),
            "pearson": pearson_correlation(xs, ys),
            "spearman": spearman_correlation(xs, ys),
            "regression": asdict(linear_regression(xs, ys)),
        })


class ConfidenceIntervalView(APIView):
    """POST /api/analytics/stats/confidence-interval/ — IC da média de uma métrica (normal ou bootstrap)."""

    permission_classes = [IsStaffOnly]
    serializer_class = ConfidenceIntervalEntradaSerializer

    def post(self, request):
        entrada = ConfidenceIntervalEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        valores = _values_for(dados["metric_key"], dados["filters"])
        if dados["method"] == "bootstrap":
            resultado = bootstrap_mean_ci(valores, confidence=dados["confidence"])
        else:
            resultado = confidence_interval_mean(valores, confidence=dados["confidence"])
        return Response({"n": len(valores), **asdict(resultado)})


class TTestView(APIView):
    """POST /api/analytics/stats/t-test/ — teste t de Welch (aproximado) entre dois recortes de filtro, na mesma métrica."""

    permission_classes = [IsStaffOnly]
    serializer_class = TTestEntradaSerializer

    def post(self, request):
        entrada = TTestEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        a = _values_for(dados["metric_key"], dados["filters_a"])
        b = _values_for(dados["metric_key"], dados["filters_b"])
        resultado = t_test_two_sample(a, b)
        return Response({"n_a": len(a), "n_b": len(b), **asdict(resultado)})


class ChiSquareView(APIView):
    """POST /api/analytics/stats/chi-square/ — qui-quadrado de aderência sobre frequências observadas (uso genérico, não amarrado a filtros de partida)."""

    permission_classes = [IsStaffOnly]
    serializer_class = ChiSquareEntradaSerializer

    def post(self, request):
        entrada = ChiSquareEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        resultado = chi_square_goodness_of_fit(dados["observed"], dados.get("expected"))
        return Response(asdict(resultado))


class AnovaView(APIView):
    """POST /api/analytics/stats/anova/ — ANOVA de um fator entre N grupos (cada um seu próprio filtro), numa métrica."""

    permission_classes = [IsStaffOnly]
    serializer_class = AnovaEntradaSerializer

    def post(self, request):
        entrada = AnovaEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        grupos = [_values_for(dados["metric_key"], g["filters"]) for g in dados["groups"]]
        resultado = one_way_anova(grupos)
        return Response({
            "groups": [{"label": g["label"], "n": len(v)} for g, v in zip(dados["groups"], grupos)],
            **asdict(resultado),
        })


class MonteCarloView(APIView):
    """POST /api/analytics/stats/monte-carlo/ — simulação de placar a partir de médias de gol (Poisson)."""

    permission_classes = [IsStaffOnly]
    serializer_class = MonteCarloEntradaSerializer

    def post(self, request):
        entrada = MonteCarloEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = entrada.validated_data
        resultado = run_monte_carlo_from_averages(dados["avg_home_goals"], dados["avg_away_goals"], dados["iterations"])
        return Response(asdict(resultado))
