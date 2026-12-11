from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.core.permissions import IsOwnerOrStaff, IsStaffOnly, IsStaffOrReadOnly

from .models import Achievement, ActivityEvent, Comment, FeedPollVote, FeedPost, Notification, RelationType, UserAchievement, UserRelation, UserStats
from .serializers import (
    AchievementSerializer,
    ActivityEventSerializer,
    CommentSerializer,
    FeedPostSerializer,
    GrantRankingRewardsSerializer,
    NotificationSerializer,
    RankingEntrySerializer,
    UserAchievementSerializer,
    UserRelationSerializer,
    UserStatsSerializer,
    UserSuggestionSerializer,
)
from .services import award_xp, sugerir_usuarios


class UserStatsViewSet(ReadOnlyModelViewSet):
    """Só leitura — sempre calculado por `apps.social.services.recalculate_user_stats`, nunca editado à mão."""

    queryset = UserStats.objects.select_related("user__profile").all()
    serializer_class = UserStatsSerializer
    permission_classes = [AllowAny]
    lookup_field = "user_id"


#: Nível mais granular ao mais amplo aceito em `?scope=` — "amigos"/"seguindo" NUNCA existiram de
#: verdade nem no projeto original (o próprio `globalRankingService.ts` de lá já devolvia vazio
#: pra esses dois, com a nota "Fase 2, ainda não construído" — não é um recorte que faltou aqui).
ESCOPOS_TEMPORAIS = {"semana", "mes", "temporada"}
ESCOPOS_VALIDOS = {"geral", "semana", "mes", "temporada", "campeonato", "pais"}


class GlobalRankingView(APIView):
    """
    GET /api/social/ranking/?scope=geral|semana|mes|temporada|campeonato|pais
        &competition=<nome>&country=<país>&min_predictions=5&search=joao

    `scope=geral` (padrão) é o "fast path": lê direto de `UserStats`
    (agregado incremental, sempre em dia — ver
    `apps.social.services.recalculate_user_stats`), sem agregar nada na
    hora. Os demais escopos agregam `apps.calculators.PublicPrediction` sob
    demanda, filtrando por janela de tempo (semana/mês/temporada — desde
    1º de julho do ano corrente, ou do anterior se ainda não chegou lá,
    réplica do "ano futebolístico europeu" do original),
    competição (`?competition=`) ou país do perfil (`?country=`) — e
    ordenam por ROI no recorte, não por reputação (que é sempre a
    carreira inteira). Reputação/nível/sequência exibidos continuam sendo
    os de carreira (não recalculados por escopo) — só a lista e a ordem
    mudam.
    """

    permission_classes = [AllowAny]
    serializer_class = RankingEntrySerializer

    def get(self, request):
        scope = request.query_params.get("scope", "geral")
        if scope not in ESCOPOS_VALIDOS:
            return Response({"detail": f"scope inválido: {scope!r}. Use um de {sorted(ESCOPOS_VALIDOS)}."}, status=400)

        min_predictions = int(request.query_params.get("min_predictions") or 0)
        search = request.query_params.get("search")
        dados = computar_ranking(scope, min_predictions, search, request.query_params)
        return Response({"results": dados})


def _inicio_do_periodo(scope):
    agora = timezone.now()
    if scope == "semana":
        return agora - timedelta(days=7)
    if scope == "mes":
        return agora - timedelta(days=30)
    # "temporada": ano futebolístico europeu (1º de julho a 30 de junho) — se ainda não
    # chegamos em julho deste ano, a temporada corrente começou em julho do ano passado.
    ano_inicio = agora.year if agora.month >= 7 else agora.year - 1
    return agora.replace(year=ano_inicio, month=7, day=1, hour=0, minute=0, second=0, microsecond=0)


def _ranking_geral(min_predictions, search):
    qs = UserStats.objects.select_related("user__profile").filter(total_predictions__gte=max(min_predictions, 1))
    if search:
        qs = qs.filter(user__profile__username__icontains=search)
    qs = qs.order_by("-reputation", "-total_predictions")[:200]

    return [
        {
            "user_id": str(s.user_id),
            "username": s.user.profile.username,
            "reputation": s.reputation,
            "reputation_category": s.reputation_category,
            "level": s.level,
            "total_predictions": s.total_predictions,
            "wins": s.wins,
            "losses": s.losses,
            "roi": s.roi,
            "current_streak": s.current_streak,
        }
        for s in qs
    ]


def _ranking_escopado(scope, min_predictions, search, params):
    from apps.calculators.models import PublicPrediction

    qs = PublicPrediction.objects.filter(status__in=["ganhou", "perdeu"])

    if scope in ESCOPOS_TEMPORAIS:
        qs = qs.filter(resolved_at__gte=_inicio_do_periodo(scope))
    elif scope == "campeonato":
        competition = params.get("competition")
        if not competition:
            return []
        qs = qs.filter(competition=competition)
    elif scope == "pais":
        country = params.get("country")
        if not country:
            return []
        qs = qs.filter(user__profile__country=country)

    if search:
        qs = qs.filter(user__profile__username__icontains=search)

    agregados = (
        qs.values("user_id", "user__profile__username")
        .annotate(
            total=Count("id"),
            vitorias=Count("id", filter=Q(status="ganhou")),
            lucro=Sum("profit_units"),
            apostado=Sum("stake_units"),
        )
        .filter(total__gte=max(min_predictions, 1))
    )

    # Reputação/nível/sequência exibidos são sempre os de CARREIRA (UserStats), mesmo dentro
    # de um recorte temporal/competição/país — recalcular esses três por escopo exigiria a
    # mesma lógica de `recalculate_user_stats` rodando sob demanda a cada request, caro demais
    # para um ranking que pode ser consultado a qualquer momento.
    stats_por_usuario = {
        s.user_id: s
        for s in UserStats.objects.filter(user_id__in=[a["user_id"] for a in agregados])
    }

    linhas = []
    for a in agregados:
        total = a["total"]
        lucro = a["lucro"] or Decimal(0)
        apostado = a["apostado"] or Decimal(0)
        roi = (lucro / apostado) if apostado else Decimal(0)
        stats = stats_por_usuario.get(a["user_id"])
        linhas.append({
            "user_id": str(a["user_id"]),
            "username": a["user__profile__username"],
            "reputation": stats.reputation if stats else Decimal(0),
            "reputation_category": stats.reputation_category if stats else "bronze",
            "level": stats.level if stats else 1,
            "total_predictions": total,
            "wins": a["vitorias"],
            "losses": total - a["vitorias"],
            "roi": roi,
            "current_streak": stats.current_streak if stats else 0,
        })

    linhas.sort(key=lambda linha: (linha["roi"], linha["total_predictions"]), reverse=True)
    return linhas[:200]


def computar_ranking(scope, min_predictions=0, search=None, params=None):
    """Calcula o ranking pro escopo dado — reaproveitado por `GlobalRankingView` e `GrantRankingRewardsView` (concessão manual de prêmios em Tackle pro topo de um recorte)."""
    if scope == "geral":
        return _ranking_geral(min_predictions, search)
    return _ranking_escopado(scope, min_predictions, search, params or {})


class GrantRankingRewardsView(APIView):
    """POST /api/social/ranking/reward/ — só staff. Concede Tackle aos `top_n` primeiros de um recorte do ranking de uma vez (ver `GrantRankingRewardsSerializer`)."""

    permission_classes = [IsStaffOnly]
    serializer_class = GrantRankingRewardsSerializer

    def post(self, request):
        serializer = GrantRankingRewardsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resultado = serializer.save()
        return Response(resultado)


class AchievementViewSet(ReadOnlyModelViewSet):
    queryset = Achievement.objects.all()
    serializer_class = AchievementSerializer
    permission_classes = [AllowAny]


class UserAchievementViewSet(ReadOnlyModelViewSet):
    queryset = UserAchievement.objects.select_related("achievement", "user__profile").all()
    serializer_class = UserAchievementSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["user"]


class ActivityEventViewSet(ReadOnlyModelViewSet):
    queryset = ActivityEvent.objects.select_related("user__profile").all()
    serializer_class = ActivityEventSerializer
    permission_classes = [AllowAny]
    filterset_fields = ["user", "type"]


class UserRelationViewSet(ModelViewSet):
    """Seguir/bloquear/silenciar. Leitura: 'following' é pública, o resto só o próprio ator vê (ver `get_queryset`)."""

    serializer_class = UserRelationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["actor", "target", "relation_type"]

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    def get_queryset(self):
        qs = UserRelation.objects.select_related("actor", "target")
        user = self.request.user
        if user.is_authenticated:
            return qs.filter(Q(relation_type=RelationType.FOLLOWING) | Q(actor=user))
        return qs.filter(relation_type=RelationType.FOLLOWING)

    def perform_create(self, serializer):
        serializer.save(actor=self.request.user)


class NotificationViewSet(ModelViewSet):
    """100% privado — cada usuário só vê as próprias notificações."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]  # notificações nascem só via services internos, nunca via POST direto do cliente

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).select_related("actor__profile")

    def perform_update(self, serializer):
        # Único uso esperado de PATCH: marcar como lida.
        serializer.save(read_at=serializer.instance.read_at or timezone.now())


class CommentViewSet(ModelViewSet):
    """
    Leitura pública, criação para qualquer autenticado, edição/exclusão só
    para o autor do comentário ou staff — réplica das policies RLS
    `comments_insert_own`/`comments_update_own_or_admin` do original
    (`IsOwnerOrStaff` já cobre exatamente esse padrão de "dono ou staff").
    """

    queryset = Comment.objects.filter(deleted_at__isnull=True).select_related("user__profile")
    serializer_class = CommentSerializer
    permission_classes = [IsOwnerOrStaff]
    filterset_fields = ["article", "parent"]

    def get_queryset(self):
        from apps.core.promotion_policy import promotion_db_pattern
        return super().get_queryset().exclude(body__iregex=promotion_db_pattern())

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return super().get_permissions()

    def perform_create(self, serializer):
        comment = serializer.save(user=self.request.user)
        award_xp(user=comment.user, action="comment_posted", amount=5, reference_id=comment.id)
        if comment.parent_id and comment.parent.user_id != comment.user_id:
            Notification.objects.create(
                user=comment.parent.user,
                actor=comment.user,
                type="comment_reply",
                data={"comment_id": str(comment.id), "article_id": str(comment.article_id)},
            )

    def perform_destroy(self, instance):
        # Soft-delete: preserva a linha (e a árvore de respostas) em vez de apagar de verdade.
        instance.deleted_at = timezone.now()
        instance.save(update_fields=["deleted_at"])


class UserSuggestionsView(APIView):
    """GET /api/social/suggestions/?limit=5 — réplica de `get_user_suggestions()` do original, ver `services.sugerir_usuarios`."""

    permission_classes = [IsAuthenticated]
    serializer_class = UserSuggestionSerializer

    def get(self, request):
        limit = int(request.query_params.get("limit", 5))
        sugestoes = sugerir_usuarios(request.user, limit=limit)
        for item in sugestoes:
            if item["avatar"]:
                item["avatar"] = request.build_absolute_uri(item["avatar"])
        serializer = UserSuggestionSerializer(sugestoes, many=True)
        return Response(serializer.data)


class FeedPostViewSet(ModelViewSet):
    """
    Feed do site. Leitura pública; criar, editar, fixar e apagar só pela equipe (`is_staff`);
    `POST /feed/<id>/vote/` com `{"option": "<id>"}` registra (ou troca) o voto de um usuário logado.
    """

    serializer_class = FeedPostSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["kind"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return (
            FeedPost.objects.filter(deleted_at__isnull=True)
            .select_related("author__profile")
            .prefetch_related("options__votes", "votes")
        )

    def get_permissions(self):
        if self.action == "vote":
            return [IsAuthenticated()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def perform_destroy(self, instance):
        instance.deleted_at = timezone.now()
        instance.save(update_fields=["deleted_at"])

    @action(detail=True, methods=["post"])
    def vote(self, request, pk=None):
        post = self.get_object()
        if post.kind != FeedPost.Kind.POLL:
            return Response({"detail": "Esta publicação não é uma enquete."}, status=400)
        if post.closes_at and post.closes_at <= timezone.now():
            return Response({"detail": "Esta enquete já foi encerrada."}, status=400)
        opcao = post.options.filter(pk=request.data.get("option")).first() if _uuid_ok(request.data.get("option")) else None
        if opcao is None:
            return Response({"detail": "Alternativa inválida."}, status=400)
        FeedPollVote.objects.update_or_create(post=post, user=request.user, defaults={"option": opcao})
        post = self.get_queryset().get(pk=post.pk)
        return Response(self.get_serializer(post).data)


def _uuid_ok(valor) -> bool:
    import uuid

    try:
        uuid.UUID(str(valor))
        return True
    except (ValueError, TypeError):
        return False
