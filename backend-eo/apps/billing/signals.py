"""
Receiver que conecta `billing` ao sinal `bolao_finalized` de `apps.boloes`
(ver a docstring de `apps.boloes.signals` para o porquê do desacoplamento).
É aqui — não em `apps.boloes` — que a premiação em Tackle é distribuída,
porque só `billing` sabe como mexer em `UserTackle`/`TackleTransaction`.
"""

from django.dispatch import receiver
from apps.core.product_features import legacy_games_enabled

from apps.boloes.signals import bolao_finalized
from apps.liga.signals import liga_temporada_finalizada

from .models import TackleTransactionType
from .services import admin_adjust_tackle


@receiver(bolao_finalized)
def distribuir_premios_do_bolao(sender, bolao, ranking, **kwargs):
    """
    Para cada entrada de `bolao.prize_config` (formato `[{"position": 1,
    "tackle": 500}, ...]`), credita o valor em Tackle ao participante que
    ficou naquela posição do ranking final (`ranking` já vem ordenado por
    pontuação, do 1º lugar em diante).
    """
    if not legacy_games_enabled():
        return
    for premio in (bolao.prize_config or []):
        posicao = premio.get("position")
        valor_tackle = premio.get("tackle")
        if not posicao or not valor_tackle or valor_tackle <= 0:
            continue
        indice = posicao - 1
        if 0 <= indice < len(ranking):
            participante = ranking[indice]
            admin_adjust_tackle(
                user=participante.user,
                amount=valor_tackle,
                type=TackleTransactionType.BOLAO_PRIZE,
                description=f"{bolao.name} — {posicao}º lugar",
                reference_id=bolao.id,
            )


@receiver(liga_temporada_finalizada)
def distribuir_recompensas_da_liga(sender, temporada, recompensas, **kwargs):
    """Credita o Tackle de cada recompensa da Liga concedida ao processar o fim de uma temporada (ver `apps.liga.services.processar_fim_temporada`)."""
    if not legacy_games_enabled() or getattr(temporada, 'is_honorific', False):
        return
    for recompensa in recompensas:
        if recompensa["tackle_amount"] <= 0:
            continue
        admin_adjust_tackle(
            user=recompensa["user"],
            amount=recompensa["tackle_amount"],
            type=TackleTransactionType.LIGA_RECOMPENSA,
            description=f"Liga — {temporada} — {recompensa['divisao'].nome}",
            reference_id=temporada.id,
        )
