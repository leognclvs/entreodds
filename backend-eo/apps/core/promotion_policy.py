"""Block known betting referrals and explicit calls to bet without deleting stored content."""
import re
import unicodedata
from django.core.exceptions import ValidationError

PROMOTION_PATTERN = r'(?:(?:https?://|www\.)[^\s<>"\x27]*?(?:\.bet\.br\b|\b(?:bet365|betano|betfair|sportingbet|superbet|betnacional|pixbet|stake)\.(?:com|bet|io)\b)|\baposte\s+(?:agora|aqui|com)\b|\buse\s+(?:o\s+)?cupom\s+\w+.{0,60}\b(?:bet|aposta))'


def contains_betting_promotion(value):
    normalized = ''.join(c for c in unicodedata.normalize('NFKD', str(value or '').lower()) if not unicodedata.combining(c))
    return bool(re.search(PROMOTION_PATTERN, normalized, re.I))


def promotion_db_pattern():
    from django.db import connection
    return PROMOTION_PATTERN.replace(r'\b', r'\y') if connection.vendor == 'postgresql' else PROMOTION_PATTERN


def validate_no_betting_promotion(value):
    if isinstance(value, dict):
        for item in value.values():
            validate_no_betting_promotion(item)
    elif isinstance(value, list):
        for item in value:
            validate_no_betting_promotion(item)
    elif contains_betting_promotion(value):
        raise ValidationError('Links e chamadas promocionais de apostas não são permitidos.')
    return value
