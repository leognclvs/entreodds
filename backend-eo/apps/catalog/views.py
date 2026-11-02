from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.views import APIView

from apps.core.image_urls import ImagemUrlInvalida, baixar_imagem_de_url
from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from . import standings as standings_lib
from .models import (
    Competition,
    CompetitionChampion,
    CompetitionRule,
    CompetitionSeason,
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
from .serializers import (
    CompetitionChampionSerializer,
    CompetitionRuleSerializer,
    CompetitionSeasonSerializer,
    CompetitionSerializer,
    CountrySerializer,
    MatchDetailSerializer,
    MatchEventSerializer,
    MatchListSerializer,
    PlayerCompetitionStatsSerializer,
    PlayerMatchStatSerializer,
    PlayerSeasonSerializer,
    GroupStandingsSerializer,
    ImageUrlSerializer,
    PlayerSerializer,
    PlayerTransferSerializer,
    SeasonSerializer,
    StandingsAdjustmentSerializer,
    TeamCareerStandingSerializer,
    TeamInsightSerializer,
    TeamSeasonSerializer,
    TeamSerializer,
    TeamStandingSerializer,
    TopScorerSerializer,
)

# Todos os ViewSets deste app seguem o mesmo padrão de permissão do catálogo
# original: leitura pública, escrita só staff (`IsStaffOrReadOnly` — ver
# `apps.core.permissions`), já que o schema original liberava
# INSERT/UPDATE/DELETE dessas tabelas só a `is_admin()`.


class ImageFromUrlMixin:
    """
    `POST /{id}/{url_path}/` com `{"url": "..."}` — alternativa a subir um
    arquivo: baixa a imagem de uma URL externa (logo/escudo/foto oficial de
    outro site) e grava no campo indicado por `image_field_name`. Ver
    `apps.core.image_urls` pro porquê de o download ser feito aqui no
    backend (CORS) e não no navegador do admin.
    """

    image_field_name = "logo"

    @action(detail=True, methods=["post"], url_path="football-logo")
    def football_logo(self, request, pk=None):
        from .logos import LogoError, directory, save_logo
        obj = self.get_object()
        if self.image_field_name != "logo":
            return Response({"detail": "Escudos são usados em times e competições."}, status=400)
        try:
            options = directory(request.data.get("country") or obj.country)
            item = next((item for item in options if item["slug"] == request.data.get("slug")), None)
            expected = "competition" if isinstance(obj, Competition) else "team"
            if item is None or item["kind"] != expected:
                raise LogoError("Selecione um escudo válido para este tipo de registro.")
            save_logo(obj, item, replace=True)
        except (LogoError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(self.get_serializer(obj).data)

    def _salvar_imagem_de_url(self, request):
        serializer = ImageUrlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            arquivo = baixar_imagem_de_url(serializer.validated_data["url"])
        except ImagemUrlInvalida as exc:
            return Response({"url": [str(exc)]}, status=400)

        obj = self.get_object()
        campo = getattr(obj, self.image_field_name)
        campo.save(arquivo.name, arquivo, save=True)
        return Response(self.get_serializer(obj).data)


class CountryViewSet(ModelViewSet):
    queryset = Country.objects.all()
    serializer_class = CountrySerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]


class FootballLogoDirectoryView(APIView):
    permission_classes = [IsStaffOnly]

    def get(self, request):
        from .logos import LogoError, directory, canonical
        try:
            items = directory(request.query_params.get("country", ""))
        except LogoError as exc:
            return Response({"detail": str(exc)}, status=400)
        query = canonical(request.query_params.get("q", ""))
        kind = request.query_params.get("kind", "team")
        return Response([item for item in items if item["kind"] == kind and (not query or query in canonical(item["name"]))])


class CompetitionViewSet(ImageFromUrlMixin, ModelViewSet):
    queryset = Competition.objects.all()
    serializer_class = CompetitionSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name", "short_name", "country"]
    filterset_fields = ["format", "country", "level"]
    image_field_name = "logo"

    @action(detail=True, methods=["post"], url_path="logo-from-url")
    def logo_from_url(self, request, pk=None):
        return self._salvar_imagem_de_url(request)


class TeamViewSet(ImageFromUrlMixin, ModelViewSet):
    queryset = Team.objects.all()
    serializer_class = TeamSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name", "short_name", "country"]
    filterset_fields = ["country", "sofascore_id"]
    image_field_name = "logo"

    @action(detail=True, methods=["post"], url_path="logo-from-url")
    def logo_from_url(self, request, pk=None):
        return self._salvar_imagem_de_url(request)


class PlayerViewSet(ImageFromUrlMixin, ModelViewSet):
    queryset = Player.objects.select_related("team").all()
    serializer_class = PlayerSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name", "nationality"]
    filterset_fields = ["team", "position", "nationality", "sofascore_id"]
    image_field_name = "photo"

    @action(detail=True, methods=["post"], url_path="photo-from-url")
    def photo_from_url(self, request, pk=None):
        return self._salvar_imagem_de_url(request)


class PlayerTransferViewSet(ModelViewSet):
    queryset = PlayerTransfer.objects.select_related("player", "from_team", "to_team", "season").all()
    serializer_class = PlayerTransferSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["player", "from_team", "to_team", "season"]


class SeasonViewSet(ModelViewSet):
    queryset = Season.objects.select_related("competition").all()
    serializer_class = SeasonSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name"]
    filterset_fields = ["competition", "status", "is_current"]


class CompetitionSeasonViewSet(ModelViewSet):
    queryset = CompetitionSeason.objects.select_related("competition", "season").all()
    serializer_class = CompetitionSeasonSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["competition", "season"]


class TeamSeasonViewSet(ModelViewSet):
    queryset = TeamSeason.objects.select_related("team", "season", "competition").all()
    serializer_class = TeamSeasonSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["team", "season", "competition"]


class PlayerSeasonViewSet(ModelViewSet):
    queryset = PlayerSeason.objects.select_related("player", "team", "season").all()
    serializer_class = PlayerSeasonSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["player", "team", "season"]


class CompetitionRuleViewSet(ModelViewSet):
    queryset = CompetitionRule.objects.select_related("competition", "season", "target_competition", "source_competition").all()
    serializer_class = CompetitionRuleSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["competition", "season", "rule_type"]


class CompetitionChampionViewSet(ModelViewSet):
    queryset = CompetitionChampion.objects.select_related("competition", "season").all()
    serializer_class = CompetitionChampionSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["competition", "season"]


class StandingsAdjustmentViewSet(ModelViewSet):
    queryset = StandingsAdjustment.objects.select_related("competition", "season", "team").all()
    serializer_class = StandingsAdjustmentSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["competition", "season", "team"]


class MatchViewSet(ModelViewSet):
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["home_team_name", "away_team_name", "competition_name"]
    filterset_fields = ["competition", "season", "status", "home_team", "away_team", "matchday", "sofascore_id"]

    def get_queryset(self):
        queryset = Match.objects.select_related("competition", "season", "home_team", "away_team").all()
        if self.action == "list" and not (self.request.user and self.request.user.is_staff):
            from .visibility import hide_superseded
            return hide_superseded(queryset)  # o admin continua vendo tudo
        return queryset

    def get_serializer_class(self):
        if self.action == "list":
            return MatchListSerializer
        return MatchDetailSerializer

    @action(detail=False, methods=["delete"], url_path="bulk-delete")
    def bulk_delete(self, request):
        """
        `DELETE /api/catalog/matches/bulk-delete/?competition=<id>[&season=<id>]` — apaga de uma
        vez todas as partidas de uma competição (opcionalmente restrito a uma temporada). Usado
        pela tela "Partidas" do admin (`pages/admin/catalog/MatchesTab.tsx`) para limpar uma
        recoleta de uma competição/temporada inteira sem excluir partida por partida.
        `MatchEvent`/`PlayerMatchStat` têm `on_delete=CASCADE` em `match` — somem junto, sem
        precisar apagar à parte.
        """
        competition_id = request.query_params.get("competition")
        if not competition_id:
            return Response({"competition": ["Obrigatório — informe ?competition=<id>."]}, status=400)

        qs = Match.objects.filter(competition_id=competition_id)
        season_id = request.query_params.get("season")
        if season_id:
            qs = qs.filter(season_id=season_id)

        total, _ = qs.delete()
        return Response({"deleted": total})


class MatchEventViewSet(ModelViewSet):
    queryset = MatchEvent.objects.select_related("match", "player").all()
    serializer_class = MatchEventSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["match", "type", "team"]


class PlayerMatchStatViewSet(ModelViewSet):
    queryset = PlayerMatchStat.objects.select_related("match", "player").all()
    serializer_class = PlayerMatchStatSerializer
    permission_classes = [IsStaffOrReadOnly]
    filterset_fields = ["match", "player", "team"]


class MatchStatsView(APIView):
    """
    GET /api/catalog/matches/{id}/stats/

    Comparação casa × fora de TODAS as estatísticas disponíveis para esta
    partida — os campos típicos de `Match` (posse, finalizações, xG...) e os
    derivados de `PlayerMatchStat` (desarmes, interceptações, cruzamentos
    certos, grandes chances...). Reaproveita `aggregate_standings` com uma
    lista de UMA partida só (o resultado, dividido por `played=1`, já é
    exatamente o total desta partida — não precisa duplicar a lógica de
    soma).
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        match = get_object_or_404(Match, pk=pk)
        if match.home_score is None or match.away_score is None:
            return Response({"detail": "Partida ainda sem placar/estatísticas coletadas."}, status=404)

        tabela = standings_lib.aggregate_standings([match])
        casa = next((s for s in tabela if s.team_name == match.home_team_name), None)
        fora = next((s for s in tabela if s.team_name == match.away_team_name), None)
        if not casa or not fora:
            return Response({"detail": "Estatísticas indisponíveis para esta partida."}, status=404)

        return Response({
            "home": TeamStandingSerializer(standings_lib.standing_to_dict(casa)).data,
            "away": TeamStandingSerializer(standings_lib.standing_to_dict(fora)).data,
        })


class MatchHeadToHeadView(APIView):
    """
    GET /api/catalog/matches/{id}/head-to-head/

    Retrospecto de confrontos diretos entre os dois times desta partida:
    as últimas partidas entre eles (excluindo esta) + o retrospecto agregado
    (pontos/saldo/gols), via `standings.compute_h2h` — mesma função usada
    nos critérios de desempate da classificação, aqui reaproveitada fora do
    contexto de UMA competição só (dois times podem se enfrentar em
    competições diferentes ao longo do tempo; o retrospecto conta tudo).
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        match = get_object_or_404(Match, pk=pk)
        nome_casa, nome_fora = match.home_team_name, match.away_team_name

        anteriores = list(
            Match.objects.filter(
                Q(home_team_name=nome_casa, away_team_name=nome_fora)
                | Q(home_team_name=nome_fora, away_team_name=nome_casa),
                status="finished",
            )
            .exclude(pk=match.pk)
            .select_related("competition")
            .order_by("-date")[:10]
        )

        retrospecto = standings_lib.compute_h2h(nome_casa, nome_fora, anteriores)
        return Response({
            "retrospecto": retrospecto,
            "partidas": MatchListSerializer(anteriores, many=True).data,
        })


# ═══════════════════════════════════════════════════════════════════════════
# Endpoints CALCULADOS — classificação, artilheiros, "leitura automática" de
# time e estatísticas agregadas de jogador. Nenhum desses é um CRUD de
# model: são `APIView` que chamam `apps.catalog.standings` (ver aquele
# módulo para a lógica completa) e devolvem o resultado já pronto — a conta
# é feita no servidor, não no navegador, então o cliente nunca precisa
# baixar milhares de partidas só para montar uma tabela.
# ═══════════════════════════════════════════════════════════════════════════

class CompetitionStandingsView(APIView):
    """GET /api/catalog/competitions/{id}/standings/?season=<season_id> — pública, igual ao resto do catálogo."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(Competition, pk=pk)
        season_id = request.query_params.get("season")
        if competition.sofascore_id == 17:
            season = Season.objects.filter(competition=competition, sofascore_id=96668).first()
            if season and (not season_id or str(season.pk) == season_id):
                from .premier_league import standings_data
                return Response(standings_data(season))

        matches = Match.objects.filter(competition=competition, status="finished")
        if season_id:
            matches = matches.filter(season_id=season_id)
        matches = list(matches)

        # Ajustes manuais de pontos só fazem sentido escopados a UMA
        # temporada (o model exige `season`, não é opcional) — sem
        # `?season=` na URL, não há como saber quais ajustes somar, então
        # nenhum é aplicado (a tabela vira "carreira inteira").
        adjustments = (
            StandingsAdjustment.objects.filter(competition=competition, season_id=season_id)
            if season_id else StandingsAdjustment.objects.none()
        )

        table = standings_lib.aggregate_standings(matches, list(adjustments))

        rules = standings_lib.resolve_season_rules(list(CompetitionRule.objects.filter(competition=competition)), season_id)
        fontes_campeao = [r.source_competition_id for r in rules if r.rule_type == "cup_winner"]
        champions = (
            CompetitionChampion.objects.filter(competition_id__in=fontes_campeao)
            .select_related("season")
            .order_by("-season__year_start")
        )

        # `format_config.tiebreak_criteria` (competição + override da
        # temporada, temporada tem prioridade) — mesma mescla usada em
        # `CompetitionGroupStandingsView`. Antes esta view ignorava
        # `tiebreak_criteria` e sempre usava `CRITERIOS_PADRAO`, mesmo
        # quando a competição configurava outra ordem (ver
        # `standings_lib.sort_standings`).
        format_config = dict(competition.format_config or {})
        if season_id:
            season_obj = Season.objects.filter(pk=season_id).first()
            if season_obj and season_obj.format_config:
                format_config.update(season_obj.format_config)

        # ORDEM IMPORTA: `assign_zones` decide a zona de cada time contando
        # posição a posição (1º, 2º, 3º...) — precisa rodar sobre a tabela
        # JÁ ORDENADA por pontos/desempate, senão a zona cai no time errado
        # (a ordem "natural" de `aggregate_standings` é só a ordem de
        # inserção no dicionário interno, não a classificação real).
        table = standings_lib.sort_standings(table, matches, format_config.get("tiebreak_criteria"))
        standings_lib.assign_zones(table, rules, champions)

        data = [standings_lib.standing_to_dict(s) for s in table]
        return Response(TeamStandingSerializer(data, many=True).data)


class CompetitionGroupStandingsView(APIView):
    """
    GET /api/catalog/competitions/{id}/group-standings/?season=<season_id>

    Classificação por grupo (fase de grupos) + melhores terceiros — réplica
    de `aggregateGroupStandings`/`computeBestThirds` do original. Só
    devolve grupos quando as partidas têm `Match.group_name` preenchido
    (competições `misto`, ou `copa` com fase de grupos); para uma
    competição sem fase de grupos, `groups`/`best_thirds` vêm vazios.

    `qualifiers_per_group`/`best_thirds`/`tiebreak_criteria`/
    `best_thirds_tiebreakers` vêm de `format_config` (competição + override
    da temporada, temporada tem prioridade — mesma mescla de
    `CompetitionSerializer`/`entityService.ts#getEffectiveFormat`).
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(Competition, pk=pk)
        season_id = request.query_params.get("season")

        matches = Match.objects.filter(competition=competition)
        if season_id:
            matches = matches.filter(season_id=season_id)

        format_config = dict(competition.format_config or {})
        if season_id:
            season = Season.objects.filter(pk=season_id).first()
            if season and season.format_config:
                format_config.update(season.format_config)

        groups = standings_lib.compute_group_standings(list(matches), format_config.get("tiebreak_criteria"))
        best_thirds = standings_lib.compute_best_thirds(
            groups, format_config.get("best_thirds") or 0, format_config.get("best_thirds_tiebreakers"),
        )

        groups_data = [
            {"name": g.name, "standings": [standings_lib.standing_to_dict(s) for s in g.standings]} for g in groups
        ]
        best_thirds_data = [standings_lib.standing_to_dict(s) for s in best_thirds]

        return Response({
            "groups": GroupStandingsSerializer(groups_data, many=True).data,
            "best_thirds": TeamStandingSerializer(best_thirds_data, many=True).data,
        })


class CompetitionTopScorersView(APIView):
    """GET /api/catalog/competitions/{id}/top-scorers/?season=<season_id>"""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        competition = get_object_or_404(Competition, pk=pk)
        season_id = request.query_params.get("season")

        matches = Match.objects.filter(competition=competition)
        if season_id:
            matches = matches.filter(season_id=season_id)

        ranking = standings_lib.get_top_scorers_db(matches)
        data = [standings_lib.top_scorer_to_dict(s) for s in ranking]
        return Response(TopScorerSerializer(data, many=True).data)


class TeamCareerStandingsView(APIView):
    """
    GET /api/catalog/teams/{id}/career-standings/

    A linha de classificação do time em CADA competição que ele já
    disputou (histórico completo, não filtrado por temporada) — alimenta a
    seção "Visão Geral" da página do time. Réplica de `getTeamPageByName`:
    agrega TODAS as partidas finalizadas do time, agrupadas por competição.
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        team = get_object_or_404(Team, pk=pk)
        matches = Match.objects.filter(
            Q(home_team=team) | Q(away_team=team), status="finished",
        ).select_related("competition")

        por_competicao: dict[str, list] = {}
        nomes_por_competicao: dict[str, str] = {}
        for m in matches:
            chave = str(m.competition_id) if m.competition_id else (m.competition_name or "—")
            por_competicao.setdefault(chave, []).append(m)
            nomes_por_competicao[chave] = m.competition_name or (m.competition.name if m.competition else "—")

        resultado = []
        for chave, partidas_da_competicao in por_competicao.items():
            tabela = standings_lib.aggregate_standings(partidas_da_competicao)
            linha_do_time = next((s for s in tabela if s.team_name == team.name), None)
            if linha_do_time:
                d = standings_lib.standing_to_dict(linha_do_time)
                d["competition_name"] = nomes_por_competicao[chave]
                resultado.append(d)

        return Response(TeamCareerStandingSerializer(resultado, many=True).data)


class TeamInsightView(APIView):
    """
    GET /api/catalog/teams/{id}/insight/?competition=<id>

    A "leitura automática" do time (ver `standings.generate_team_insight`)
    — precisa saber EM QUAL competição basear a leitura (um time que joga 3
    campeonatos tem 3 formas diferentes). Sem `?competition=`, usa a
    competição com mais partidas disputadas pelo time (a mais relevante).
    """

    permission_classes = [AllowAny]

    def get(self, request, pk):
        team = get_object_or_404(Team, pk=pk)
        matches = Match.objects.filter(Q(home_team=team) | Q(away_team=team), status="finished")

        competition_id = request.query_params.get("competition")
        if competition_id:
            matches = matches.filter(competition_id=competition_id)
        else:
            mais_frequente = (
                matches.exclude(competition__isnull=True)
                .values("competition_id")
                .annotate(total=Count("id"))
                .order_by("-total")
                .first()
            )
            if mais_frequente:
                matches = matches.filter(competition_id=mais_frequente["competition_id"])

        tabela = standings_lib.aggregate_standings(list(matches))
        linha_do_time = next((s for s in tabela if s.team_name == team.name), None)
        if linha_do_time is None:
            return Response(
                {"detail": "Sem partidas finalizadas suficientes para gerar uma leitura."},
                status=404,
            )

        insight = standings_lib.generate_team_insight(linha_do_time)
        return Response(TeamInsightSerializer(insight).data)


class PlayerStatsView(APIView):
    """
    GET /api/catalog/players/{id}/stats/

    Estatísticas do jogador agregadas por competição **e temporada** (soma
    da carreira registrada em cada par competição/temporada, exceto os
    campos de percentual/média — ver docstring de
    `apps.catalog.serializers.PlayerCompetitionStatsSerializer`) + as 15
    partidas mais recentes em detalhe. Réplica de `getPlayerPageByName`,
    estendida para não misturar temporadas diferentes da mesma competição
    numa única linha (o original agrupava só por competição).
    """

    permission_classes = [AllowAny]

    #: Campos somados normalmente — TODOS os campos numéricos "de soma" que
    #: `PlayerMatchStat` guarda (ver docstring do model: geral/ataque,
    #: goleiro e defesa/meio ficam juntos ali, então ficam juntos aqui
    #: também). Os que são naturalmente PERCENTUAL/MÉDIA
    #: (`pass_accuracy`, `duels_won_pct`, `aerial_duels_won_pct`, `rating`)
    #: são tratados à parte, como média — nunca somados.
    CAMPOS_SOMA = [
        "minutes_played", "goals", "assists", "shots", "shots_on_target",
        "key_passes", "passes", "accurate_passes", "dribbles", "dribbles_won", "duels_won",
        "big_chances", "big_chances_scored", "big_chances_missed", "touches_in_box", "offsides",
        "accurate_crosses", "accurate_long_balls", "passes_final_third",
        "tackles", "interceptions", "clearances", "ball_losses",
        "fouls_committed", "fouls_suffered", "yellow_cards", "red_cards",
        "saves", "goals_conceded", "big_saves", "punches",
    ]

    #: Campos de percentual/média — sempre média entre as partidas, nunca soma.
    CAMPOS_MEDIA = ["pass_accuracy", "duels_won_pct", "aerial_duels_won_pct", "rating"]

    def _agregar(self, competition_name: str, season_name: str, linhas) -> dict:
        linhas = list(linhas)
        agregado = {
            "competition_name": competition_name,
            "season_name": season_name,
            "matches_played": len(linhas),
        }
        for campo in self.CAMPOS_SOMA:
            agregado[campo] = sum(getattr(r, campo) or 0 for r in linhas)
        agregado["xg"] = round(sum(float(r.xg or 0) for r in linhas), 2)
        agregado["xa"] = round(sum(float(r.xa or 0) for r in linhas), 2)
        agregado["goals_prevented"] = round(sum(float(r.goals_prevented or 0) for r in linhas), 2)
        n = len(linhas) or 1
        for campo in self.CAMPOS_MEDIA:
            agregado[campo] = round(sum(float(getattr(r, campo) or 0) for r in linhas) / n, 2)
        return agregado

    def get(self, request, pk):
        player = get_object_or_404(Player, pk=pk)
        stats = (
            PlayerMatchStat.objects.filter(player=player)
            .select_related("match", "match__competition", "match__season")
            .order_by("-match__date")
        )
        stats = list(stats)

        # Agrupa por (competição, temporada) — não só por competição, para
        # não misturar médias de temporadas diferentes do mesmo campeonato
        # numa única linha ("todas as estatísticas, com médias por
        # campeonato/temporada", pedido explícito do usuário).
        por_grupo: dict[tuple[str, str], list] = {}
        for s in stats:
            # `competition_name` é o nome desnormalizado da partida (pode
            # ficar em branco dependendo de quem escreveu o registro) — cai
            # para o nome da competição estruturada (`match.competition`)
            # antes de desistir e usar "—", mesma robustez de
            # `TeamCareerStandingsView`.
            nome_comp = s.match.competition_name or (s.match.competition.name if s.match.competition_id else "—")
            nome_temporada = s.match.season.name if s.match.season_id else "—"
            por_grupo.setdefault((nome_comp, nome_temporada), []).append(s)

        # `stats` já vem ordenado por data decrescente (ver query acima), e
        # dict em Python preserva ordem de inserção — logo a ordem de
        # `por_grupo.items()` já é "grupo da partida mais recente primeiro",
        # sem precisar reordenar.
        agregados = [
            self._agregar(nome_comp, nome_temporada, linhas)
            for (nome_comp, nome_temporada), linhas in por_grupo.items()
        ]
        geral = self._agregar("Geral", "Carreira", stats)

        recentes = [
            {
                "match_id": s.match_id,
                "date": s.match.date,
                "competition": s.match.competition_name,
                "home_team": s.match.home_team_name,
                "away_team": s.match.away_team_name,
                "home_score": s.match.home_score,
                "away_score": s.match.away_score,
                "team": s.team,
                "goals": s.goals,
                "assists": s.assists,
                "rating": s.rating,
                "minutes_played": s.minutes_played,
                "shots": s.shots,
                "shots_on_target": s.shots_on_target,
                "xg": s.xg,
                "xa": s.xa,
                "yellow_cards": s.yellow_cards,
            }
            for s in stats[:15]
        ]

        return Response({
            "geral": PlayerCompetitionStatsSerializer(geral).data,
            "por_competicao": PlayerCompetitionStatsSerializer(agregados, many=True).data,
            "partidas_recentes": recentes,
        })
