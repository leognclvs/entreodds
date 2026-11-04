from rest_framework import serializers

from .models import Achievement, ActivityEvent, Comment, Notification, UserAchievement, UserRelation, UserStats, XPEvent


class UserStatsSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = UserStats
        fields = "__all__"
        read_only_fields = [f.name for f in UserStats._meta.fields]  # 100% calculado — nunca editável via API


class XPEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = XPEvent
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class UserSuggestionSerializer(serializers.Serializer):
    """Serializa o dict devolvido por `services.sugerir_usuarios` — não é ligado a um model (a função monta candidatos em Python, não numa queryset única)."""

    user_id = serializers.UUIDField()
    username = serializers.CharField()
    name = serializers.CharField()
    avatar = serializers.CharField(allow_null=True)
    level = serializers.IntegerField()
    reputation = serializers.DecimalField(max_digits=6, decimal_places=1)
    score = serializers.IntegerField()


class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievement
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class UserAchievementSerializer(serializers.ModelSerializer):
    achievement_detail = AchievementSerializer(source="achievement", read_only=True)

    class Meta:
        model = UserAchievement
        fields = ["id", "user", "achievement", "achievement_detail", "unlocked_at"]
        read_only_fields = ["id", "unlocked_at"]


class ActivityEventSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = ActivityEvent
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at"]


class UserRelationSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRelation
        fields = "__all__"
        read_only_fields = ["id", "actor", "created_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = "__all__"
        read_only_fields = ["id", "user", "actor", "type", "data", "created_at"]


class RankingEntrySerializer(serializers.Serializer):
    """Um item de `views.GlobalRankingView` — não é um ModelSerializer porque a resposta é montada à mão a partir de `UserStats` (ver a view)."""

    user_id = serializers.CharField()
    username = serializers.CharField()
    reputation = serializers.DecimalField(max_digits=5, decimal_places=1)
    reputation_category = serializers.CharField()
    level = serializers.IntegerField()
    total_predictions = serializers.IntegerField()
    wins = serializers.IntegerField()
    losses = serializers.IntegerField()
    roi = serializers.DecimalField(max_digits=8, decimal_places=4)
    current_streak = serializers.IntegerField()


class GrantRankingRewardsSerializer(serializers.Serializer):
    """
    Entrada+saída de `views.GrantRankingRewardsView` — concede o MESMO
    valor de Tackle a cada um dos `top_n` primeiros de um recorte do
    ranking (`scope`), de uma vez. `competition`/`country` só fazem sentido
    (e são exigidos) pros escopos correspondentes — mesma regra de
    `GlobalRankingView`. Prêmios diferentes por posição: staff repete a
    chamada com `top_n` menor e outro `tackle_amount` (suficiente pro caso
    de uso, mais simples que uma tabela de faixas só pra isso).
    """

    scope = serializers.ChoiceField(choices=["geral", "semana", "mes", "temporada", "campeonato", "pais"], write_only=True)
    competition = serializers.CharField(required=False, allow_blank=True, write_only=True)
    country = serializers.CharField(required=False, allow_blank=True, write_only=True)
    top_n = serializers.IntegerField(min_value=1, max_value=50, write_only=True)
    tackle_amount = serializers.IntegerField(min_value=1, write_only=True)
    description = serializers.CharField(required=False, allow_blank=True, write_only=True)

    premiados = serializers.ListField(read_only=True)

    def save(self, **kwargs):
        from apps.accounts.models import User
        from apps.billing.services import admin_adjust_tackle

        from .views import computar_ranking

        dados = self.validated_data
        params = {"competition": dados.get("competition"), "country": dados.get("country")}
        linhas = computar_ranking(dados["scope"], 0, None, params)[: dados["top_n"]]

        premiados = []
        for linha in linhas:
            user = User.objects.get(pk=linha["user_id"])
            admin_adjust_tackle(
                user=user,
                amount=dados["tackle_amount"],
                type="ranking_reward",
                description=dados.get("description") or f"Prêmio de ranking ({dados['scope']})",
            )
            premiados.append({"user_id": linha["user_id"], "username": linha["username"]})
        return {"premiados": premiados}


class CommentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    def validate_body(self, value):
        from apps.core.promotion_policy import validate_no_betting_promotion
        return validate_no_betting_promotion(value)

    class Meta:
        model = Comment
        fields = "__all__"
        read_only_fields = ["id", "user", "created_at", "updated_at", "deleted_at"]
