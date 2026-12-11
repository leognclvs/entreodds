"""
Serializers do app `catalog`.

A maioria dos models aqui é simples o bastante para usar `fields = "__all__"`
sem problema. `Match` é a exceção: por ter dezenas de campos de estatística,
usamos um serializer "enxuto" para listagens (`MatchListSerializer`) e um
completo para detalhe (`MatchDetailSerializer`) — mesmo padrão já usado em
`apps.content.Article`.
"""

from rest_framework import serializers

from .models import (
    CompetitionChampion,
    CompetitionRule,
    CompetitionSeason,
    Competition,
    Country,
    Match,
    MatchEvent,
    Player,
    PlayerMatchStat,
    PlayerSeason,
    PlayerTransfer,
    Season,
    StandingsAdjustment,
    Team,
    TeamSeason,
)


class ImageUrlSerializer(serializers.Serializer):
    """Payload de `{logo,photo}-from-url` (ver `apps.catalog.views.ImageFromUrlMixin`) — só valida a FORMA da URL; se ela aponta pra uma imagem de verdade é checado depois, ao baixar (ver `apps.core.image_urls`)."""

    url = serializers.URLField()


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ["id", "name", "svg_icon", "created_at"]
        read_only_fields = ["id", "created_at"]


class CompetitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Competition
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Team
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class PlayerSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="team.name", read_only=True, default=None)

    class Meta:
        model = Player
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class PlayerTransferSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlayerTransfer
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class SeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Season
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class CompetitionSeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionSeason
        fields = "__all__"
        read_only_fields = ["id"]


class TeamSeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamSeason
        fields = "__all__"
        read_only_fields = ["id"]


class PlayerSeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlayerSeason
        fields = "__all__"
        read_only_fields = ["id"]


class CompetitionRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionRule
        fields = "__all__"
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        # Reaproveita a validação de "forma" definida em Model.clean() (ver
        # models.py) rodando-a aqui também — assim um POST/PATCH inválido
        # já recebe 400 com mensagem clara, em vez de só falhar depois, ao
        # tentar salvar. Monta uma instância "de teste" combinando os dados
        # já existentes (em caso de PATCH parcial) com os novos.
        merged = {
            "rule_type": attrs.get(
                "rule_type", getattr(self.instance, "rule_type", None) or CompetitionRule._meta.get_field("rule_type").default
            ),
            "position_from": attrs.get("position_from", getattr(self.instance, "position_from", None)),
            "position_to": attrs.get("position_to", getattr(self.instance, "position_to", None)),
            "source_competition_id": attrs.get(
                "source_competition", getattr(self.instance, "source_competition", None)
            ),
        }
        CompetitionRule(
            rule_type=merged["rule_type"],
            position_from=merged["position_from"],
            position_to=merged["position_to"],
            source_competition=merged["source_competition_id"],
        ).clean()
        return attrs


class CompetitionChampionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitionChampion
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class StandingsAdjustmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = StandingsAdjustment
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class MatchListSerializer(serializers.ModelSerializer):
    postponed = serializers.SerializerMethodField()
    walkover = serializers.SerializerMethodField()

    def get_walkover(self, obj):
        from .decreed import walkover_payload
        return walkover_payload(obj.sofascore_id)

    def get_postponed(self, obj):
        from .visibility import is_postponed_like
        return is_postponed_like(((obj.source_coverage or {}).get("provider_status") or {}).get("type"), obj.sofascore_id)

    class Meta:
        model = Match
        fields = [
            "id", "competition", "competition_name", "season", "home_team", "away_team",
            "home_team_name", "away_team_name", "home_score", "away_score", "date",
            "matchday", "status", "postponed", "walkover", "group_name", "oddspedia_url",
        ]


class MatchDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Match
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class MatchEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = MatchEvent
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class PlayerMatchStatSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlayerMatchStat
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


# ═══════════════════════════════════════════════════════════════════════════
# Serializers de estruturas CALCULADAS (não são um model — vêm de
# `apps.catalog.standings`, que agrega várias partidas/eventos em memória).
# Usam `serializers.Serializer` puro (não `ModelSerializer`, que exige um
# `Meta.model`) porque a fonte não é uma linha de tabela, é um dataclass.
# ═══════════════════════════════════════════════════════════════════════════

class TeamStandingSerializer(serializers.Serializer):
    team_id = serializers.CharField(allow_null=True)
    team_name = serializers.CharField()
    played = serializers.IntegerField()
    wins = serializers.IntegerField()
    draws = serializers.IntegerField()
    losses = serializers.IntegerField()
    goals_for = serializers.IntegerField()
    goals_against = serializers.IntegerField()
    goal_diff = serializers.IntegerField()
    points = serializers.IntegerField()
    xg = serializers.FloatField()
    xga = serializers.FloatField()
    shots = serializers.FloatField()
    shots_on_target = serializers.FloatField()
    possession = serializers.FloatField()
    corners = serializers.FloatField()
    fouls = serializers.FloatField()
    yellow_cards = serializers.FloatField()
    red_cards = serializers.FloatField()
    passes = serializers.FloatField()
    pass_accuracy = serializers.FloatField()

    # ── Derivados de `PlayerMatchStat`, ver `standings.CAMPOS_JOGADOR_SOMA` ──
    big_chances = serializers.FloatField()
    big_chances_scored = serializers.FloatField()
    big_chances_missed = serializers.FloatField()
    touches_in_box = serializers.FloatField()
    offsides = serializers.FloatField()
    dribbles = serializers.FloatField()
    dribbles_won = serializers.FloatField()
    duels_won = serializers.FloatField()
    accurate_crosses = serializers.FloatField()
    passes_final_third = serializers.FloatField()
    accurate_passes = serializers.FloatField()
    accurate_long_balls = serializers.FloatField()
    tackles = serializers.FloatField()
    interceptions = serializers.FloatField()
    clearances = serializers.FloatField()
    ball_losses = serializers.FloatField()
    fouls_suffered = serializers.FloatField()
    saves = serializers.FloatField()
    goals_conceded = serializers.FloatField()
    goals_prevented = serializers.FloatField()
    big_saves = serializers.FloatField()
    punches = serializers.FloatField()

    zone_color = serializers.CharField(allow_null=True)
    zone_description = serializers.CharField(allow_null=True)


class GroupStandingsSerializer(serializers.Serializer):
    """Espelha `standings.GroupStandings` — a classificação de UM grupo, usada em `GroupStandingsView`."""

    name = serializers.CharField()
    standings = TeamStandingSerializer(many=True)


class TeamCareerStandingSerializer(TeamStandingSerializer):
    """`TeamStandingSerializer` + o nome da competição — usado só em `views.TeamCareerStandingsView`, onde cada linha representa uma competição diferente do histórico do time (não faz sentido nas outras views, que já estão no contexto de UMA competição só)."""

    competition_name = serializers.CharField()


class TopScorerSerializer(serializers.Serializer):
    player_name = serializers.CharField()
    team_name = serializers.CharField()
    goals = serializers.IntegerField()
    assists = serializers.IntegerField()
    participacoes = serializers.IntegerField()


class TeamInsightSerializer(serializers.Serializer):
    resumo = serializers.CharField()
    tendencia = serializers.CharField()
    pontos_fortes = serializers.ListField(child=serializers.CharField())
    fragilidades = serializers.ListField(child=serializers.CharField())
    gerado_em = serializers.DateField()


class PlayerCompetitionStatsSerializer(serializers.Serializer):
    """
    Estatísticas de um jogador agregadas dentro de UM par
    competição/temporada (soma de tudo, exceto os campos de
    percentual/média `pass_accuracy`/`duels_won_pct`/`aerial_duels_won_pct`/
    `rating` — ver `views.PlayerStatsView.CAMPOS_MEDIA`). Cobre TODOS os
    campos numéricos de `PlayerMatchStat` (geral/ataque, criação/posse,
    defesa e goleiro), não um subconjunto.
    """

    competition_name = serializers.CharField()
    season_name = serializers.CharField()
    matches_played = serializers.IntegerField()
    minutes_played = serializers.IntegerField()

    # ── Geral / ataque ──
    goals = serializers.IntegerField()
    assists = serializers.IntegerField()
    shots = serializers.IntegerField()
    shots_on_target = serializers.IntegerField()
    xg = serializers.FloatField()
    xa = serializers.FloatField()
    big_chances = serializers.IntegerField()
    big_chances_scored = serializers.IntegerField()
    big_chances_missed = serializers.IntegerField()
    touches_in_box = serializers.IntegerField()
    offsides = serializers.IntegerField()

    # ── Criação / posse ──
    key_passes = serializers.IntegerField()
    passes = serializers.IntegerField()
    accurate_passes = serializers.IntegerField()
    pass_accuracy = serializers.FloatField()
    accurate_crosses = serializers.IntegerField()
    accurate_long_balls = serializers.IntegerField()
    passes_final_third = serializers.IntegerField()
    dribbles = serializers.IntegerField()
    dribbles_won = serializers.IntegerField()
    duels_won = serializers.IntegerField()
    duels_won_pct = serializers.FloatField()
    aerial_duels_won_pct = serializers.FloatField()

    # ── Defesa ──
    tackles = serializers.IntegerField()
    interceptions = serializers.IntegerField()
    clearances = serializers.IntegerField()
    ball_losses = serializers.IntegerField()
    fouls_committed = serializers.IntegerField()
    fouls_suffered = serializers.IntegerField()

    # ── Goleiro ──
    saves = serializers.IntegerField()
    goals_conceded = serializers.IntegerField()
    goals_prevented = serializers.FloatField()
    big_saves = serializers.IntegerField()
    punches = serializers.IntegerField()

    # ── Disciplina ──
    yellow_cards = serializers.IntegerField()
    red_cards = serializers.IntegerField()

    rating = serializers.FloatField()
