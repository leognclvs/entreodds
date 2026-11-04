import math
from rest_framework import serializers
from apps.catalog import models as c
from apps.catalog.profiles import selected_matches
from .analysis import AnalysisInput
from .models import SavedStudy, SportsWatch, SportsNotice
from .seasons import SeasonPeriodField, filter_season


class StudySerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedStudy
        fields = ['id', 'title', 'config', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_config(self, value):
        data = AnalysisInput(data=value)
        data.is_valid(raise_exception=True)
        # JSON fields store canonical, JSON-serializable configuration.
        import json
        from rest_framework.renderers import JSONRenderer
        return json.loads(JSONRenderer().render(data.validated_data))


class WatchSerializer(serializers.ModelSerializer):
    season = SeasonPeriodField(required=False, allow_null=True)

    class Meta:
        model = SportsWatch
        fields = ['id', 'kind', 'team', 'player', 'competition', 'season', 'metric_key',
                  'threshold', 'direction', 'min_samples', 'active', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate(self, attrs):
        values = {field: getattr(self.instance, field, None) for field in self.Meta.fields} if self.instance else {}
        values.update(attrs)
        if bool(values.get('team')) == bool(values.get('player')):
            raise serializers.ValidationError('Escolha um time ou um jogador.')
        if values.get('kind') != 'metric' and not values.get('team'):
            raise serializers.ValidationError('Alertas de partidas usam um time.')
        if values.get('kind') == 'metric' and (not values.get('metric_key') or values.get('threshold') is None or not math.isfinite(values['threshold'])):
            raise serializers.ValidationError('Informe uma métrica e um limite numérico finito.')
        if not 1 <= values.get('min_samples', 3) <= 100:
            raise serializers.ValidationError('A amostra deve estar entre 1 e 100 jogos.')
        matches = selected_matches()
        if values.get('competition'):
            matches = matches.filter(competition=values['competition'])
        if values.get('season'):
            matches = filter_season(matches, values['season'])
        from django.db.models import Q
        if values.get('team'):
            matches = matches.filter(Q(home_team=values['team']) | Q(away_team=values['team']))
        else:
            matches = matches.filter(pk__in=c.PlayerMatchStat.objects.filter(player=values['player']).values('match_id'))
        if not matches.exists():
            raise serializers.ValidationError('Não há jogos selecionados para esse acompanhamento.')
        if attrs.get('season'):
            # Keep the FK as a representative edition; alert queries use its year interval.
            attrs['season'] = c.Season.objects.get(pk=matches.order_by('season_id').values_list('season_id', flat=True).first())
        return attrs

    def update(self, instance, validated_data):
        instance.seen = {}
        return super().update(instance, validated_data)


class NoticeSerializer(serializers.ModelSerializer):
    class Meta:
        model = SportsNotice
        fields = ['id', 'title', 'body', 'target', 'read_at', 'created_at']
        read_only_fields = ['id', 'title', 'body', 'target', 'created_at']
