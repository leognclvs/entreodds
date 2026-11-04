"""Premium sports analysis from observed, scoped data; no wagering services."""
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from apps.catalog import models as c
from apps.catalog.profiles import selected_matches, resolve
from apps.catalog.metrics import aggregate, team_metrics, player_metrics, number, metric, periods
from .seasons import SeasonPeriodField, filter_season


class ProfileScope(serializers.Serializer):
    competition = serializers.UUIDField(required=False, allow_null=True)
    season = SeasonPeriodField(required=False, allow_null=True)
    competition_type = serializers.ChoiceField(choices=c.CompetitionFormat.values, required=False, allow_null=True)
    label = serializers.CharField(max_length=300, required=False, allow_blank=True)


class AnalysisInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=['teams', 'players', 'competitions'], default='teams')
    entities = serializers.ListField(child=serializers.CharField(max_length=100), min_length=1)
    entity_scopes = serializers.DictField(child=ProfileScope(), required=False)
    competition = serializers.UUIDField(required=False, allow_null=True)
    season = SeasonPeriodField(required=False, allow_null=True)
    competition_type = serializers.ChoiceField(choices=c.CompetitionFormat.values, required=False)
    opponent = serializers.UUIDField(required=False, allow_null=True)
    venue = serializers.ChoiceField(choices=['all', 'home', 'away'], default='all')
    period = serializers.ChoiceField(choices=['ALL', '1ST', '2ND'], default='ALL')
    last_matches = serializers.IntegerField(min_value=1, max_value=100, default=20, allow_null=True)
    min_minutes = serializers.IntegerField(min_value=0, max_value=120, default=0)
    position = serializers.CharField(max_length=20, required=False, allow_blank=True)
    date_from = serializers.DateField(required=False, allow_null=True)
    date_to = serializers.DateField(required=False, allow_null=True)
    metric = serializers.CharField(max_length=80, default='goals_for')
    rolling_window = serializers.IntegerField(min_value=2, max_value=20, default=5)

    def validate(self, attrs):
        if attrs.get('kind', 'teams') == 'players' and attrs.get('period', 'ALL') != 'ALL':
            raise serializers.ValidationError('O recorte por tempo está disponível para times; estatísticas individuais usam o jogo completo.')
        if attrs.get('kind') == 'competitions' and (attrs.get('venue', 'all') != 'all' or attrs.get('period', 'ALL') != 'ALL'):
            raise serializers.ValidationError('Comparações de campeonatos usam os dois times e o jogo completo.')
        if attrs.get('date_from') and attrs.get('date_to') and attrs['date_from'] > attrs['date_to']:
            raise serializers.ValidationError('Período de datas inválido.')
        if not self.context.get('options') and attrs.get('competition') and attrs.get('season') and not filter_season(selected_matches().filter(
                competition_id=attrs['competition']), attrs['season']).exists():
            raise serializers.ValidationError({'season': 'Escolha uma temporada deste campeonato.'})
        return attrs


def filter_competition_type(rows, kind):
    if not kind:
        return rows
    return rows.filter(Q(season__format=kind) | (
        (Q(season__format__isnull=True) | Q(season__format='')) & Q(competition__format=kind)))


def query_matches(params):
    rows = selected_matches().filter(status='finished').exclude(source_coverage__has_key='result_verified', source_coverage__result_verified=False).select_related('home_team', 'away_team', 'season', 'competition')
    rows = filter_competition_type(rows, params.get('competition_type'))
    rows = filter_season(rows, params.get('season'))
    if params.get('competition'):
        rows = rows.filter(competition_id=params['competition'])
    if params.get('date_from'):
        rows = rows.filter(date__date__gte=params['date_from'])
    if params.get('date_to'):
        rows = rows.filter(date__date__lte=params['date_to'])
    return rows


def observations(params, identifier):
    query = query_matches(params)
    if params['kind'] == 'competitions':
        obj = resolve(c.Competition.objects.all(), identifier)
        values = []
        for game in query.filter(competition=obj).order_by('-date')[:params['last_matches']]:
            metrics = [dict(metric('goals_total', game.home_score + game.away_score), label='Gols'),
                       dict(metric('home_goals', game.home_score), label='Gols dos mandantes'),
                       dict(metric('away_goals', game.away_score), label='Gols dos visitantes')]
            sides = [{m['key']: number(m['value']) for m in team_metrics(game, side)} for side in ('home', 'away')]
            for key in ('expectedGoals', 'totalShots', 'cornerKicks', 'yellowCards', 'redCards'):
                if all(side.get(key) is not None for side in sides):
                    metrics.append(metric(key, sum(side[key] for side in sides)))
            values.append((game, metrics))
    elif params['kind'] == 'teams':
        obj = resolve(c.Team.objects.all(), identifier)
        query = query.filter(Q(home_team=obj) | Q(away_team=obj))
        if params['venue'] != 'all':
            query = query.filter(**{params['venue'] + '_team': obj})
        if params.get('opponent'):
            query = query.filter(Q(home_team=obj, away_team_id=params['opponent']) | Q(away_team=obj, home_team_id=params['opponent']))
        values = []
        for game in query.order_by('-date')[:params['last_matches']]:
            side = 'home' if game.home_team_id == obj.pk else 'away'
            if params['period'] == 'ALL':
                metrics = team_metrics(game, side)
            else:
                metrics = [dict(metric(item['key'], item[side + '_value']), label=item['label'])
                           for period in periods(game) if period['period'] == params['period']
                           for group in period['groups'] for item in group['items'] if item[side + '_value'] is not None]
            values.append((game, metrics))
    else:
        obj = resolve(c.Player.objects.select_related('team'), identifier)
        if params.get('position') and obj.position != params['position']:
            return obj, []
        rows = c.PlayerMatchStat.objects.filter(player=obj, match__in=query).select_related('match__home_team', 'match__away_team')
        if params['venue'] != 'all':
            rows = rows.filter(team=params['venue'])
        if params.get('opponent'):
            rows = rows.filter(Q(team='home', match__away_team_id=params['opponent']) | Q(team='away', match__home_team_id=params['opponent']))
        values = []
        for row in rows.order_by('-match__date'):
            minutes = number((row.extra_stats or {}).get('minutesPlayed', row.minutes_played)) or 0
            if minutes < params['min_minutes'] or not row.is_starter and minutes <= 0:
                continue
            values.append((row.match, player_metrics(row)))
            if params['last_matches'] is not None and len(values) >= params['last_matches']:
                break
    return obj, list(reversed(values))


def analyze(params):
    profiles = []
    for identifier in params['entities']:
        scope = params.get('entity_scopes', {}).get(identifier, {})
        profile_params = {**params, **scope}
        obj, observed = observations(profile_params, identifier)
        history, window = [], []
        for game, metrics in observed:
            value = next((number(m['value']) for m in metrics if m['key'] == params['metric']), None)
            if value is not None:
                window.append(value)
            history.append(dict(match_id=str(game.pk), date=game.date.isoformat(), round=game.matchday,
                                home=game.home_team_name, away=game.away_team_name, value=value,
                                moving_average=round(sum(window[-params['rolling_window']:]) / len(window[-params['rolling_window']:]), 4) if window else None))
        profiles.append(dict(id=str(obj.pk), name=obj.name, context=scope.get('label', ''), matches=len(observed), metrics=aggregate([m for _, m in observed]), series=history))
    return dict(profiles=profiles, config=params, generated_at=timezone.now().isoformat(),
                methodology='Métricas ausentes não entram como zero. Médias móveis usam as observações publicadas. Recortes e tamanho da amostra acompanham o relatório.')


class ScenarioInput(serializers.Serializer):
    league = serializers.SlugField(max_length=120)
    scores = serializers.DictField(child=serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=30), min_length=2, max_length=2), allow_empty=True)


def scenario(params):
    from django.shortcuts import get_object_or_404
    from apps.sofascore.models import TrackedLeague
    from apps.sofascore.season_forecast import forecast
    league = get_object_or_404(TrackedLeague, slug=params['league'], is_active=True)
    return forecast(league, scenario_scores=params['scores'], persist=False)
