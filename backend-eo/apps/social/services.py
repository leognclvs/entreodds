"""
Camada de serviço do app `social` — tradução das funções SQL `award_xp` e
`recalculate_user_stats` do projeto original.
"""

import math
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Count, Q, StdDev, Sum
from django.utils import timezone

from .models import Achievement, ActivityEvent, ReputationCategory, UserAchievement, UserStats, XPEvent

#: Valores padrão de XP por ação — réplica de
#: `SiteConfig.config["xp_values"]` no projeto original. Em produção, o
#: valor "de verdade" deveria vir de `SiteConfig.carregar().config`, com
#: este dict servindo de fallback; mantido simples aqui para não acoplar
#: `social` a `accounts` além do necessário.
XP_VALUES = {
    "daily_login": 5,
    "prediction_placed": 5,
    "prediction_won": 20,
    "profile_completed": 30,
    "bolao_joined": 10,
}


def xp_para_nivel(xp: int) -> int:
    """
    Converte XP acumulado em nível. A curva de XP necessária para alcançar
    o nível `n` é:

        xp_para_nivel(n) = 25n² + 75n

    (nível 2 exige 25·4+75·2 = 250 XP; nível 10 exige 25·100+75·10 = 3250
    XP — cada nível fica proporcionalmente mais caro que o anterior, uma
    curva quadrática clássica de sistemas de XP em jogos, que recompensa
    jogadores novos com progressão rápida e desacelera para jogadores
    veteranos).

    Para descobrir o NÍVEL a partir do XP acumulado, invertemos a fórmula
    (é uma equação do 2º grau em `n`: `25n² + 75n − xp = 0`) usando a
    fórmula de Bhaskara:

        n = (−75 + √(75² + 100·xp)) / 50

    arredondado para baixo (`floor`), com piso de 1 (todo usuário começa no
    nível 1, mesmo com 0 XP).
    """
    nivel = math.floor((-75 + math.sqrt(5625 + 100 * xp)) / 50)
    return max(1, nivel)


@transaction.atomic
def award_xp(*, user, action: str, amount: int | None = None, reference_id=None) -> UserStats:
    """
    Concede (ou remove, se `amount` for negativo) XP a um usuário, registra
    o evento em `XPEvent`, recalcula o nível e, se o nível mudou, registra
    um evento de atividade e desbloqueia a conquista `level_<n>`
    correspondente (se existir uma com esse `code` cadastrada).
    """
    if amount is None:
        amount = XP_VALUES.get(action, 0)

    XPEvent.objects.create(user=user, action=action, xp_amount=amount, reference_id=reference_id)

    stats, _created = UserStats.objects.get_or_create(user=user)
    stats.xp = max(0, stats.xp + amount)
    novo_nivel = xp_para_nivel(stats.xp)
    nivel_mudou = novo_nivel != stats.level
    stats.level = novo_nivel
    stats.save(update_fields=["xp", "level", "updated_at"])

    if nivel_mudou:
        ActivityEvent.objects.create(user=user, type="level_up", data={"level": novo_nivel})
        achievement = Achievement.objects.filter(code=f"level_{novo_nivel}").first()
        if achievement:
            UserAchievement.objects.get_or_create(user=user, achievement=achievement)

    return stats


# Fallback dos pesos/limiares de reputação, para bancos cujo `SiteConfig`
# ainda não tem as chaves `reputation_*` (linha criada antes desta config
# existir) — ver `_config_reputacao`.
_REPUTATION_WEIGHTS_PADRAO = {"roi": 0.35, "odds": 0.15, "consistency": 0.20, "tenure": 0.05, "recent": 0.25}
_REPUTATION_MIN_PREDICTIONS_PADRAO = 20
_REPUTATION_THRESHOLDS_PADRAO = {
    "prata": 15, "ouro": 30, "platina": 45, "diamante": 60, "mestre": 70, "elite": 80, "lendario": 90,
}


def _config_reputacao() -> tuple[dict, int, dict]:
    """
    Pesos/limiares/mínimo de previsões da fórmula de reputação —
    configuráveis por staff em `SiteConfig.config["reputation_weights"/
    "reputation_thresholds"/"reputation_min_predictions"]` (painel admin
    "Ranking"), com os `_PADRAO` acima como fallback.
    """
    from apps.accounts.models import SiteConfig

    config = SiteConfig.carregar().config
    pesos = config.get("reputation_weights") or _REPUTATION_WEIGHTS_PADRAO
    min_previsoes = config.get("reputation_min_predictions") or _REPUTATION_MIN_PREDICTIONS_PADRAO
    limiares = config.get("reputation_thresholds") or _REPUTATION_THRESHOLDS_PADRAO
    return pesos, min_previsoes, limiares


def _categoria_por_reputacao(reputacao: Decimal, limiares: dict) -> str:
    for categoria in ["lendario", "elite", "mestre", "diamante", "platina", "ouro", "prata"]:
        if reputacao >= limiares.get(categoria, _REPUTATION_THRESHOLDS_PADRAO[categoria]):
            return categoria
    return ReputationCategory.BRONZE


@transaction.atomic
def recalculate_user_stats(user) -> UserStats:
    """
    Recalcula TODAS as estatísticas de reputação de um usuário do zero, a
    partir do histórico completo de `apps.calculators.PublicPrediction`.
    Chamada sempre que um palpite é resolvido (ver `signals.py`) — nunca
    incrementalmente, para nunca divergir do estado real dos dados.

    A fórmula de reputação (0-100) é uma média ponderada de 5 sub-notas,
    cada uma normalizada para 0-100:

    1. **ROI** (peso 0.35): `50 + roi × 200`, clampado em [0,100] — um ROI
       de 0% vira nota 50 (neutro); +25% de ROI vira nota 100 (teto);
       -25% vira nota 0 (piso). Multiplicar por 200 faz a escala de ROI
       (tipicamente frações pequenas, tipo 0.05 = 5%) preencher a faixa
       0-100 de forma sensível a variações realistas de ROI em apostas.
    2. **Odds médias** (peso 0.15): `avg_odds × 20`, clampado em 100 — prevê
       um viés a favor de quem aposta em odds mais altas (mais difícil
       acertar), até um teto (odd média 5.0 já dá nota máxima).
    3. **Consistência** (peso 0.20): `100 − desvio_padrão(profit_units) × 20`
       — quanto mais IRREGULAR o lucro por aposta (desvio padrão alto),
       menor a nota; um apostador consistente pontua mais que um "tudo ou
       nada" com o mesmo ROI médio.
    4. **Tempo de casa/tenure** (peso 0.05): dias desde o cadastro ÷ 3.65
       (isto é, 100 pontos aos ~365 dias de conta) — um pequeno bônus por
       antiguidade, não um fator dominante.
    5. **Desempenho recente** (peso 0.25): igual à nota de ROI, mas usando
       só os palpites resolvidos nos últimos 30 dias — garante que a
       reputação reage à forma atual, não só ao histórico acumulado.

    O resultado da média ponderada passa por um **fator de amortecimento**
    (`damper`): `min(1, total_previsões / reputation_min_predictions)`. Um
    usuário com só 3 palpites resolvidos NUNCA alcança reputação alta,
    mesmo que os 3 tenham dado certo — precisa de pelo menos
    `reputation_min_predictions` (20 por padrão, configurável — ver
    `_config_reputacao`) resoluções para a reputação "valer o cálculo
    cheio". Isso evita que sorte de amostra pequena infle a reputação de um
    usuário novo.
    """
    from apps.calculators.models import PublicPrediction, ResultadoAposta

    resolvidas = PublicPrediction.objects.filter(
        user=user, status__in=[ResultadoAposta.GANHOU, ResultadoAposta.PERDEU],
    )
    # Um único `.aggregate()` com `Count(..., filter=Q(...))` para cada
    # contagem condicional — equivalente ao `COUNT(*) FILTER (WHERE ...)`
    # do Postgres original, e mais eficiente que rodar várias queries
    # separadas (uma consulta SQL só, com vários agregados calculados juntos).
    agregados = resolvidas.aggregate(
        total=Count("id"),
        wins=Count("id", filter=Q(status=ResultadoAposta.GANHOU)),
        losses=Count("id", filter=Q(status=ResultadoAposta.PERDEU)),
        profit=Sum("profit_units"),
        staked=Sum("stake_units"),
        avg_odds=Avg("odds"),
        stddev=StdDev("profit_units"),
    )
    total = agregados["total"] or 0
    wins = agregados["wins"] or 0
    losses = agregados["losses"] or 0
    voids = PublicPrediction.objects.filter(user=user, status=ResultadoAposta.ANULADA).count()
    profit = agregados["profit"] or Decimal(0)
    staked = agregados["staked"] or Decimal(0)
    avg_odds = agregados["avg_odds"]
    stddev = agregados["stddev"] or Decimal(0)

    roi = (profit / staked) if staked > 0 else Decimal(0)

    ha_30_dias = timezone.now() - timezone.timedelta(days=30)
    recentes = resolvidas.filter(resolved_at__gte=ha_30_dias)
    recentes_agg = recentes.aggregate(profit=Sum("profit_units"), staked=Sum("stake_units"))
    last30_staked = recentes_agg["staked"] or Decimal(0)
    last30_profit = recentes_agg["profit"] or Decimal(0)
    last30_roi = (last30_profit / last30_staked) if last30_staked > 0 else Decimal(0)
    last30_total = recentes.count()
    last30_wins = recentes.filter(status=ResultadoAposta.GANHOU).count()
    last30_win_rate = (Decimal(last30_wins) / last30_total) if last30_total > 0 else None

    # Sequências (streak): percorre em ordem cronológica de resolução.
    current_streak = best_streak = worst_streak = 0
    for status in resolvidas.order_by("resolved_at").values_list("status", flat=True):
        if status == ResultadoAposta.GANHOU:
            current_streak = max(current_streak, 0) + 1
        else:
            current_streak = min(current_streak, 0) - 1
        best_streak = max(best_streak, current_streak)
        worst_streak = min(worst_streak, current_streak)

    tenure_dias = (timezone.now().date() - user.date_joined.date()).days
    pesos, min_previsoes, limiares = _config_reputacao()

    if total == 0:
        reputacao = Decimal(0)
    else:
        roi_score = _clamp(Decimal(50) + roi * 200, 0, 100)
        odds_score = _clamp((avg_odds or Decimal(1)) * 20, 0, 100)
        consistency_score = _clamp(Decimal(100) - stddev * 20, 0, 100)
        tenure_score = _clamp(Decimal(tenure_dias) / Decimal("3.65"), 0, 100)
        recent_score = _clamp(Decimal(50) + last30_roi * 200, 0, 100)

        bruta = (
            roi_score * Decimal(str(pesos["roi"]))
            + odds_score * Decimal(str(pesos["odds"]))
            + consistency_score * Decimal(str(pesos["consistency"]))
            + tenure_score * Decimal(str(pesos["tenure"]))
            + recent_score * Decimal(str(pesos["recent"]))
        )
        amortecedor = min(Decimal(1), Decimal(total) / Decimal(min_previsoes))
        reputacao = round(bruta * amortecedor, 1)

    categoria = _categoria_por_reputacao(reputacao, limiares)

    stats, _created = UserStats.objects.update_or_create(
        user=user,
        defaults={
            "total_predictions": total, "wins": wins, "losses": losses, "voids": voids,
            "profit_units": profit, "roi": roi, "avg_odds": avg_odds,
            "current_streak": current_streak, "best_streak": best_streak, "worst_streak": worst_streak,
            "last_30d_win_rate": last30_win_rate, "last_30d_roi": last30_roi,
            "reputation": reputacao, "reputation_category": categoria,
        },
    )

    if categoria != ReputationCategory.BRONZE:
        achievement = Achievement.objects.filter(code=f"reputation_{categoria}").first()
        if achievement:
            UserAchievement.objects.get_or_create(user=user, achievement=achievement)

    codigos_por_marco = [
        ("predictions_1", total >= 1), ("predictions_10", total >= 10),
        ("predictions_50", total >= 50), ("predictions_100", total >= 100),
        ("streak_5", best_streak >= 5), ("streak_10", best_streak >= 10),
    ]
    for codigo, atingiu in codigos_por_marco:
        if atingiu:
            achievement = Achievement.objects.filter(code=codigo).first()
            if achievement:
                UserAchievement.objects.get_or_create(user=user, achievement=achievement)

    return stats


def _clamp(v: Decimal, lo: int, hi: int) -> Decimal:
    return max(Decimal(lo), min(Decimal(hi), v))


def sugerir_usuarios(user, limit: int = 5) -> list[dict]:
    """
    Réplica de `get_user_suggestions()` (função SQL do projeto original):
    sugere perfis públicos pra `user` seguir, com uma pontuação simples

        +3 se mora no mesmo país
        +2 se o nível (`UserStats.level`) difere em no máximo 2
        +3 se apostou na mesma competição "favorita" de `user` (a mais
           frequente entre seus palpites públicos dos últimos 90 dias)

    excluindo o próprio usuário, quem ele já segue/bloqueou, e quem o
    bloqueou. Desempate por reputação (maior primeiro).
    """
    from apps.accounts.models import Profile, ProfileVisibility
    from apps.calculators.models import PublicPrediction

    from .models import UserRelation

    country = getattr(getattr(user, "profile", None), "country", None) or None
    level = UserStats.objects.filter(user=user).values_list("level", flat=True).first()

    top_competition = (
        PublicPrediction.objects.filter(user=user, created_at__gte=timezone.now() - timedelta(days=90))
        .exclude(competition__isnull=True)
        .exclude(competition="")
        .values("competition")
        .annotate(total=Count("id"))
        .order_by("-total")
        .values_list("competition", flat=True)
        .first()
    )

    ja_relacionados = UserRelation.objects.filter(actor=user, relation_type__in=["following", "blocked"]).values_list("target_id", flat=True)
    bloqueado_por = UserRelation.objects.filter(target=user, relation_type="blocked").values_list("actor_id", flat=True)

    candidatos = (
        Profile.objects.filter(visibility=ProfileVisibility.PUBLIC)
        .exclude(user=user)
        .exclude(user_id__in=list(ja_relacionados))
        .exclude(user_id__in=list(bloqueado_por))
        .select_related("user")
    )

    stats_por_usuario = {s.user_id: s for s in UserStats.objects.filter(user__in=[c.user_id for c in candidatos])}

    competidores_da_competicao: set = set()
    if top_competition:
        competidores_da_competicao = set(
            PublicPrediction.objects.filter(
                competition=top_competition, created_at__gte=timezone.now() - timedelta(days=90)
            ).values_list("user_id", flat=True)
        )

    resultado = []
    for perfil in candidatos:
        stats = stats_por_usuario.get(perfil.user_id)
        pontuacao = 0
        if country and perfil.country == country:
            pontuacao += 3
        if level is not None:
            nivel_candidato = stats.level if stats else 1
            if abs(nivel_candidato - level) <= 2:
                pontuacao += 2
        if top_competition and perfil.user_id in competidores_da_competicao:
            pontuacao += 3

        resultado.append(
            {
                "user_id": perfil.user_id,
                "username": perfil.username,
                "name": perfil.name,
                "avatar": perfil.avatar.url if perfil.avatar else None,
                "level": stats.level if stats else 1,
                "reputation": stats.reputation if stats else Decimal(0),
                "score": pontuacao,
            }
        )

    resultado.sort(key=lambda r: (r["score"], r["reputation"]), reverse=True)
    return resultado[:limit]

