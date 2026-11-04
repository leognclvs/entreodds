from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.liga.models import LigaTitulo
from .access import require_league
from .models import CommunityRound, CommunityFixture, CommunityEntry
from .community import publish_round, submit, locked, leaderboard, reconcile, close_season


class RoundInput(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    month = serializers.RegexField(r'^\d{4}-\d{2}$')
    matches = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=20)
    published = serializers.BooleanField(default=False)


class EntryInput(serializers.Serializer):
    fixture = serializers.UUIDField()
    home_score = serializers.IntegerField(min_value=0, max_value=30)
    away_score = serializers.IntegerField(min_value=0, max_value=30)


def display_round(row, user):
    own = {entry.fixture_id: entry for entry in CommunityEntry.objects.filter(fixture__round=row, user=user)} if user.is_authenticated else {}
    fixtures = []
    for fixture in row.fixtures.select_related('match'):
        game = fixture.match
        entry = own.get(fixture.pk)
        fixtures.append(dict(id=str(fixture.pk), catalog_id=str(game.pk), match_id=str(game.sofascore_id or game.pk), home=game.home_team_name,
                             away=game.away_team_name, date=game.date, locked=locked(fixture),
                             entry=dict(home_score=entry.home_score, away_score=entry.away_score, points=entry.points) if entry else None))
    return dict(id=str(row.pk), title=row.title, season_id=str(row.season_id), month=row.season.numero,
                published=row.published, status=row.season.status, fixtures=fixtures)


class RoundViewSet(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        require_league(request.user)

    def queryset(self, request):
        rows = CommunityRound.objects.select_related('season')
        return rows if request.user.is_authenticated and request.user.is_staff else rows.filter(published=True)

    def list(self, request):
        return Response([display_round(row, request.user) for row in self.queryset(request)[:24]])

    def retrieve(self, request, pk=None):
        return Response(display_round(get_object_or_404(self.queryset(request), pk=pk), request.user))

    def staff(self, request):
        if not (request.user.is_authenticated and request.user.is_staff):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()

    def create(self, request):
        self.staff(request)
        data = RoundInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        row = publish_round(title=values['title'], month=values['month'], match_ids=values['matches'], published=values['published'])
        return Response(display_round(row, request.user), status=201)

    def update(self, request, pk=None):
        self.staff(request)
        data = RoundInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        row = publish_round(instance=get_object_or_404(self.queryset(request), pk=pk), title=values['title'], month=values['month'], match_ids=values['matches'], published=values['published'])
        return Response(display_round(row, request.user))

    @action(detail=True, methods=['get'])
    def predictions(self, request, pk=None):
        row = get_object_or_404(self.queryset(request), pk=pk)
        output = []
        for fixture in row.fixtures.select_related('match'):
            # Staff cannot inspect competitors' entries before kickoff either.
            entries = fixture.entries.select_related('user__profile')
            if not locked(fixture):
                entries = entries.filter(user=request.user) if request.user.is_authenticated else entries.none()
            output.extend(dict(fixture=str(fixture.pk), name=getattr(getattr(e.user, 'profile', None), 'username', 'Participante'),
                               home_score=e.home_score, away_score=e.away_score, points=e.points) for e in entries)
        return Response(output)

    @action(detail=True, methods=['get'])
    def standings(self, request, pk=None):
        row = get_object_or_404(self.queryset(request), pk=pk)
        from apps.liga.models import LigaMembroAtual, LigaHistoricoMovimentacao
        from .community import leaderboard
        filters = {}
        for key in ('city', 'state', 'group'):
            if request.query_params.get(key):
                field = serializers.UUIDField()
                filters[key] = field.run_validation(request.query_params[key])
        member = LigaMembroAtual.objects.select_related('divisao').filter(user=request.user).first() if request.user.is_authenticated else None
        return Response(dict(weekly=leaderboard(row.season, round_id=row.pk, **filters), monthly=leaderboard(row.season, **filters),
                             groups=[{'id': str(g.pk), 'name': f'{g.nome_liga} · grupo {g.grupo_numero}'} for g in row.season.grupos.select_related('divisao', 'geo_bairro', 'geo_cidade', 'geo_regional', 'geo_estado')],
                             division=member.divisao.nome if member else None,
                             history=list(LigaHistoricoMovimentacao.objects.filter(user=request.user, temporada__is_honorific=True).values('tipo', 'temporada__numero', 'divisao_destino__nome')) if request.user.is_authenticated else [],
                             badges=list(LigaTitulo.objects.filter(temporada=row.season).values('user_id', 'tipo', 'divisao__nome'))))

    @action(detail=True, methods=['post'])
    def settle(self, request, pk=None):
        self.staff(request)
        row = get_object_or_404(self.queryset(request), pk=pk)
        reconcile(row.season)
        return Response({'detail': 'Resultados conferidos.'})

    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        self.staff(request)
        row = get_object_or_404(self.queryset(request), pk=pk)
        return Response(close_season(row.season))


class EntryViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request):
        require_league(request.user)
        data = EntryInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        get_object_or_404(CommunityFixture, pk=values['fixture'])
        entry = submit(request.user, values['fixture'], values['home_score'], values['away_score'])
        return Response(dict(id=str(entry.pk), points=entry.points), status=201)
