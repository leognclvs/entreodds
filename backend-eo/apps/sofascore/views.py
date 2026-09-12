from dataclasses import asdict

from django.http import HttpResponse
from django.utils.text import slugify
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from . import client, transform
from .client import SofascoreError
from .models import ApiCache, TrackedLeague
from .serializers import TrackedLeagueSerializer
from .services import gerar_previsao_sofascore


def _wrap(data, fetched_at, stale):
    return {"data": data, "fetched_at": fetched_at.isoformat() if fetched_at else None, "stale": stale}


def _cached_read(cache_key, loader, kind, transformar):
    payload, fetched_at, stale = client.get_cached(cache_key, loader, kind)
    return _wrap(transformar(payload), fetched_at, stale)


class TrackedLeagueViewSet(ModelViewSet):
    """
    CRUD das ligas rastreadas (Sofascore) + os endpoints de leitura da tela
    de Estatísticas (`standings`/`fixtures`), servindo do cache (`ApiCache`).
    Leitura pública (só ligas ativas); escrita só staff — é o "controle no
    admin" pra escolher quais campeonatos/temporadas o site expõe.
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
        tournament_id = serializer.validated_data["tournament_id"]
        season_id = serializer.validated_data["season_id"]
        try:
            meta = client.tournament_meta(tournament_id)
        except SofascoreError as exc:
            raise ValidationError({"tournament_id": [str(exc)]})

        season = next((s for s in meta["seasons"] if s["id"] == season_id), None)
        if season is None:
            disponiveis = ", ".join(f"{s.get('name')} ({s['id']})" for s in meta["seasons"][:6])
            raise ValidationError({
                "season_id": [f"Temporada {season_id} não pertence a este torneio. Disponíveis: {disponiveis}"]
            })

        slug = serializer.validated_data.get("slug") or slugify(f"{meta['name']}-{season.get('year') or season.get('name')}")
        serializer.save(
            slug=slug,
            name=meta["name"],
            country=meta["country"],
            logo=meta["logo"],
            season_label=str(season.get("year") or season.get("name") or ""),
        )

    # ── Leitura da tela de Estatísticas ──────────────────────────────────
    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def standings(self, request, slug=None):
        lg = self.get_object()
        try:
            return Response(_cached_read(
                f"standings:{lg.tournament_id}:{lg.season_id}",
                lambda: client.load_standings(lg.tournament_id, lg.season_id),
                "standings", transform.standings,
            ))
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def fixtures(self, request, slug=None):
        lg = self.get_object()
        try:
            payload, fetched_at, stale = client.get_cached(
                f"fixtures:{lg.tournament_id}:{lg.season_id}",
                lambda: client.load_all_fixtures(lg.tournament_id, lg.season_id),
                "fixtures",
            )
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.fixtures(payload), fetched_at, stale))

    @action(detail=True, methods=["get"], url_path="top-scorers", permission_classes=[AllowAny])
    def top_scorers(self, request, slug=None):
        lg = self.get_object()
        try:
            return Response(_cached_read(
                f"topscorers:{lg.tournament_id}:{lg.season_id}",
                lambda: client.load_top_scorers(lg.tournament_id, lg.season_id),
                "topscorers", transform.top_scorers,
            ))
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

    # ── Admin ───────────────────────────────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def refresh(self, request, slug=None):
        lg = self.get_object()
        resultado = {}
        jobs = {
            "standings": (f"standings:{lg.tournament_id}:{lg.season_id}", lambda: client.load_standings(lg.tournament_id, lg.season_id), "standings"),
            "fixtures": (f"fixtures:{lg.tournament_id}:{lg.season_id}", lambda: client.load_all_fixtures(lg.tournament_id, lg.season_id), "fixtures"),
            "topscorers": (f"topscorers:{lg.tournament_id}:{lg.season_id}", lambda: client.load_top_scorers(lg.tournament_id, lg.season_id), "topscorers"),
        }
        for nome, (key, loader, kind) in jobs.items():
            try:
                client.force_refresh(key, loader, kind)
                resultado[nome] = "ok"
            except SofascoreError as exc:
                resultado[nome] = str(exc)
        return Response({"result": resultado})

    @action(detail=False, methods=["get"], permission_classes=[IsStaffOnly])
    def status(self, request):
        idades = {r.cache_key: r.fetched_at.isoformat() for r in ApiCache.objects.all()}
        ligas = []
        for lg in TrackedLeague.objects.all():
            ligas.append({
                "slug": lg.slug,
                "name": lg.name,
                "caches": {
                    kind: idades.get(f"{kind}:{lg.tournament_id}:{lg.season_id}")
                    for kind in ("standings", "fixtures", "topscorers")
                },
            })
        return Response({"leagues": ligas})

    @action(detail=False, methods=["get"], url_path="tournament-seasons", permission_classes=[IsStaffOnly])
    def tournament_seasons_lookup(self, request):
        """`?tournament_id=` → metadados do torneio + suas temporadas, pro formulário de cadastro."""
        try:
            tournament_id = int(request.query_params.get("tournament_id", ""))
        except ValueError:
            return Response({"detail": "Informe ?tournament_id=<int>."}, status=400)
        try:
            return Response(client.tournament_meta(tournament_id))
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

    @action(detail=False, methods=["get"], permission_classes=[IsStaffOnly])
    def search(self, request):
        """`?q=` → torneios que casam com o texto (pra achar o `tournament_id` sem precisar saber de cor)."""
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response({"detail": "Informe ?q=<texto>."}, status=400)
        try:
            resultados = client.search_tournaments(query)
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response([
            {
                "tournament_id": r.get("id"),
                "name": r.get("name"),
                "country": (r.get("category") or {}).get("name") or "",
            }
            for r in resultados[:15]
        ])


# ── Endpoints de dados "extra" (detalhe de partida, time, jogador) ──────────
class LiveScoresView(APIView):
    """Partidas em andamento agora, só das ligas rastreadas — faixa "AO VIVO" da Home. Cache curto (45s)."""

    permission_classes = [AllowAny]

    def get(self, request):
        ligas = set(TrackedLeague.objects.filter(is_active=True).values_list("tournament_id", flat=True))
        try:
            payload, fetched_at, stale = client.get_cached("live", client.load_live_events, "live")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.live_matches(payload, ligas or None), fetched_at, stale))


class FixtureDetailView(APIView):
    """`{match, stats, lineups, events}` de uma partida — 4 chamadas cacheadas separadamente (TTLs diferentes fariam menos sentido combinadas)."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            event, fetched_at, stale = client.get_cached(f"event:{rid}", lambda: client.load_event(rid), "event")
            stats, _, _ = client.get_cached(f"event-stats:{rid}", lambda: client.load_event_statistics(rid), "event")
            lineups, _, _ = client.get_cached(f"event-lineups:{rid}", lambda: client.load_event_lineups(rid), "event")
            incidents, _, _ = client.get_cached(f"event-incidents:{rid}", lambda: client.load_event_incidents(rid), "event")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.match_bundle(event, stats, lineups, incidents), fetched_at, stale))


class FixturePredictionView(APIView):
    """
    `{home_team, away_team, matches_used, lambda_home, lambda_away,
    home_strength, away_strength, markets}` — roda o motor de previsão
    próprio (`apps.predictions.engine`) coletando o histórico recente dos
    dois times via `apps.sofascore.collector` (não depende do catálogo
    próprio, que não é mais alimentado). 404 = histórico insuficiente.
    """

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            event, _, _ = client.get_cached(f"event:{rid}", lambda: client.load_event(rid), "event")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

        previsao = gerar_previsao_sofascore(event)
        if previsao is None:
            return Response({"detail": "Histórico insuficiente para gerar uma previsão confiável."}, status=404)

        return Response({
            "home_team": previsao.home_team,
            "away_team": previsao.away_team,
            "matches_used": previsao.matches_used,
            "lambda_home": previsao.lambda_home,
            "lambda_away": previsao.lambda_away,
            "home_strength": asdict(previsao.home_strength),
            "away_strength": asdict(previsao.away_strength),
            "markets": [
                {
                    "id": mkt.id,
                    "name": mkt.name,
                    "category": mkt.category,
                    "outcomes": [{"label": o.label, "probability": o.probability, "fair_odd": o.fair_odd} for o in mkt.outcomes],
                }
                for mkt in previsao.markets
            ],
        })


class FixtureH2HView(APIView):
    """Confronto direto — lê o evento (do cache) pra descobrir os dois times e busca o retrospecto."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            event, _, _ = client.get_cached(f"event:{rid}", lambda: client.load_event(rid), "event")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

        home, away = event.get("homeTeam") or {}, event.get("awayTeam") or {}
        hid, aid = home.get("id"), away.get("id")
        if not hid or not aid:
            return Response({"detail": "Times da partida não identificados."}, status=404)

        try:
            payload, fetched_at, stale = client.get_cached(f"h2h:{rid}", lambda: client.load_h2h(rid), "fixtures")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        data = transform.head_to_head(payload, hid, aid, home.get("name") or "", away.get("name") or "")
        return Response(_wrap(data, fetched_at, stale))


class TeamView(APIView):
    """`{team, matches, squad, season_stats}` de um time. Chamadas cacheadas separadas (perfil/elenco/últimas/próximas)."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            t, fetched_at, stale = client.get_cached(f"team:{rid}", lambda: client.load_team(rid), "team")
            players, _, _ = client.get_cached(f"team-players:{rid}", lambda: client.load_team_players(rid), "team")
            recentes, _, _ = client.get_cached(f"team-last:{rid}", lambda: client.load_team_events(rid, upcoming=False), "fixtures")
            proximas, _, _ = client.get_cached(f"team-next:{rid}", lambda: client.load_team_events(rid, upcoming=True), "fixtures")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.team_bundle(t, players, recentes, proximas), fetched_at, stale))


class PlayerView(APIView):
    """`{player, stats}` de um jogador — só o header por enquanto (o Sofascore não deixa estatísticas por temporada de graça sem includes pagos)."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        try:
            p, fetched_at, stale = client.get_cached(f"player:{rid}", lambda: client.load_player(rid), "player")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_wrap(transform.player_bundle(p), fetched_at, stale))


_IMAGE_PATHS = {
    "team": "/team/{id}/image",
    "player": "/player/{id}/image",
    "tournament": "/unique-tournament/{id}/image",
}


class ImageProxyView(APIView):
    """
    Repassa escudo de time / foto de jogador / logo de torneio do Sofascore
    — o navegador do visitante não consegue baixar essas imagens direto
    (mesma proteção anti-bot dos endpoints JSON: bloqueia qualquer cliente
    sem a "impressão digital" TLS de um navegador real), então o backend
    busca com `curl_cffi` (que já contorna isso, ver `client.py`) e repassa
    os bytes. Cache só no NAVEGADOR (`Cache-Control`) — a imagem em si não
    muda, então não precisa duplicar em `ApiCache`.
    """

    permission_classes = [AllowAny]

    def get(self, request, kind: str, rid: int):
        template = _IMAGE_PATHS.get(kind)
        if not template:
            return Response({"detail": "Tipo de imagem inválido."}, status=404)
        try:
            conteudo, content_type = client.fetch_image(template.format(id=rid))
        except SofascoreError:
            return HttpResponse(status=404)
        resposta = HttpResponse(conteudo, content_type=content_type)
        resposta["Cache-Control"] = "public, max-age=604800, immutable"
        return resposta
