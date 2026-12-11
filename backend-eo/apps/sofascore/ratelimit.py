"""Limite de pedidos por segundo ao Sofascore, configurável, com volta automática para 1/s ao primeiro bloqueio."""
import logging
import json
import socket
import time
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)
SAFE_RATE = 1.0
_fallback = False  # depois de um 403/429 neste processo, nunca mais passa de SAFE_RATE
BLOCK_MINUTES = 90
# O IP é o mesmo para todos os processos deste computador: o bloqueio vale para todos (e não para outras máquinas, como o servidor).
_BLOCK_KEY = f"sofascore:block:{socket.gethostname()}"
_memo = (0.0, None)


def rate():
    if _fallback:
        return SAFE_RATE
    configured = float(getattr(settings, "SOFASCORE_REQUESTS_PER_SECOND", SAFE_RATE) or SAFE_RATE)
    control_file = getattr(settings, "SOFASCORE_RATE_CONTROL_FILE", "")
    if control_file:
        try:
            value = json.loads(Path(control_file).read_text(encoding="utf-8"))["requests_per_second"]
            configured = value if type(value) in (int, float) and value in (1, 2) else SAFE_RATE
        except (OSError, ValueError, KeyError, TypeError):
            configured = SAFE_RATE
    return max(0.1, configured)


def interval():
    """Segundos mínimos entre dois pedidos."""
    return 1.0 / rate()


def register_block(retry_after=None):
    """O Sofascore bloqueou: volta para o ritmo seguro (1/s) pelo resto deste processo."""
    global _fallback
    if rate() > SAFE_RATE:
        logger.warning("Sofascore bloqueou: voltando de %.1f para %.1f pedido(s)/s.", rate(), SAFE_RATE)
    _fallback = True
    global _memo
    try:
        from django.utils import timezone
        from .models import ApiCache
        until = timezone.now() + timedelta(minutes=BLOCK_MINUTES)
        if retry_after:
            try:
                text = str(retry_after).strip()
                requested = (timezone.now() + timedelta(seconds=int(text))) if text.isdigit() else parsedate_to_datetime(text)
                until = max(until, requested)
            except (ValueError, TypeError, OverflowError):
                pass
        previous = ApiCache.objects.filter(cache_key=_BLOCK_KEY).first()
        if previous:
            from django.utils.dateparse import parse_datetime
            try:
                old_until = parse_datetime((previous.payload or {}).get("until") or "")
                if old_until:
                    until = max(until, old_until)
            except (ValueError, TypeError):
                pass
        ApiCache.objects.update_or_create(cache_key=_BLOCK_KEY, defaults={"kind": "block", "payload": {"until": until.isoformat()}, "fetched_at": timezone.now()})
        _memo = (0.0, None)
    except Exception:  # banco indisponível: o bloqueio continua valendo só neste processo
        logger.warning("Não foi possível registrar o bloqueio compartilhado.")


def shared_block_until():
    """Fim do bloqueio registrado por qualquer processo deste computador, ou None. Consulta o banco no máximo a cada
    `SOFASCORE_BLOCK_CHECK_SECONDS` (5 s por padrão)."""
    global _memo
    now = time.monotonic()
    if now - _memo[0] < float(getattr(settings, "SOFASCORE_BLOCK_CHECK_SECONDS", 5)):
        return _memo[1]
    value = None
    try:
        from django.utils import timezone
        from django.utils.dateparse import parse_datetime
        from .models import ApiCache
        row = ApiCache.objects.filter(cache_key=_BLOCK_KEY).first()
        until = parse_datetime((row.payload or {}).get("until") or "") if row else None
        value = until if until and until > timezone.now() else None
    except Exception:
        value = None
    _memo = (now, value)
    return value
