from django.utils.text import slugify
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from . import client, transform
from .client import SportmonksError
from .models import ApiCache, PlayerFixtureStat, TrackedLeague
from .serializers import TrackedLeagueSerializer
from .sync import store_fixture_player_stats


def _wrap(data, fetched_at, stale):
    return {"data": data, "fetched_at": fetched_at.isoformat() if fetched_at else None, "stale": stale}


def _cached_read(cache_key, loader, kind, transformar):
    payload, fetched_at, stale = client.get_cached(cache_key, loader, kind)
    return _wrap(transformar(payload), fetched_at, stale)


class TrackedLeagueViewSet(ModelViewSet):
    """
    CRUD das ligas rastreadas (SportMonks) + os endpoints de leitura da tela
    de Estatísticas (`standings`/`fixtures`/`top-scorers`), servindo do cache
    (`ApiCache`). Leitura pública (só ligas ativas); escrita só staff.
    """

    serializer_class = TrackedLeagueSerializer
    permission_classes = [IsStaffOrReadOnly]
    lookup_field = "slug"

    def get_queryset(self):
        qs = TrackedLeague.objects.all()
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return qs
        return qs.filter(is_active=True)

    def perform_create(self, serializer):
        league_id = serializer.validated_data["sm_league_id"]
        season_id = serializer.validated_data["sm_season_id"]
        try:
            meta = client.league_meta(league_id)
        except SportmonksError as exc:
            raise ValidationError({"sm_league_id": [str(exc)]})

        season = next((s for s in meta["seasons"] if s["id"] == season_id), None)
        if season is None:
            disponiveis = ", ".join(f"{s['name']} ({s['id']})" for s in meta["seasons"][:6])
            raise ValidationError({
                "sm_season_id": [f"Temporada {season_id} não pertence a esta liga / está fora do plano. Disponíveis: {disponiveis}"]
            })

        slug = serializer.validated_data.get("slug") or slugify(f"{meta['name']}-{season['name']}")
        serializer.save(
            slug=slug,
            name=meta["name"],
            country=meta["country"],
            logo=meta["logo"],
            season_label=str(season["name"] or ""),
        )

    # ── Leitura da tela de Estatísticas ──────────────────────────────────
    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def standings(self, request, slug=None):
        lg = self.get_object()
        try:
            return Response(_cached_read(
                f"standings:{lg.sm_season_id}",
                lambda: client.load_standings(lg.sm_season_id),
                "standings", transform.standings,
            ))
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def fixtures(self, request, slug=None):
        lg = self.get_object()
        try:
            payload, fetched_at, stale = client.get_cached(
                f"fixtures:{lg.sm_season_id}",
                lambda: client.load_fixtures(lg.sm_season_id),
                "fixtures",
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.fixtures(payload, lg.name, lg.season_label), fetched_at, stale))

    @action(detail=True, methods=["get"], url_path="top-scorers", permission_classes=[AllowAny])
    def top_scorers(self, request, slug=None):
        lg = self.get_object()
        try:
            return Response(_cached_read(
                f"topscorers:{lg.sm_season_id}",
                lambda: client.load_topscorers(lg.sm_season_id),
                "topscorers", transform.top_scorers,
            ))
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)

    # ── Admin ───────────────────────────────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def refresh(self, request, slug=None):
        lg = self.get_object()
        resultado = {}
        jobs = {
            "standings": lambda: client.load_standings(lg.sm_season_id),
            "fixtures": lambda: client.load_fixtures(lg.sm_season_id),
            "topscorers": lambda: client.load_topscorers(lg.sm_season_id),
        }
        for kind, loader in jobs.items():
            key = f"{kind}:{lg.sm_season_id}"
            try:
                client.force_refresh(key, loader, kind)
                resultado[kind] = "ok"
            except SportmonksError as exc:
                resultado[kind] = str(exc)
        return Response({"result": resultado, "rate": client.rate_snapshot()})

    @action(detail=False, methods=["get"], permission_classes=[IsStaffOnly])
    def status(self, request):
        idades = {r.cache_key: r.fetched_at.isoformat() for r in ApiCache.objects.all()}
        ligas = []
        for lg in TrackedLeague.objects.all():
            ligas.append({
                "slug": lg.slug,
                "name": lg.name,
                "caches": {
                    kind: idades.get(f"{kind}:{lg.sm_season_id}")
                    for kind in ("standings", "fixtures", "topscorers")
                },
            })
        return Response({"rate": client.rate_snapshot(), "leagues": ligas})

    @action(detail=False, methods=["get"], url_path="league-seasons", permission_classes=[IsStaffOnly])
    def league_seasons(self, request):
        """`?league_id=` → metadados da liga + suas temporadas, pro formulário de cadastro."""
        try:
            league_id = int(request.query_params.get("league_id", ""))
        except ValueError:
            return Response({"detail": "Informe ?league_id=<int>."}, status=400)
        try:
            return Response(client.league_meta(league_id))
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)


# ── Endpoints de dados "extra" (odds, detalhe de partida, time, jogador) ────
class _CachedResourceView(APIView):
    """Base pra leitura pública cache-through de um recurso por id."""

    permission_classes = [AllowAny]
    kind: str = ""

    def loader(self, rid: int):  # pragma: no cover - sobrescrito
        raise NotImplementedError

    def transformar(self, payload):
        return payload

    def get(self, request, rid: int):
        try:
            payload, fetched_at, stale = client.get_cached(
                f"{self.kind}:{rid}", lambda: self.loader(rid), self.kind
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(self.transformar(payload), fetched_at, stale))


class LiveScoresView(APIView):
    """Partidas em andamento agora, só das ligas rastreadas — faixa "AO VIVO" da Home. Cache curto (45s)."""

    permission_classes = [AllowAny]

    def get(self, request):
        ligas = set(TrackedLeague.objects.filter(is_active=True).values_list("sm_league_id", flat=True))
        try:
            payload, fetched_at, stale = client.get_cached(
                "livescores", client.load_livescores_inplay, "livescores"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.live_matches(payload, ligas or None), fetched_at, stale))


class FixtureOddsView(_CachedResourceView):
    kind = "odds"

    def loader(self, rid):
        return client.load_prematch_odds(rid)

    def transformar(self, payload):
        return transform.prematch_odds(payload)


class FixtureDetailView(_CachedResourceView):
    """
    `{match, stats, lineups, events}` de uma fixture — tudo de uma chamada só.
    Efeito colateral: grava as linhas jogador×partida (`PlayerFixtureStat`)
    sem gastar chamada nenhuma — assim a aba "Últimas Partidas" do jogador vai
    se preenchendo à medida que as telas de partida são abertas.
    """

    kind = "fixture"

    def loader(self, rid):
        return client.load_fixture_detail(rid)

    def get(self, request, rid: int):
        try:
            payload, fetched_at, stale = client.get_cached(
                f"{self.kind}:{rid}", lambda: self.loader(rid), self.kind
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        try:
            store_fixture_player_stats(payload)
        except Exception:  # nunca deixa a gravação derrubar a leitura
            pass
        return Response(_wrap(transform.match_bundle(payload), fetched_at, stale))


class FixtureH2HView(APIView):
    """Confronto direto — lê a fixture (do cache) pra descobrir os dois times e busca o retrospecto."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            fx, _, _ = client.get_cached(
                f"fixture:{rid}", lambda: client.load_fixture_detail(rid), "fixture"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)

        home, away = transform._participants(fx)
        hid, aid = (home or {}).get("id"), (away or {}).get("id")
        if not hid or not aid:
            return Response({"detail": "Times da partida não identificados."}, status=404)

        try:
            payload, fetched_at, stale = client.get_cached(
                f"h2h:{hid}:{aid}", lambda: client.load_head_to_head(hid, aid), "fixtures"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        data = transform.head_to_head(
            payload, hid, aid, (home or {}).get("name") or "", (away or {}).get("name") or ""
        )
        return Response(_wrap(data, fetched_at, stale))


class FixturePredictionsView(APIView):
    """Previsões da SportMonks pra uma partida, já no formato `MatchPrediction` do frontend."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            fx, _, _ = client.get_cached(
                f"fixture:{rid}", lambda: client.load_fixture_detail(rid), "fixture"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        home, away = transform._participants(fx)

        try:
            payload, fetched_at, stale = client.get_cached(
                f"predictions:{rid}", lambda: client.load_fixture_predictions(rid), "predictions"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)

        data = transform.fixture_predictions(
            payload, (home or {}).get("name") or "", (away or {}).get("name") or ""
        )
        if data is None:
            return Response({"detail": "Sem previsões para esta partida."}, status=404)
        return Response(_wrap(data, fetched_at, stale))


class TeamView(APIView):
    """
    `{team, matches, squad, season_stats}` de um time. Duas chamadas
    cacheadas: o time (header + elenco + partidas) e uma chamada enxuta só
    pras estatísticas por temporada (poucos includes → `season` hidrata).
    """

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            t, fetched_at, stale = client.get_cached(
                f"team:{rid}", lambda: client.load_team(rid), "team"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)
        try:
            blocks, _, _ = client.get_cached(
                f"team-season-stats:{rid}", lambda: client.load_team_season_stats(rid), "team"
            )
        except SportmonksError:
            blocks = []
        return Response(_wrap(transform.team_bundle(t, blocks), fetched_at, stale))


class PlayerView(APIView):
    """
    `{player, stats}` de um jogador. Uma chamada SportMonks (cacheada) pro
    header + agregados por temporada; `partidas_recentes` vem do banco
    (`PlayerFixtureStat`, preenchido pelas telas de partida — a API não
    deixa resolver as fixtures de `player.latest`).
    """

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            p, fetched_at, stale = client.get_cached(
                f"player:{rid}", lambda: client.load_player(rid), "player"
            )
        except SportmonksError as exc:
            return Response({"detail": str(exc)}, status=502)

        bundle = transform.player_bundle(p)
        recentes = [
            {
                "match_id": str(r.fixture_id),
                "date": r.date.isoformat() if r.date else None,
                "competition": r.competition_name,
                "home_team": r.home_team_name,
                "away_team": r.away_team_name,
                "home_score": r.home_score,
                "away_score": r.away_score,
                "team": "home" if r.is_home else "away",
                "goals": r.goals,
                "assists": r.assists,
                "rating": r.rating,
                "minutes_played": r.minutes_played,
                "shots": r.shots,
                "shots_on_target": r.shots_on_target,
                "xg": r.xg,
                "xa": r.xa,
                "yellow_cards": r.yellow_cards,
            }
            for r in PlayerFixtureStat.objects.filter(player_id=rid).order_by("-date")[:15]
        ]
        if bundle["stats"]:
            bundle["stats"]["partidas_recentes"] = recentes
        return Response(_wrap(bundle, fetched_at, stale))
