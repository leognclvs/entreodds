"""Limite de pedidos por segundo ao Sofascore, configurável, com volta automática para 1/s ao primeiro bloqueio."""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)
SAFE_RATE = 1.0
_fallback = False  # depois de um 403/429 neste processo, nunca mais passa de SAFE_RATE


def rate():
    configured = float(getattr(settings, "SOFASCORE_REQUESTS_PER_SECOND", SAFE_RATE) or SAFE_RATE)
    return SAFE_RATE if _fallback else max(0.1, configured)


def interval():
    """Segundos mínimos entre dois pedidos."""
    return 1.0 / rate()


def register_block():
    """O Sofascore bloqueou: volta para o ritmo seguro (1/s) pelo resto deste processo."""
    global _fallback
    if rate() > SAFE_RATE:
        logger.warning("Sofascore bloqueou: voltando de %.1f para %.1f pedido(s)/s.", rate(), SAFE_RATE)
    _fallback = True
