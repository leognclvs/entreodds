"""
Sinais deste app + o receiver que reage à resolução de um palpite público
(mesmo padrão de desacoplamento de `apps.calculators.signals` — ver a
docstring de lá). A Liga precisa saber quando um palpite foi resolvido para
somar pontos ao usuário, mas `apps.calculators` não precisa saber que a
Liga existe.
"""

from django.dispatch import Signal, receiver

from apps.calculators.signals import public_prediction_resolved

#: Disparado por `services.processar_fim_temporada`. kwargs: `temporada`,
#: `recompensas` (lista de {user, divisao, tackle_amount}) — `apps.billing`
#: escuta este sinal para creditar o Tackle (mesmo papel de
#: `apps.boloes.signals.bolao_finalized`).
liga_temporada_finalizada = Signal()


@receiver(public_prediction_resolved)
def registrar_pontos_liga(sender, prediction, **kwargs):
    """Toda resolução de palpite público (ganhou/perdeu/anulada) conta pontos na Liga — ver `services.registrar_pontos`."""
    # Import local (não no topo do módulo) de propósito: `services.py`
    # importa `liga_temporada_finalizada` DESTE módulo para poder disparar
    # o sinal — um import no topo aqui criaria um ciclo (`signals` →
    # `services` → `signals`). Adiar o import para dentro da função quebra
    # o ciclo sem precisar mover o `Signal` para um terceiro módulo.
    from .services import registrar_pontos

    registrar_pontos(user=prediction.user, prediction=prediction)
