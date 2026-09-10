from django.utils.text import slugify
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from . import client, transform
from .client import ApiFootballError
from .models import ApiCache, TrackedLeague
from .serializers import TrackedLeagueSerializer


def _payload(dados_transformados, fetched_at, stale):
    return {
        "data": dados_transformados,
        "fetched_at": fetched_at.isoformat() if fetched_at else None,
        "stale": stale,
    }


class TrackedLeagueViewSet(ModelViewSet):
    """
    CRUD das ligas rastreadas (api-football) + os endpoints de leitura da tela
    de Estatísticas (`standings`/`fixtures`/`top-scorers`), todos servindo do
    cache (`ApiCache`) — ver `apps.apifootball.client`.

    Leitura pública (só as ligas `is_active`); escrita e ligas inativas só pra
    staff (mesmo padrão de `apps.content.ArticleViewSet`).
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

    # ── Criação: nome/país/logo vêm da própria api-football; slug é
    #    derivado do nome quando não informado. ──────────────────────────────
    def perform_create(self, serializer):
        api_league_id = serializer.validated_data["api_league_id"]
        season = serializer.validated_data["season"]
        try:
            meta = client.fetch_league_meta(api_league_id, season)
        except ApiFootballError as exc:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"api_league_id": [str(exc)]})

        slug = serializer.validated_data.get("slug") or slugify(f"{meta['name']}-{season}")
        serializer.save(slug=slug, **meta)

    # ── Endpoints de leitura da tela de Estatísticas ──────────────────────
    def _read(self, request, kind, transformar):
        tracked = self.get_object()
        try:
            payload, fetched_at, stale = client.get_league_data(tracked, kind)
        except ApiFootballError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response(_payload(transformar(payload), fetched_at, stale))

    @action(detail=True, methods=["get"])
    def standings(self, request, slug=None):
        return self._read(request, "standings", transform.standings)

    @action(detail=True, methods=["get"])
    def fixtures(self, request, slug=None):
        tracked = self.get_object()
        try:
            payload, fetched_at, stale = client.get_league_data(tracked, "fixtures")
        except ApiFootballError as exc:
            return Response({"detail": str(exc)}, status=502)
        dados = transform.fixtures(payload, tracked.name, tracked.season)
        return Response(_payload(dados, fetched_at, stale))

    @action(detail=True, methods=["get"], url_path="top-scorers")
    def top_scorers(self, request, slug=None):
        return self._read(request, "topscorers", transform.top_scorers)

    # ── Admin: forçar refresh de uma liga ────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[IsStaffOnly])
    def refresh(self, request, slug=None):
        tracked = self.get_object()
        try:
            resultado = client.refresh_league(tracked)
        except ApiFootballError as exc:
            return Response({"detail": str(exc)}, status=502)
        return Response({"result": resultado, "status": client.status_snapshot()})

    # ── Admin: uso da cota + idade do cache de cada liga ─────────────────
    @action(detail=False, methods=["get"], permission_classes=[IsStaffOnly])
    def status(self, request):
        try:
            snap = client.status_snapshot()
        except ApiFootballError as exc:
            snap = {"error": str(exc)}

        idades = {
            row.cache_key: row.fetched_at.isoformat()
            for row in ApiCache.objects.exclude(cache_key="status")
        }
        ligas = []
        for lg in TrackedLeague.objects.all():
            ligas.append({
                "slug": lg.slug,
                "name": lg.name,
                "caches": {
                    kind: idades.get(client.cache_key_for(kind, lg.api_league_id, lg.season))
                    for kind in ("standings", "fixtures", "topscorers")
                },
            })
        return Response({"account": snap, "leagues": ligas})
