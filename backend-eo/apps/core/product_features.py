"""Reversible product switches. Existing records and legacy implementations stay intact."""
from functools import wraps
from django.conf import settings
from django.core.exceptions import ValidationError


def legacy_games_enabled():
    return getattr(settings, 'LEGACY_GAME_FEATURES_ENABLED', False)


def legacy_games_only(function):
    @wraps(function)
    def guarded(*args, **kwargs):
        if not legacy_games_enabled():
            raise ValidationError('Este recurso está desativado.')
        return function(*args, **kwargs)
    return guarded


def restricted_feature(key):
    key = key.lower()
    return key in {'exclusive_pools', 'strategy_simulator'} or any(token in key for token in ('bolao', 'bolões', 'boloes', 'tackle', 'aposta', 'bet', 'stake', 'kelly', 'devig', 'backtest', 'premio', 'reward'))


class DormantGamesAdminMixin:
    def has_module_permission(self, request):
        return legacy_games_enabled() and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return legacy_games_enabled() and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return legacy_games_enabled() and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return legacy_games_enabled() and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return legacy_games_enabled() and super().has_delete_permission(request, obj)
