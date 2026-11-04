"""Shared season periods across competitions, independent of edition IDs."""
import re
from uuid import UUID

from rest_framework import serializers
from apps.catalog.models import Season


def season_key(season):
    return str(season.year_start) if season.year_start == season.year_end else f'{season.year_start}/{season.year_end}'


class SeasonPeriodField(serializers.CharField):
    def to_internal_value(self, data):
        if isinstance(data, UUID):
            data = str(data)
        value = super().to_internal_value(data)
        if re.fullmatch(r'\d{4}(?:/\d{4})?', value):
            years = list(map(int, value.split('/')))
            if years[0] > 0 and (len(years) == 1 or years[1] > years[0]):
                return value
            raise serializers.ValidationError('Informe um ano ou intervalo de temporada válido.')
        # Existing studies and integrations may still send a specific edition UUID.
        identifier = serializers.UUIDField().run_validation(value)
        season = Season.objects.filter(pk=identifier).first()
        if season is None:
            raise serializers.ValidationError('Temporada não encontrada.')
        return season_key(season)

    def to_representation(self, value):
        return season_key(value) if isinstance(value, Season) else str(value)


def filter_season(rows, period):
    if not period:
        return rows
    if isinstance(period, Season):
        period = season_key(period)
    elif not re.fullmatch(r'\d{4}(?:/\d{4})?', str(period)):
        period = SeasonPeriodField().run_validation(str(period))
    years = list(map(int, period.split('/')))
    return rows.filter(season__year_start=years[0], season__year_end=years[-1])


def season_choices(rows):
    # Clear model ordering before DISTINCT so names and UUIDs cannot duplicate a period.
    periods = Season.objects.filter(pk__in=rows.values('season_id')).order_by(
        '-year_start', '-year_end').values_list('year_start', 'year_end').distinct()
    return [{'id': key, 'name': key} for start, end in periods
            for key in [str(start) if start == end else f'{start}/{end}']]
