"""
Camada de serviço do app `boloes` — tradução das funções SQL
`join_bolao`/`place_bolao_prediction`/`resolve_bolao_prediction`/
`finalize_bolao` do projeto original (versão redesenhada, multi-mercado).
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.core.product_features import legacy_games_only

from apps.catalog.models import Match
from apps.predictions.services import gerar_previsao_partida

from .models import Bolao, BolaoMatch, BolaoMatchOdds, BolaoParticipant, BolaoPrediction, BolaoPredictionStatus, BolaoStatus
from .signals import bolao_finalized

#: Um mercado/linha por categoria — mesmas 5 categorias descritas na docstring de
#: `models.BolaoMatchOdds` (1X2 + Ambos Marcam + Over/Under Total + Escanteios + Cartões).
#: `linha` é `None` para mercados sem linha (1X2, BTTS — pega TODOS os outcomes do mercado);
#: quando preenchida, filtra só os outcomes cujo rótulo cita aquela linha (ex.: "Over 2.5"),
#: porque o motor gera várias linhas por mercado (`over-under-total` tem 6, ver `engine.
#: TOTAL_GOALS_LINES`) e um bolão casual não precisa de todas.
_MERCADOS_DO_BOLAO = [
    ("1x2", "Resultado Final", None),
    ("btts", "Ambos Marcam", None),
    ("over-under-total", "Over / Under (Total)", "2.5"),
    ("corners-ou", "Escanteios Over / Under", "9.5"),
    ("cards-ou", "Cartões Over / Under", "3.5"),
]

#: Piso da constraint `bolao_match_odds_minima` (`odds__gte=1.01`, ver models.py) — o motor
#: pode devolver uma odd justa ligeiramente abaixo disso para um favorito muito forte
#: (probabilidade perto de 1.0), então toda odd gravada aqui passa por este piso.
_ODDS_MINIMA = Decimal("1.01")


@transaction.atomic
@legacy_games_only
def join_bolao(*, user, bolao: Bolao) -> BolaoParticipant:
    """Inscreve o usuário no bolão com o saldo inicial de fichas configurado — idempotente (entrar de novo não reseta o saldo)."""
    if bolao.status not in (BolaoStatus.AGUARDANDO, BolaoStatus.ATIVO):
        raise ValidationError("Este bolão não está disponível para participação.")

    participant, _created = BolaoParticipant.objects.get_or_create(
        bolao=bolao, user=user, defaults={"fichas_balance": bolao.initial_fichas},
    )
    return participant


@transaction.atomic
@legacy_games_only
def place_bolao_prediction(*, user, match: BolaoMatch, market_id_legado: str, outcome_label: str, fichas_wager: int) -> BolaoPrediction:
    """
    Registra (ou substitui) o palpite do usuário num mercado de uma partida
    do bolão, debitando as fichas apostadas do saldo do participante
    (entrando automaticamente no bolão se ainda não tiver entrado). Trocar
    um palpite já existente no MESMO mercado devolve a aposta antiga antes
    de debitar a nova — o usuário nunca fica com fichas "presas" em dois
    palpites simultâneos para a mesma pergunta.
    """
    if fichas_wager <= 0:
        raise ValidationError("A aposta em fichas precisa ser maior que zero.")
    if match.bolao.status != BolaoStatus.ATIVO:
        raise ValidationError("Este bolão não está ativo.")
    if match.status == "encerrado":
        raise ValidationError("Esta partida já foi encerrada.")
    if match.match_date <= timezone.now():
        raise ValidationError("Esta partida já começou.")

    try:
        odds_row = BolaoMatchOdds.objects.get(bolao_match=match, market_id_legado=market_id_legado, outcome_label=outcome_label)
    except BolaoMatchOdds.DoesNotExist as exc:
        raise ValidationError("Mercado/resultado inválido para esta partida.") from exc

    participant = (
        BolaoParticipant.objects.select_for_update().filter(bolao=match.bolao, user=user).first()
    )
    if participant is None:
        participant = BolaoParticipant.objects.create(bolao=match.bolao, user=user, fichas_balance=match.bolao.initial_fichas)

    existente = BolaoPrediction.objects.filter(match=match, user=user, market_id_legado=market_id_legado).first()
    saldo_disponivel = participant.fichas_balance + (existente.fichas_wager if existente else 0)
    if saldo_disponivel < fichas_wager:
        raise ValidationError("Fichas insuficientes.")

    if existente:
        participant.fichas_balance = participant.fichas_balance + existente.fichas_wager - fichas_wager
        participant.save(update_fields=["fichas_balance"])
        existente.outcome_label = outcome_label
        existente.fichas_wager = fichas_wager
        existente.odds_at_time = odds_row.odds
        existente.created_at = timezone.now()
        existente.save(update_fields=["outcome_label", "fichas_wager", "odds_at_time", "created_at"])
        return existente

    participant.fichas_balance -= fichas_wager
    participant.total_predictions += 1
    participant.save(update_fields=["fichas_balance", "total_predictions"])

    return BolaoPrediction.objects.create(
        bolao=match.bolao, match=match, user=user, market_id_legado=market_id_legado,
        outcome_label=outcome_label, fichas_wager=fichas_wager, odds_at_time=odds_row.odds,
    )


@transaction.atomic
@legacy_games_only
def resolve_bolao_prediction(*, prediction: BolaoPrediction, status: str, points_earned: int) -> BolaoPrediction:
    """
    Marca um palpite como resolvido e credita fichas/pontos ao participante.
    Chamada pelo admin (manualmente) ou por um processo automático que
    compara o resultado real da partida sincronizada com o outcome apostado
    — a DECISÃO de "correto/errado/anulado" já vem pronta de fora (não é
    recalculada aqui, réplica do original: esta função só move fichas, quem
    decide o resultado é quem a chama).
    """
    if status not in (BolaoPredictionStatus.GANHOU, BolaoPredictionStatus.PERDEU, BolaoPredictionStatus.ANULADA):
        raise ValidationError("status precisa ser 'ganhou', 'perdeu' ou 'anulada'.")
    if prediction.status != BolaoPredictionStatus.PENDENTE:
        return prediction  # já resolvido — idempotente, não credita duas vezes

    prediction.status = status
    prediction.points_earned = points_earned
    prediction.resolved_at = timezone.now()
    prediction.save(update_fields=["status", "points_earned", "resolved_at"])

    participant = BolaoParticipant.objects.select_for_update().get(bolao=prediction.bolao, user=prediction.user)
    if status == BolaoPredictionStatus.GANHOU:
        participant.fichas_balance += points_earned
        participant.total_points += points_earned
        participant.total_correct += 1
        participant.save(update_fields=["fichas_balance", "total_points", "total_correct"])
    elif status == BolaoPredictionStatus.ANULADA:
        # Mercado não pôde ser resolvido (ex.: estatística nunca chegou) — devolve a ficha apostada.
        participant.fichas_balance += prediction.fichas_wager
        participant.save(update_fields=["fichas_balance"])
    # 'perdeu': nada a creditar — a ficha já saiu do saldo em place_bolao_prediction.

    # Fecha a partida do bolão quando não sobra nenhum palpite pendente nela.
    if not BolaoPrediction.objects.filter(match=prediction.match, status=BolaoPredictionStatus.PENDENTE).exists():
        prediction.match.status = "encerrado"
        prediction.match.save(update_fields=["status"])

    return prediction


@transaction.atomic
@legacy_games_only
def resolve_bolao_market(*, match: BolaoMatch, market_id_legado: str, winning_outcome_label: str | None) -> list[BolaoPrediction]:
    """
    Resolve TODOS os palpites PENDENTES de UM mercado de uma partida do
    bolão de uma vez, a partir do resultado real informado por staff — em
    vez de precisar chamar `resolve_bolao_prediction` um a um pra cada
    participante que apostou naquele mercado (impraticável num bolão com
    dezenas de participantes).

    `winning_outcome_label=None` anula o mercado inteiro (ex.: estatística
    necessária pra decidir nunca chegou) — todo mundo recebe as fichas de
    volta via `resolve_bolao_prediction(status="anulada", ...)`.

    Pontuação de quem acertou: `fichas_wager × odds_at_time` (arredondado) —
    o pagamento padrão de aposta de odds fixas, JÁ incluindo a devolução da
    ficha apostada (ver a conta completa na docstring de
    `resolve_bolao_prediction`).
    """
    predictions = BolaoPrediction.objects.select_for_update().filter(
        match=match, market_id_legado=market_id_legado, status=BolaoPredictionStatus.PENDENTE,
    )
    resolvidos = []
    for prediction in predictions:
        if winning_outcome_label is None:
            status, pontos = BolaoPredictionStatus.ANULADA, 0
        elif prediction.outcome_label == winning_outcome_label:
            status, pontos = BolaoPredictionStatus.GANHOU, round(prediction.fichas_wager * float(prediction.odds_at_time))
        else:
            status, pontos = BolaoPredictionStatus.PERDEU, 0
        resolvidos.append(resolve_bolao_prediction(prediction=prediction, status=status, points_earned=pontos))
    return resolvidos


@transaction.atomic
@legacy_games_only
def finalize_bolao(bolao: Bolao) -> list[BolaoParticipant]:
    """
    Encerra o bolão e devolve o ranking final (participantes ordenados por
    pontuação, critério de desempate por ordem de entrada). Não distribui
    prêmios em Tackle aqui — dispara `bolao_finalized`, e é
    `apps.billing` quem escuta esse sinal e faz a distribuição (ver
    docstring de `signals.py`).
    """
    ranking = list(
        BolaoParticipant.objects.filter(bolao=bolao).select_related("user").order_by("-total_points", "joined_at")
    )

    bolao.status = BolaoStatus.FINALIZADO
    bolao.save(update_fields=["status", "updated_at"])

    bolao_finalized.send(sender=Bolao, bolao=bolao, ranking=ranking)
    return ranking


def _outcomes_do_mercado(markets, market_id: str, linha: str | None):
    mercado = next((m for m in markets if m.id == market_id), None)
    if mercado is None:
        return []
    if linha is None:
        return mercado.outcomes
    # Rótulos do motor incluem a linha no texto (ex.: "Over 2.5", "Corners Over 9.5") — filtra
    # por substring em vez de reconstruir o rótulo exato, que varia por mercado.
    return [o for o in mercado.outcomes if linha in o.label]


@transaction.atomic
@legacy_games_only
def pull_matches_into_bolao(bolao: Bolao, match_ids: list[str]) -> dict:
    """
    Puxa partidas REAIS do catálogo (`apps.catalog.Match`) para dentro de um
    bolão: cria a `BolaoMatch` (cópia desnormalizada dos times/data) e gera
    as ~11 linhas de odds dos 5 mercados padrão do bolão
    (`_MERCADOS_DO_BOLAO`) usando o motor de previsão
    (`apps.predictions.services.gerar_previsao_partida`) — nunca odds
    digitadas à mão.

    Idempotente por partida: já puxada é só contada em `ja_existentes`, não
    duplica. Partida sem histórico suficiente para o motor prever
    (`gerar_previsao_partida` devolve `None`) entra em `sem_previsao` e é
    pulada — puxar de novo mais tarde, quando houver histórico, funciona
    normalmente.
    """
    criadas = 0
    ja_existentes = 0
    sem_previsao: list[str] = []

    for match_id in match_ids:
        match = Match.objects.filter(pk=match_id).first()
        if match is None:
            continue
        if BolaoMatch.objects.filter(bolao=bolao, source_match=match).exists():
            ja_existentes += 1
            continue

        previsao = gerar_previsao_partida(match)
        if previsao is None:
            sem_previsao.append(str(match_id))
            continue

        bolao_match = BolaoMatch.objects.create(
            bolao=bolao, source_match=match,
            home_team=match.home_team_name, away_team=match.away_team_name,
            match_date=match.date,
        )

        linhas_odds = []
        for market_id, market_name, linha in _MERCADOS_DO_BOLAO:
            for outcome in _outcomes_do_mercado(previsao.markets, market_id, linha):
                linhas_odds.append(BolaoMatchOdds(
                    bolao_match=bolao_match,
                    market_id_legado=market_id,
                    market_name=market_name,
                    outcome_label=outcome.label,
                    odds=max(_ODDS_MINIMA, outcome.fair_odd),
                    fair_probability=Decimal(str(outcome.probability)),
                ))
        BolaoMatchOdds.objects.bulk_create(linhas_odds)
        criadas += 1

    return {"criadas": criadas, "ja_existentes": ja_existentes, "sem_previsao": sem_previsao}
