"""Recalculate after final scores change, independently of public visits."""
import hashlib
import json
import logging
from datetime import timedelta
from django.utils import timezone
from django.db.models import Q
from apps.catalog import models as c
from . import client, qualification
from .models import ApiCache, TrackedLeague
from .season_forecast import forecast, live_forecast_games, live_forecast_revision, PRESENTATION_VERSION, PROFILES
from .tournament_forecast import profile_for
from apps.predictions.season_forecast import MODEL_VERSION, PROOFS_VERSION
from apps.predictions.tournament_sim import MODEL_VERSION as MIXED_MODEL_VERSION

logger = logging.getLogger(__name__)


def process_season_forecasts():
    for league in TrackedLeague.objects.filter(is_active=True):
        season = c.Season.objects.filter(sofascore_id=league.season_id).first()
        competition = c.Competition.objects.filter(sofascore_id=league.tournament_id).first()
        if not season or not competition or ((season.format or competition.format) != 'liga' and profile_for(league) is None):
            continue
        # Goals and elapsed live time invalidate the forecast before the final whistle.
        scores = list(c.Match.objects.filter(season=season, competition=competition, status='finished').order_by('pk').values_list('pk', 'home_team_id', 'away_team_id', 'home_score', 'away_score'))
        adjustments = list(c.StandingsAdjustment.objects.filter(season=season, competition=competition).order_by('pk').values_list('team_id', 'points_delta'))
        live = live_forecast_revision(live_forecast_games(league))
        source_keys = [f'{kind}:{league.tournament_id}:{league.season_id}' for kind in ('standings', 'fixtures', 'cuptrees')]
        sources = list(ApiCache.objects.filter(Q(cache_key__in=source_keys) | Q(cache_key__startswith=f'json-round:{league.tournament_id}:{league.season_id}:'))
                       .order_by('cache_key').values_list('cache_key', 'fetched_at'))
        rules = list(c.CompetitionRule.objects.filter(competition=competition).filter(Q(season=season) | Q(season=None)).order_by('pk').values())
        configuration = [competition.format, competition.format_config, season.format, season.format_config, rules,
                         PROFILES.get((league.tournament_id, league.season_id)), profile_for(league)]
        revision = hashlib.sha256(json.dumps([MODEL_VERSION, MIXED_MODEL_VERSION, PROOFS_VERSION, qualification.RULES_VERSION,
                                             PRESENTATION_VERSION, scores, adjustments, live, sources, configuration], default=str).encode()).hexdigest()
        key = f'forecast-job:{league.tournament_id}:{league.season_id}'
        previous = ApiCache.objects.filter(cache_key=key).first()
        if previous and previous.payload.get('revision') == revision:
            if previous.payload.get('ok') or previous.fetched_at > timezone.now() - timedelta(seconds=60):
                continue
        try:
            # A rule edit can arrive from another process while our short cache
            # still holds the old result. Recheck the actual inputs on revision.
            result = forecast(league, refresh=True)
            needs_table = not result.get('available') and (result.get('reason', '').startswith('O histórico de jogos') or result.get('reason', '').startswith('A classificação completa'))
            if needs_table and not (league.tournament_id == 17 and league.season_id == 96668):
                # Keep the final-result catalog and the authoritative table aligned.
                data = client.load_standings(league.tournament_id, league.season_id)
                if not isinstance(data, list) or not data or not any(table.get('rows') for table in data):
                    raise client.SofascoreError('Classificação final ainda não publicada.')
                ApiCache.objects.update_or_create(cache_key=f'standings:{league.tournament_id}:{league.season_id}', defaults={'kind': 'standings', 'payload': data, 'fetched_at': timezone.now()})
                result = forecast(league, refresh=True)
            state = dict(revision=revision, ok=bool(result.get('available')), detail=result.get('reason', ''), generated_at=result.get('generated_at'))
        except Exception as exc:
            logger.warning('Projeção pendente para %s: %s', league.slug, exc)
            state = dict(revision=revision, ok=False, detail=str(exc)[:300])
        ApiCache.objects.update_or_create(cache_key=key, defaults={'kind': 'forecast_status', 'payload': state, 'fetched_at': timezone.now()})
