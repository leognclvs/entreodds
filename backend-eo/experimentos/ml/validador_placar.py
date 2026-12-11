"""Validador GENÉRICO de placar (pré-registro v2 da triagem, H104). Olha SÓ o valor gravado do placar; não usa modelo, previsão nem resultado de candidato.

Um jogo tem PLACAR INVÁLIDO se o placar do mandante OU o do visitante for: ausente, não numérico, não inteiro, negativo ou maior que 15."""
import math

MAX_GOLS_PLAUSIVEL = 15


def motivo_valor(valor) -> str | None:
    """Motivo de um valor de placar ser inválido; `None` se for válido."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return "ausente"
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return "nao_numerico"
    if math.isnan(x):
        return "ausente"
    if math.isinf(x) or x != int(x):
        return "nao_inteiro"
    if x < 0:
        return "negativo"
    if x > MAX_GOLS_PLAUSIVEL:
        return "acima_de_15"
    return None


def motivo_jogo(casa, fora) -> str | None:
    """Motivo de o PLACAR DO JOGO ser inválido (junta os dois lados); `None` se válido."""
    partes = [f"{lado}:{m}" for lado, v in (("casa", casa), ("fora", fora)) if (m := motivo_valor(v))]
    return "; ".join(partes) or None
