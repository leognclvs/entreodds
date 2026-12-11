from dataclasses import asdict
from datetime import timedelta

from django.http import HttpResponse
from django.db.models import Count
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly
from apps.catalog import models as catalog

from . import client, importer, transform
from .client import SofascoreError
from .models import ApiCache, SyncRun, TrackedLeague
from .sync import enqueue
from .serializers import TrackedLeagueSerializer
from .services import gerar_previsao_sofascore


def _wrap(data, fetched_at, stale):
    return {"data": data, "fetched_at": fetched_at.isoformat() if fetched_at else None, "stale": stale}


def _cached_read(cache_key, loader, kind, transformar):
    payload, fetched_at, stale = client.get_cached(cache_key, loader, kind)
    return _wrap(transformar(payload), fetched_at, stale)


def _with_rule_note(bracket, league):
    """Anexa à chave a explicação oficial de como os confrontos são decididos, quando o campeonato a tem confirmada."""
    from .tournament_forecast import PROFILES
    note = (PROFILES.get(league.tournament_id) or {}).get('rule_note')
    return {**bracket, 'rule_note': note} if bracket and note else bracket


#: Divisão imediatamente acima de cada campeonato com playoff de acesso: o 3º da divisão disputa a vaga contra o 16º da de cima,
#: e esse confronto está no torneio de cima (2. Bundesliga: o 3º enfrenta o 16º da Bundesliga, que a chave da própria 2. Bundesliga não traz).
UPPER_DIVISION = {44: 35, 491: 44, 239: 238, 17101: 239}


def _is_cross_event(event) -> bool:
    return transform.is_cross_division((event.get("tournament") or {}).get("name"))


def _upper_league(league):
    return TrackedLeague.objects.filter(tournament_id=UPPER_DIVISION.get(league.tournament_id), season_label=league.season_label).first()


def _own_team_ids(league) -> set:
    row = ApiCache.objects.filter(cache_key=f"standings:{league.tournament_id}:{league.season_id}").first()
    return {r["team_id"] for r in transform.standings(row.payload)} if row else set()


def _with_division_playoffs(bracket, league):
    """O playoff entre duas divisões (16º de cima x 3º de baixo) aparece SÓ na divisão de baixo, como o playoff de acesso dela:
    sai da chave de quem o traz e entra na da divisão abaixo, buscado no torneio de cima da mesma temporada."""
    bracket = bracket or {"name": "", "rounds": [], "trees": []}  # a divisão pode não ter chave própria e só receber a de cima
    trees = [dict(t) for t in bracket.get("trees") or [] if not t.get("cross_division")]
    upper = TrackedLeague.objects.filter(tournament_id=UPPER_DIVISION.get(league.tournament_id), season_label=league.season_label).first()
    if upper:
        raw = ApiCache.objects.filter(cache_key=f"cuptrees:{upper.tournament_id}:{upper.season_id}").first()
        own_ids = _own_team_ids(league)
        if raw and own_ids:
            for tree in (transform.bracket(raw.payload, {}) or {}).get("trees", []):
                teams = {p["team_id"] for rnd in tree["rounds"] for blk in rnd["blocks"] for p in blk["participants"]}
                if tree["kind"] == "playoffs" and tree.get("cross_division") and teams & own_ids:
                    trees.append({**tree, "title": f"Playoffs de acesso à {upper.name}"})
    if not trees:
        return None
    return {**bracket, "name": trees[0]["name"], "rounds": trees[0]["rounds"], "trees": trees}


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
        dados = serializer.validated_data
        try:
            meta = client.tournament_meta(tournament_id, dados.get("source_url", ""))
        except SofascoreError as exc:
            # Cadastro MANUAL: se o Sofascore não responde (ex.: bloqueio anti-bot) mas o admin
            # informou nome (e ids), grava com o que veio — a validação da temporada fica pra depois.
            nome = (dados.get("name") or "").strip()
            if not nome:
                raise ValidationError({"tournament_id": [f"{exc} Use o cadastro manual (informe nome e IDs)."]})
            slug = dados.get("slug") or slugify(f"{nome}-{dados.get('season_label') or season_id}")
            league = serializer.save(
                slug=slug, name=nome, country=dados.get("country") or "",
                logo=client.tournament_logo_url(tournament_id),
                season_label=str(dados.get("season_label") or season_id),
            )
            enqueue(league)
            return

        season = next((s for s in meta["seasons"] if s["id"] == season_id), None)
        if season is None:
            disponiveis = ", ".join(f"{s.get('name')} ({s['id']})" for s in meta["seasons"][:6])
            raise ValidationError({
                "season_id": [f"Temporada {season_id} não pertence a este torneio. Disponíveis: {disponiveis}"]
            })

        slug = serializer.validated_data.get("slug") or slugify(f"{meta['name']}-{season.get('year') or season.get('name')}")
        league = serializer.save(
            slug=slug,
            name=meta["name"],
            country=meta["country"],
            logo=meta["logo"],
            season_label=str(season.get("year") or season.get("name") or ""),
        )
        enqueue(league)

    def perform_update(self, serializer):
        league = serializer.save()
        if any(k in serializer.validated_data for k in ("source_url", "sync_enabled", "sync_interval_minutes", "sync_daily_time", "is_active")):
            league.next_sync_at = None
            league.save(update_fields=["next_sync_at"])

    # ── Leitura da tela de Estatísticas ──────────────────────────────────
    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def bracket(self, request, slug=None):
        """Chave de mata-mata da temporada (copas, fases eliminatórias). `data: null` quando o campeonato não tem chave."""
        lg = self.get_object()
        try:
            from .tournament_forecast import _events_by_id
            events = _events_by_id(lg.tournament_id, lg.season_id)[1]  # jogos já coletados: completam vencedor e pênaltis da chave
            return Response(_cached_read(f"cuptrees:{lg.tournament_id}:{lg.season_id}", lambda: client.load_cuptrees(lg.tournament_id, lg.season_id),
                                         "cuptrees", lambda payload: _with_rule_note(_with_division_playoffs(transform.bracket(payload, events), lg), lg)))
        except SofascoreError:
            # Sem chave própria (ex.: 3. Liga): ainda pode receber o playoff de acesso vindo do torneio de cima.
            return Response(_wrap(_with_division_playoffs(None, lg), None, False))

    @action(detail=True, methods=["get"], permission_classes=[AllowAny], url_path="season-probabilities")
    def season_probabilities(self, request, slug=None):
        from .season_forecast import forecast
        return Response(forecast(self.get_object()))

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def standings(self, request, slug=None):
        lg = self.get_object()
        if lg.tournament_id == 17 and lg.season_id == 96668:
            season = catalog.Season.objects.filter(sofascore_id=96668).first()
            if season:
                from apps.catalog.premier_league import standings_data
                from .live_overlay import provisional_standings
                ledger = ApiCache.objects.filter(cache_key="premier-official:96668").first()
                return Response(_wrap(provisional_standings(standings_data(season, provider_ids=True), lg), ledger.fetched_at if ledger else None, not ledger or ledger.fetched_at < timezone.now() - timedelta(minutes=30)))
        try:
            result = _cached_read(
                f"standings:{lg.tournament_id}:{lg.season_id}",
                lambda: client.load_standings(lg.tournament_id, lg.season_id),
                "standings", transform.standings,
            )
            from .live_overlay import provisional_standings
            from .season_forecast import regulation_zones
            result['data'] = regulation_zones(provisional_standings(result['data'], lg), lg)
            return Response(result)
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def fixtures(self, request, slug=None):
        lg = self.get_object()
        if lg.tournament_id == 17 and lg.season_id == 96668:
            from apps.catalog.premier_league import match_event
            matches = catalog.Match.objects.filter(season__sofascore_id=96668).select_related("home_team", "away_team", "competition", "season").order_by("date")
            if matches.exists():
                ledger = ApiCache.objects.filter(cache_key="premier-official:96668").first()
                from .live_overlay import LiveOverlay
                events = [match_event(m) for m in matches]
                overlay = LiveOverlay([event['id'] for event in events], tournament=lg.tournament_id, season=lg.season_id)
                return Response(_wrap(transform.fixtures(overlay.fixtures(events)), ledger.fetched_at if ledger else None, not ledger or ledger.fetched_at < timezone.now() - timedelta(minutes=30)))
        try:
            payload, fetched_at, stale = client.get_cached(
                f"fixtures:{lg.tournament_id}:{lg.season_id}",
                lambda: client.load_all_fixtures(lg.tournament_id, lg.season_id),
                "fixtures",
            )
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        from apps.catalog.visibility import hide_superseded_events
        from .live_overlay import LiveOverlay
        events = [e for e in hide_superseded_events(payload) if not _is_cross_event(e)]  # o playoff entre divisões só vai à de baixo
        overlay = LiveOverlay([event['id'] for event in events], baseline_at=fetched_at, tournament=lg.tournament_id, season=lg.season_id)
        items = transform.fixtures(overlay.fixtures(events))
        items += self._division_playoff_fixtures(lg, len(items))
        return Response(_wrap(items, fetched_at, stale))

    @staticmethod
    def _division_playoff_fixtures(lg, offset):
        """Partidas do playoff de acesso à divisão de cima, que pertencem ao torneio de cima (mesma temporada)."""
        upper = _upper_league(lg)
        own_ids = _own_team_ids(lg)
        row = upper and ApiCache.objects.filter(cache_key=f"fixtures:{upper.tournament_id}:{upper.season_id}").first()
        if not row or not own_ids:
            return []
        cross = [e for e in row.payload if _is_cross_event(e)]
        items = [m for m in transform.fixtures(cross) if m["home_team"] in own_ids or m["away_team"] in own_ids]
        for m in items:
            m["matchday"] = (m.get("matchday") or 0) + offset
        return items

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
    @action(detail=False, methods=["post"], permission_classes=[IsStaffOnly], url_path="test-connection")
    def test_connection(self, request):
        """One scoped request performed by this backend, not the visiting browser."""
        from django.core.cache import cache
        from .json_client import read
        if not cache.add("sofascore:connection-test-lock", True, timeout=60):
            return Response({"detail": "Aguarde um minuto entre os testes de conexão."}, status=429)
        report = {"backend_host": request.get_host(), "tested_at": timezone.now().isoformat(), "accessible": False}
        try:
            payload = read("/unique-tournament/17/season/96668/standings/total")
            tables = payload.get("standings")
            if not isinstance(tables, list) or not tables:
                report["detail"] = "O endpoint respondeu, mas não entregou uma classificação válida."
            else:
                report.update(accessible=True, source_http_status=200, teams=sum(len(table.get("rows", [])) for table in tables))
        except SofascoreError as exc:
            import re
            report["detail"] = str(exc)
            status = re.search(r"HTTP (\d{3})", str(exc))
            if status:
                report["source_http_status"] = int(status[1])
        return Response(report)

    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def refresh(self, request, slug=None):
        lg = self.get_object()
        run = enqueue(lg)
        return Response({"run_id": run.pk, "status": run.status}, status=202)

    @action(detail=True, methods=["get"], permission_classes=[IsStaffOnly], url_path="raw-data")
    def raw_data(self, request, slug=None):
        """Download full structured data for pages used in the latest sync."""
        import hashlib
        lg = self.get_object()
        run = lg.sync_runs.exclude(status__in=["pending", "running"]).order_by("-created_at").first()
        urls = (run.coverage.get("paginas", {}).get("urls", []) if run else [])
        keys = ["page:" + hashlib.sha256(url.encode()).hexdigest() for url in urls]
        return Response(list(ApiCache.objects.filter(cache_key__in=keys).values("payload", "fetched_at")))

    @action(detail=False, methods=["post"], permission_classes=[IsStaffOnly], url_path="import")
    def import_file(self, request):
        """Importa um arquivo JSON exportado do navegador (lista de `{path, data}`) — ver `importer.py` e `scripts/sofascore_browser_export.js`."""
        import json

        arquivo = request.FILES.get("file")
        if arquivo is None:
            raise ValidationError({"file": ["Envie o arquivo .json exportado."]})
        if arquivo.size > 50 * 1024 * 1024:
            raise ValidationError({"file": ["O arquivo excede 50 MB. Exporte somente as requisições do Sofascore."]})
        try:
            itens = json.loads(arquivo.read().decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ValidationError({"file": ["Arquivo inválido: não é um JSON."]})
        try:
            return Response(importer.importar_pacote(itens))
        except ValueError as exc:
            raise ValidationError({"file": [str(exc)]}) from exc

    @action(detail=False, methods=["get"], permission_classes=[IsStaffOnly])
    def status(self, request):
        idades = {key: date.isoformat() for key, date in ApiCache.objects.filter(
            kind__in=["standings", "fixtures", "topscorers"],
        ).values_list("cache_key", "fetched_at")}
        official = ApiCache.objects.filter(cache_key="premier-official:96668").first()
        if official:
            for kind in ("standings", "fixtures"):
                idades[f"{kind}:17:96668"] = official.fetched_at.isoformat()
        tracked = list(TrackedLeague.objects.all())
        seasons = {s.sofascore_id: s for s in catalog.Season.objects.filter(sofascore_id__in=[lg.season_id for lg in tracked])}
        season_ids = [s.pk for s in seasons.values()]
        team_counts = dict(catalog.TeamSeason.objects.filter(season_id__in=season_ids).values("season_id").annotate(n=Count("team_id", distinct=True)).values_list("season_id", "n"))
        player_counts = dict(catalog.PlayerSeason.objects.filter(season_id__in=season_ids).values("season_id").annotate(n=Count("player_id", distinct=True)).values_list("season_id", "n"))
        match_counts = dict(catalog.Match.objects.filter(season_id__in=season_ids).values("season_id").annotate(n=Count("pk")).values_list("season_id", "n"))
        ligas = []
        for lg in tracked:
            season = seasons.get(lg.season_id)
            ligas.append({
                "slug": lg.slug,
                "name": lg.name,
                "caches": {
                    kind: idades.get(f"{kind}:{lg.tournament_id}:{lg.season_id}")
                    for kind in ("standings", "fixtures", "topscorers")
                },
                "last_run": None,
                "next_sync_at": lg.next_sync_at,
                "catalog": {
                    "teams": team_counts.get(season.pk, 0) if season else 0,
                    "players": player_counts.get(season.pk, 0) if season else 0,
                    "matches": match_counts.get(season.pk, 0) if season else 0,
                    "admin_url": request.build_absolute_uri(reverse("admin:catalog_season_change", args=[season.pk])) if season else None,
                },
            })
            run = lg.sync_runs.order_by("-created_at").first()
            if run:
                ligas[-1]["last_run"] = {k: getattr(run, k) for k in (
                    "id", "status", "progress", "total", "current", "coverage", "error", "created_at", "started_at", "finished_at",
                )}
        worker = ApiCache.objects.filter(cache_key="worker:heartbeat").first()
        running = SyncRun.objects.filter(status="running", heartbeat_at__isnull=False).order_by("-heartbeat_at").first()
        heartbeats = [stamp for stamp in (worker.fetched_at if worker else None, running.heartbeat_at if running else None) if stamp]
        heartbeat = max(heartbeats) if heartbeats else None
        from django.conf import settings
        provider = "Neon" if settings.DATABASES["default"].get("HOST", "").endswith(".neon.tech") else "Banco de testes"
        live_attempt = ApiCache.objects.filter(cache_key="live:attempt").first()
        live_feed = {**live_attempt.payload, "checked_at": live_attempt.fetched_at} if live_attempt else None
        return Response({"leagues": ligas, "database_provider": provider, "live_feed": live_feed, "worker_online": bool(heartbeat and heartbeat >= timezone.now() - timedelta(minutes=5)), "worker_heartbeat": heartbeat})

    @action(detail=False, methods=["get"], url_path="tournament-seasons", permission_classes=[IsStaffOnly])
    def tournament_seasons_lookup(self, request):
        """`?tournament_id=` → metadados do torneio + suas temporadas, pro formulário de cadastro."""
        try:
            tournament_id = int(request.query_params.get("tournament_id") or "0")
        except ValueError:
            return Response({"detail": "Informe ?tournament_id=<int>."}, status=400)
        try:
            return Response(client.tournament_meta(tournament_id, request.query_params.get("source_url", "")))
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
    """Último placar conhecido das ligas ativas, mantido até confirmar o término."""

    permission_classes = [AllowAny]

    def get(self, request):
        from .live import read_live_scores
        payload, fetched_at, stale = read_live_scores()
        return Response(_wrap(transform.live_matches(payload), fetched_at, stale))


class FixtureDetailView(APIView):
    """`{match, stats, lineups, events}` de uma partida — 4 chamadas cacheadas separadamente (TTLs diferentes fariam menos sentido combinadas)."""

    permission_classes = [AllowAny]

    def get(self, request, rid: int):
        from apps.catalog.profiles import selected_matches
        local = selected_matches().filter(sofascore_id=rid).select_related("home_team", "away_team", "competition", "season").first()
        if local:
            from apps.catalog.premier_league import fixture_bundle
            from .live_details import fixture_freshness, match_extras
            stamp, stale, resources = fixture_freshness(local)
            result = _wrap(fixture_bundle(local), stamp, stale)
            result["resources"] = resources
            result["data"]["extras"] = match_extras(local.sofascore_id)
            return Response(result)
        from .live_overlay import LiveOverlay
        live = LiveOverlay().updates.get(str(rid))
        try:
            if live:
                event, fetched_at = live
                stale = fetched_at < timezone.now() - timedelta(seconds=30)
            else:
                event, fetched_at, stale = client.get_cached(f"event:{rid}", lambda: client.load_event(rid), "event")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
        event = LiveOverlay([rid]).event(event)
        resources, coverage = {}, {}
        for name, key, loader, empty in (
            ("stats", "event-stats", client.load_event_statistics, []),
            ("lineups", "event-lineups", client.load_event_lineups, {}),
            ("incidents", "event-incidents", client.load_event_incidents, []),
        ):
            try:
                resources[name], _, old = client.get_cached(f"{key}:{rid}", lambda loader=loader: loader(rid), "event")
                coverage[name] = "stale" if old else "collected"
                stale = stale or old
            except SofascoreError:
                resources[name] = empty
                coverage[name] = "unavailable"
                stale = True
        result = _wrap(transform.match_bundle(event, resources["stats"], resources["lineups"], resources["incidents"]), fetched_at, stale)
        result["coverage"] = coverage
        return Response(result)


class CatalogFixtureDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, catalog_id):
        from django.shortcuts import get_object_or_404
        from apps.catalog.premier_league import fixture_bundle
        from apps.catalog.profiles import selected_matches
        match = get_object_or_404(selected_matches().select_related("home_team", "away_team", "competition", "season"), pk=catalog_id)
        from .live_details import fixture_freshness, match_extras
        stamp, stale, resources = fixture_freshness(match)
        result = _wrap(fixture_bundle(match), stamp, stale)
        result["resources"] = resources
        result["data"]["extras"] = match_extras(match.sofascore_id)
        return Response(result)


class CatalogFixtureUnavailableView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, catalog_id):
        return Response({"detail": "Dados insuficientes desta temporada para este recurso."}, status=404)


class CatalogFixturePredictionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, catalog_id):
        from django.shortcuts import get_object_or_404
        from apps.catalog.profiles import selected_matches
        from .match_predictions import prediction_for_match
        match = get_object_or_404(selected_matches().select_related("home_team", "away_team", "competition", "season"), pk=catalog_id)
        result = prediction_for_match(match)
        if result is None:
            return Response({"detail": "Histórico ou relógio do jogo insuficiente para atualizar esta previsão."}, status=404)
        return Response(result)


class CatalogFixtureH2HView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, catalog_id):
        from django.shortcuts import get_object_or_404
        from django.db.models import Q
        from apps.catalog.premier_league import match_event
        match = get_object_or_404(catalog.Match.objects.select_related("home_team", "away_team"), pk=catalog_id, season__sofascore_id=96668, competition__sofascore_id=17)
        games = catalog.Match.objects.filter(season=match.season, status="finished", date__lt=match.date).filter(
            Q(home_team=match.home_team, away_team=match.away_team) | Q(home_team=match.away_team, away_team=match.home_team)).select_related("home_team", "away_team", "competition", "season")
        data = transform.head_to_head([match_event(m) for m in games], match.home_team.sofascore_id, match.away_team.sofascore_id, match.home_team.name, match.away_team.name)
        data["scope_notice"] = "Somente confrontos anteriores da Premier League 2026/27."
        return Response(_wrap(data, None, False))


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
        from apps.catalog.profiles import selected_matches
        from .match_predictions import prediction_for_match
        match = selected_matches().filter(sofascore_id=rid).select_related("home_team", "away_team", "competition", "season").first()
        if match:
            result = prediction_for_match(match)
            if result is None:
                return Response({"detail": "Histórico ou relógio do jogo insuficiente para atualizar esta previsão."}, status=404)
            return Response(result)
        try:
            event, _, _ = client.get_cached(f"event:{rid}", lambda: client.load_event(rid), "event")
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)

        try:
            previsao = gerar_previsao_sofascore(event)
        except SofascoreError as exc:
            return Response({"detail": str(exc)}, status=502)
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
            recentes = client.load_team_events(rid, upcoming=False)
            proximas = client.load_team_events(rid, upcoming=True)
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
