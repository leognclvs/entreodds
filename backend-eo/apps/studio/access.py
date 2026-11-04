from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from apps.billing.services import premium_feature

FEATURES = ['studio_compare', 'studio_filters', 'studio_scenarios', 'studio_saved',
            'studio_reports', 'studio_charts', 'studio_alerts', 'premium_editorial']


def league_enabled():
    return bool(settings.HONOR_LEAGUE_ENABLED)


def require_feature(user, key):
    if not premium_feature(user, key):
        raise PermissionDenied('Este recurso requer uma assinatura Premium válida.')


def require_league(user):
    if not league_enabled() and not (user.is_authenticated and user.is_staff):
        raise PermissionDenied('A Liga está em preparação.')
