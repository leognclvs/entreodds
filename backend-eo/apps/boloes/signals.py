"""
Sinal disparado quando um bolão é finalizado — mesmo padrão de desacoplamento
usado em `apps.calculators.signals` (ver a docstring de lá para o raciocínio
completo). `apps.boloes` não precisa saber que `apps.billing` existe para
distribuir os prêmios em Tackle: só dispara o sinal com o ranking final, e
quem quiser reagir (billing, hoje) se inscreve.
"""

from django.dispatch import Signal

#: Disparado por `services.finalize_bolao`. kwargs: `bolao` (instância),
#: `ranking` (lista de `BolaoParticipant`, ordenada por posição final).
bolao_finalized = Signal()
