import csv
import html
import io
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, permissions
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from apps.billing.services import premium_feature
from apps.catalog import models as c
from apps.catalog.profiles import selected_matches
from apps.sofascore.models import TrackedLeague
from .access import FEATURES, league_enabled, require_feature
from .analysis import AnalysisInput, ScenarioInput, analyze, scenario, filter_competition_type
from .ranking import RankingInput, ranking
from .highlights import HighlightInput, competition_highlights
from .correlation import CorrelationInput, correlate
from .models import SavedStudy, SportsWatch, SportsNotice
from .serializers import StudySerializer, WatchSerializer, NoticeSerializer
from .seasons import filter_season, season_choices


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def capabilities(request):
    return Response({'features': {key: premium_feature(request.user, key) for key in FEATURES},
                     'league_enabled': league_enabled(), 'staff': bool(request.user.is_authenticated and request.user.is_staff)})


def remaining_fixtures(league, fixtures):
    """Só os jogos que a projeção aceita como restantes: confronto ainda não disputado e sem duplicata (remarcações antigas ficam de fora)."""
    played = set(c.Match.objects.filter(competition__sofascore_id=league.tournament_id, season__sofascore_id=league.season_id, status='finished')
                 .values_list('home_team_id', 'away_team_id'))
    seen, rows = set(), []
    for game in fixtures.order_by('-date').values('id', 'home_team_id', 'away_team_id', 'home_team_name', 'away_team_name', 'date'):
        pair = (game['home_team_id'], game['away_team_id'])
        if pair in played or pair in seen:
            continue
        seen.add(pair)
        rows.append({k: game[k] for k in ('id', 'home_team_name', 'away_team_name', 'date')})
    return sorted(rows, key=lambda r: r['date'])


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def options(request):
    matches = selected_matches()
    # Valida também os parâmetros de busca, sem exigir perfis selecionados.
    fields = AnalysisInput(data={key: value for key, value in request.query_params.items()
                                if key in ('kind', 'competition', 'season', 'competition_type')}, partial=True, context={'options': True})
    fields.is_valid(raise_exception=True)
    filters = fields.validated_data
    matches = filter_competition_type(matches, filters.get('competition_type'))
    seasons = season_choices(matches)
    matches = filter_season(matches, filters.get('season'))
    competitions = c.Competition.objects.filter(pk__in=matches.values('competition_id')).order_by('name')
    selected_competition = filters.get('competition')
    if selected_competition and not competitions.filter(pk=selected_competition).exists():
        selected_competition = None
    if selected_competition:
        matches = matches.filter(competition_id=selected_competition)
    kind = request.query_params.get('kind', 'teams')
    query = request.query_params.get('q', '')[:100]
    if kind == 'competitions':
        entities = c.Competition.objects.filter(pk__in=matches.values('competition_id'))
    elif kind == 'players':
        entities = c.Player.objects.filter(pk__in=c.PlayerMatchStat.objects.filter(match__in=matches).values('player_id'))
    else:
        entities = c.Team.objects.filter(Q(pk__in=matches.values('home_team_id')) | Q(pk__in=matches.values('away_team_id')))
    entities = list(entities.filter(name__icontains=query).order_by('name').values('id', 'name'))
    fixtures = matches.exclude(status='finished').order_by('date')
    if request.query_params.get('month'):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        try:
            year, month = map(int, request.query_params['month'].split('-'))
            start = datetime(year, month, 1, tzinfo=ZoneInfo('America/Sao_Paulo'))
            end = datetime(year+(month == 12), month % 12+1, 1, tzinfo=start.tzinfo)
        except (ValueError, TypeError):
            raise ValidationError('Mês inválido.')
        fixtures = fixtures.filter(date__gte=start, date__lt=end)
    if request.query_params.get('league'):
        league = TrackedLeague.objects.filter(slug=request.query_params['league'], is_active=True).first()
        fixtures = fixtures.filter(competition__sofascore_id=league.tournament_id, season__sofascore_id=league.season_id) if league else fixtures.none()
        if league:
            fixtures = remaining_fixtures(league, fixtures)
    else:
        fixtures = fixtures.none()
    if not isinstance(fixtures, list):
        fixtures = list(fixtures.values('id', 'home_team_name', 'away_team_name', 'date')[:1600])
    return Response(dict(entities=entities,
                         competitions=list(competitions.values('id', 'name')),
                         seasons=seasons, selected_season=filters.get('season'), selected_competition=selected_competition,
                         leagues=list(TrackedLeague.objects.filter(is_active=True).values('slug', 'name')),
                         fixtures=fixtures[:1600]))


@api_view(['POST'])
def analysis(request):
    require_feature(request.user, 'studio_compare')
    require_feature(request.user, 'studio_filters')
    data = AnalysisInput(data=request.data)
    data.is_valid(raise_exception=True)
    return Response(analyze(data.validated_data, with_comparison=True))


@api_view(['POST'])
def ranking_view(request):
    require_feature(request.user, 'studio_compare')
    require_feature(request.user, 'studio_filters')
    data = RankingInput(data=request.data)
    data.is_valid(raise_exception=True)
    return Response(ranking(data.validated_data))


@api_view(['POST'])
def highlights_view(request):
    require_feature(request.user, 'studio_compare')
    require_feature(request.user, 'studio_filters')
    data = HighlightInput(data=request.data)
    data.is_valid(raise_exception=True)
    return Response(competition_highlights(data.validated_data))


@api_view(['POST'])
def correlation_view(request):
    require_feature(request.user, 'studio_compare')
    require_feature(request.user, 'studio_charts')
    data = CorrelationInput(data=request.data)
    data.is_valid(raise_exception=True)
    return Response(correlate(data.validated_data))


@api_view(['POST'])
def simulate(request):
    require_feature(request.user, 'studio_scenarios')
    data = ScenarioInput(data=request.data)
    data.is_valid(raise_exception=True)
    if len(data.validated_data['scores']) > 100:
        raise ValidationError('Escolha até 100 jogos por cenário.')
    return Response(scenario(data.validated_data))


def safe_cell(value):
    value = str(value if value is not None else '')
    return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value


@api_view(['POST'])
def report(request):
    require_feature(request.user, 'studio_reports')
    require_feature(request.user, 'studio_compare')
    data = AnalysisInput(data=request.data)
    data.is_valid(raise_exception=True)
    result = analyze(data.validated_data)
    if request.query_params.get('export') == 'html':
        rows = ''.join('<tr>' + ''.join(f'<td>{html.escape(str(v))}</td>' for v in
                       (profile['name'], m['label'], m['average'], m['total'], m['samples'])) + '</tr>'
                       for profile in result['profiles'] for m in profile['metrics'])
        document = ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Relatório EntreOdds</title>'
                    '<style>body{font:16px Georgia;margin:40px;color:#222}td,th{padding:8px;border-bottom:1px solid #ddd;text-align:left}table{width:100%;border-collapse:collapse}@media print{button{display:none}}</style>'
                    '<h1>Estudo esportivo — EntreOdds</h1><button onclick="window.print()">Imprimir / salvar PDF</button>'
                    f'<p>{html.escape(result["methodology"])}</p><p>Gerado em {html.escape(result["generated_at"])}</p>'
                    f'<pre>{html.escape(str(result["config"]))}</pre><table><tr><th>Perfil</th><th>Métrica</th><th>Média</th><th>Total</th><th>Amostra</th></tr>{rows}</table></html>')
        response = HttpResponse(document, content_type='text/html; charset=utf-8')
    else:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['EntreOdds', result['generated_at'], result['methodology']])
        writer.writerow(['Filtros', str(result['config'])])
        writer.writerow(['Perfil', 'Métrica', 'Média', 'Total', 'Amostra'])
        for profile in result['profiles']:
            for m in profile['metrics']:
                writer.writerow([safe_cell(v) for v in (profile['name'], m['label'], m['average'], m['total'], m['samples'])])
        response = HttpResponse('\ufeff' + output.getvalue(), content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="estudo-entreodds.csv"'
    response['Cache-Control'] = 'private, no-store'
    return response


class OwnedViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None
    feature = 'studio_saved'
    limit = 50

    def get_queryset(self):
        require_feature(self.request.user, self.feature)
        return self.queryset.filter(user=self.request.user)

    def perform_create(self, serializer):
        if self.get_queryset().count() >= self.limit:
            raise ValidationError(f'Limite de {self.limit} itens atingido.')
        serializer.save(user=self.request.user)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response


class StudyViewSet(OwnedViewSet):
    queryset = SavedStudy.objects.all()
    serializer_class = StudySerializer


class WatchViewSet(OwnedViewSet):
    queryset = SportsWatch.objects.all()
    serializer_class = WatchSerializer
    feature = 'studio_alerts'
    limit = 20


class NoticeViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NoticeSerializer

    def get_queryset(self):
        require_feature(self.request.user, 'studio_alerts')
        return SportsNotice.objects.filter(user=self.request.user)

    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        notice = self.get_object()
        notice.read_at = timezone.now()
        notice.save(update_fields=['read_at'])
        return Response(self.get_serializer(notice).data)
