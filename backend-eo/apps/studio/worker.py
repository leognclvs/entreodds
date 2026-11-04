"""Idempotent, in-app sports alerts and honorary scoring; no paid predictions."""
import logging
from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.billing.services import premium_feature
from apps.catalog import models as c
from apps.catalog.profiles import selected_matches
from apps.liga.models import LigaTemporada
from apps.sofascore.models import ApiCache
from apps.sofascore.live_overlay import match_header
from .models import SportsWatch, SportsNotice
from .analysis import AnalysisInput, analyze
from .seasons import filter_season
from .community import reconcile, close_season

logger = logging.getLogger(__name__)


def notice(watch, key, title, body, target='/estudio'):
    SportsNotice.objects.get_or_create(user=watch.user, dedup_key=f'{watch.pk}:{key}',
        defaults=dict(watch=watch, title=title, body=body, target=target))


@transaction.atomic
def process_watch(identifier):
    watch = SportsWatch.objects.select_for_update().select_related('user', 'team', 'player').get(pk=identifier)
    if not watch.active or not premium_feature(watch.user, 'studio_alerts'):
        return
    if watch.kind == 'metric':
        obj = watch.team or watch.player
        values = dict(kind='teams' if watch.team_id else 'players', entities=[str(obj.pk)], metric=watch.metric_key)
        for field in ('competition', 'season'):
            if getattr(watch, field + '_id'):
                values[field] = getattr(watch, field + '_id')
        params = AnalysisInput(data=values)
        params.is_valid(raise_exception=True)
        result = analyze(params.validated_data)['profiles'][0]
        metric = next((m for m in result['metrics'] if m['key'] == watch.metric_key), None)
        reached = bool(metric and metric['samples'] >= watch.min_samples and
                       (metric['average'] >= watch.threshold if watch.direction == 'above' else metric['average'] <= watch.threshold))
        if reached and watch.seen.get('reached') is False:
            key = f'metric:{timezone.now().isoformat()}'
            notice(watch, key, f'{obj.name}: limite alcançado', f'{metric["label"]}: média {metric["average"]}, em {metric["samples"]} jogos.')
        watch.seen = {'reached': reached}
    else:
        matches = selected_matches().filter(Q(home_team=watch.team) | Q(away_team=watch.team), date__gte=timezone.now()-timedelta(days=7))
        matches = filter_season(matches, watch.season)
        if watch.competition_id:
            matches = matches.filter(competition_id=watch.competition_id)
        seen = dict(watch.seen)
        for game in matches.order_by('-date')[:100]:
            key = str(game.pk)
            if watch.kind == 'lineup':
                published = bool(c.PlayerMatchStat.objects.filter(match=game).exists() or
                    ApiCache.objects.filter(cache_key=f'event-lineups:{game.sofascore_id}').exists())
            else:
                published = match_header(game).get('status', {}).get('type') == 'finished'
            # Initial baseline never sends historical events. Later transitions are deduplicated.
            if published and (seen.get(key) is False or key not in seen and game.date >= watch.created_at and seen.get('_initialized')):
                notice(watch, f'{watch.kind}:{key}', 'Escalação publicada' if watch.kind == 'lineup' else 'Partida encerrada',
                       f'{game.home_team_name} × {game.away_team_name}', f'/partidas/{game.sofascore_id or game.pk}')
            seen[key] = published
        seen['_initialized'] = True
        watch.seen = seen
    watch.save(update_fields=['seen'])


def process_sports_features():
    for season in LigaTemporada.objects.filter(is_honorific=True, status='ativa'):
        try:
            reconcile(season)
            if timezone.now() >= season.data_fim:
                from rest_framework.exceptions import ValidationError
                try:
                    close_season(season)
                except ValidationError:
                    pass  # An unresolved postponed game keeps the month open.
        except Exception:
            logger.exception('Falha na conferência da Liga %s', season.pk)
    for identifier in SportsWatch.objects.filter(active=True).values_list('pk', flat=True).iterator():
        try:
            process_watch(identifier)
        except Exception:
            logger.exception('Falha no acompanhamento esportivo %s', identifier)
