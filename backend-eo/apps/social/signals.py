"""
Receivers que conectam `social` aos sinais disparados por
`apps.calculators` (ver a docstring de `apps.calculators.signals` para o
porquê da comunicação ser via sinais, e não import direto).

Ao ser importado (pelo `AppConfig.ready()` de `apps/social/apps.py`), este
módulo registra as duas funções abaixo como "ouvintes" dos sinais
`public_prediction_placed`/`public_prediction_resolved` — o Django as chama
automaticamente sempre que `apps.calculators.services` dispara esses sinais,
sem que `calculators` precise saber que `social` existe.
"""

from django.dispatch import receiver

from apps.calculators.signals import public_prediction_placed, public_prediction_resolved

from .services import award_xp, recalculate_user_stats


@receiver(public_prediction_placed)
def conceder_xp_por_palpite(sender, prediction, **kwargs):
    """Dá XP só por PARTICIPAR (registrar um palpite) — réplica de `award_xp(user, 'prediction_placed', ...)` no `place_public_prediction` original."""
    award_xp(user=prediction.user, action="prediction_placed")


@receiver(public_prediction_resolved)
def processar_resolucao_de_palpite(sender, prediction, **kwargs):
    """
    Ao resolver um palpite: dá XP extra se ganhou, e SEMPRE recalcula as
    estatísticas de reputação do usuário (ganhando, perdendo ou anulando —
    a reputação e as sequências de acerto/erro mudam nos três casos).
    """
    if prediction.status == "ganhou":
        award_xp(user=prediction.user, action="prediction_won")

    recalculate_user_stats(prediction.user)
