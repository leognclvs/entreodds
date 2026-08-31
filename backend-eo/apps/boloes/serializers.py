from rest_framework import serializers

from .models import Bolao, BolaoMatch, BolaoMatchOdds, BolaoParticipant, BolaoPrediction
from .services import finalize_bolao, join_bolao, place_bolao_prediction, pull_matches_into_bolao, resolve_bolao_market


class BolaoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bolao
        fields = "__all__"
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]


class BolaoMatchOddsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BolaoMatchOdds
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class BolaoMatchSerializer(serializers.ModelSerializer):
    odds = BolaoMatchOddsSerializer(many=True, read_only=True)

    class Meta:
        model = BolaoMatch
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class BolaoParticipantSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = BolaoParticipant
        fields = "__all__"
        read_only_fields = ["id", "user", "fichas_balance", "total_points", "total_correct", "total_predictions", "joined_at"]


class BolaoPredictionSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.profile.username", read_only=True)

    class Meta:
        model = BolaoPrediction
        fields = "__all__"
        read_only_fields = ["id", "bolao", "user", "odds_at_time", "status", "points_earned", "resolved_at", "created_at"]


class JoinBolaoSerializer(serializers.Serializer):
    """Sem campos de entrada — o bolão vem da URL, o usuário vem de `request.user`."""

    def save(self, **kwargs):
        return join_bolao(user=self.context["request"].user, bolao=self.context["bolao"])


class PlaceBolaoPredictionSerializer(serializers.Serializer):
    match_id = serializers.PrimaryKeyRelatedField(queryset=BolaoMatch.objects.all())
    market_id = serializers.CharField()
    outcome_label = serializers.CharField()
    fichas_wager = serializers.IntegerField(min_value=1)

    def save(self, **kwargs):
        request = self.context["request"]
        return place_bolao_prediction(
            user=request.user,
            match=self.validated_data["match_id"],
            market_id_legado=self.validated_data["market_id"],
            outcome_label=self.validated_data["outcome_label"],
            fichas_wager=self.validated_data["fichas_wager"],
        )


class FinalizeBolaoSerializer(serializers.Serializer):
    def save(self, **kwargs):
        return finalize_bolao(self.context["bolao"])


class PuxarPartidasSerializer(serializers.Serializer):
    """
    Entrada+saída de `BolaoViewSet.puxar_partidas`: recebe uma lista de ids
    de `catalog.Match` reais, devolve quantas viraram `BolaoMatch` novas
    (com odds geradas pelo motor de previsão), quantas já existiam no bolão
    e quais não tinham histórico suficiente para o motor prever (ver
    `services.pull_matches_into_bolao`).
    """

    match_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, write_only=True)
    criadas = serializers.IntegerField(read_only=True)
    ja_existentes = serializers.IntegerField(read_only=True)
    sem_previsao = serializers.ListField(child=serializers.CharField(), read_only=True)

    def save(self, **kwargs):
        return pull_matches_into_bolao(self.context["bolao"], [str(i) for i in self.validated_data["match_ids"]])


class ResolveBolaoMarketSerializer(serializers.Serializer):
    """
    Entrada+saída de `BolaoMatchViewSet.resolver_mercado`: staff informa o
    mercado e (opcionalmente) o outcome vencedor de verdade — resolve TODOS
    os palpites pendentes daquele mercado numa tacada só (ver
    `services.resolve_bolao_market`). `winning_outcome_label` ausente/nulo
    anula o mercado inteiro (devolve as fichas apostadas a todos).
    """

    market_id = serializers.CharField(write_only=True)
    winning_outcome_label = serializers.CharField(required=False, allow_null=True, allow_blank=False, write_only=True)
    resolvidos = serializers.IntegerField(read_only=True)

    def save(self, **kwargs):
        resolvidos = resolve_bolao_market(
            match=self.context["match"],
            market_id_legado=self.validated_data["market_id"],
            winning_outcome_label=self.validated_data.get("winning_outcome_label") or None,
        )
        return {"resolvidos": len(resolvidos)}
