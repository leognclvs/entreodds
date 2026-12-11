"""Public season/competition summaries from observed catalog data only."""
from collections import defaultdict
from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import models as c
from .visibility import hide_superseded
from .metrics import aggregate, metric, number, periods, player_metrics, team_metrics
from .premier_league import match_event
from .serializers import PlayerSerializer, TeamSerializer
from apps.sofascore.transform import fixtures


def selected_matches():
    from apps.sofascore.scope import allowed_pairs
    pairs = allowed_pairs()
    query = c.Match.objects.all()
    if pairs is not None:
        where = Q(pk__in=[])
        for tournament, season in pairs:
            where |= Q(competition__sofascore_id=tournament, season__sofascore_id=season)
        query = query.filter(where)
    return hide_superseded(query)


_SLUGS: dict = {}


def slug_index(model):
    """{slug: pk} e {pk: slug} gerados a partir do nome (sem coluna nova no banco).

    Nomes repetidos (ex.: dois "Danilo") ganham o ID da fonte como sufixo, para o endereço continuar único e estável."""
    import time
    from django.conf import settings
    from django.utils.text import slugify
    ttl = getattr(settings, "PUBLIC_CACHE_SECONDS", 0)
    hit = _SLUGS.get(model)
    if ttl and hit and time.monotonic() - hit[0] < ttl:
        return hit[1], hit[2]
    rows = list(model.objects.values_list("pk", "name", "sofascore_id").order_by("name", "sofascore_id", "pk"))
    base = {pk: slugify(name) or "sem-nome" for pk, name, _ in rows}
    count: dict = {}
    for slug in base.values():
        count[slug] = count.get(slug, 0) + 1
    by_slug, by_pk = {}, {}
    for pk, _, sofa in rows:
        slug = base[pk]
        if count[slug] > 1:
            slug = f"{slug}-{sofa or str(pk)[:8]}"
        by_slug[slug], by_pk[pk] = pk, slug
    _SLUGS[model] = (time.monotonic(), by_slug, by_pk)
    return by_slug, by_pk


def slug_for(obj):
    return slug_index(type(obj))[1].get(obj.pk, "")


def resolve(model, identifier):
    """Aceita o endereço legível (liverpool-fc) e também os antigos: ID da fonte (44) ou UUID."""
    if identifier.isdigit():
        return get_object_or_404(model, sofascore_id=int(identifier))
    try:
        return get_object_or_404(model, pk=UUID(identifier))
    except ValueError:
        pk = slug_index(model.model if hasattr(model, "model") else model)[0].get(identifier.lower())
        if pk is None:
            from rest_framework.exceptions import NotFound
            raise NotFound("Perfil não encontrado.")
        return get_object_or_404(model, pk=pk)


def filter_matches(queryset, params):
    for key in ("competition", "season"):
        if params.get(key):
            try:
                value = UUID(params[key])
            except ValueError:
                raise ValidationError(f"Filtro de {key} inválido.")
            queryset = queryset.filter(**{key + "_id": value})
    return queryset


def context_options(seasons):
    seasons = {str(s.pk): s for s in seasons if s and s.competition_id}
    return {"competitions": list({str(s.competition_id): {"id": str(s.competition_id), "name": s.competition.name} for s in seasons.values()}.values()),
            "seasons": [{"id": str(s.pk), "name": s.name, "competition": str(s.competition_id)} for s in seasons.values()]}


def group_context(season):
    return {"competition": str(season.competition_id), "competition_name": season.competition.name,
            "season": str(season.pk), "season_name": season.name}


class ProfileView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, kind, identifier):
        if kind not in {"players", "teams", "referees"}:
            raise ValidationError("Tipo de perfil inválido.")
        from apps.studio.analysis import load_event_stats        # importação tardia: o Studio importa este módulo
        from apps.studio.zeros import fill_player, fill_team
        base = selected_matches().select_related("season__competition", "home_team", "away_team")
        obj = None
        memberships = []
        if kind == "players":
            obj = resolve(c.Player.objects.select_related("team"), identifier)
            rows = c.PlayerMatchStat.objects.filter(player=obj, match__in=base, match__status="finished").select_related("match__season__competition", "match__home_team", "match__away_team")
            memberships = [m.season for m in obj.temporadas.select_related("season__competition").all()]
            available = context_options(memberships + [r.match.season for r in rows])
            rows = rows.filter(match__in=filter_matches(base, request.query_params))
            entity = {**PlayerSerializer(obj, context={"request": request}).data, "kind": "player", "team_name": obj.team.name if obj.team else None,
                      "slug": slug_for(obj), "team_route": slug_for(obj.team) if obj.team else None}
            observations = [(r.match, fill_player(r, player_metrics(r), number((r.extra_stats or {}).get("minutesPlayed", r.minutes_played)) or 0))     # contagem validada ausente = 0 (docs/CALCULOS.md 9.10)
                            for r in rows if r.is_starter or r.minutes_played > 0 or r.extra_stats.get("minutesPlayed", 0) > 0]
            matches = [m for m, _ in observations]
        elif kind == "teams":
            obj = resolve(c.Team.objects.all(), identifier)
            base = base.filter(Q(home_team=obj) | Q(away_team=obj))
            memberships = [m.season for m in obj.participacoes.select_related("season__competition").all()]
            available = context_options(memberships + [m.season for m in base])
            matches = list(filter_matches(base, request.query_params).order_by("date"))
            entity = {**TeamSerializer(obj, context={"request": request}).data, "kind": "team", "slug": slug_for(obj)}
            finished = [m for m in matches if m.status == "finished"]
            stats_cache = load_event_stats(finished)                  # em lote: 1 consulta por 500 jogos (antes: 1 por jogo e por lado)
            observations = [(m, fill_team(m, team_metrics(m, "home" if m.home_team_id == obj.pk else "away", stats_cache), stats_cache)) for m in finished]
        else:
            base = base.filter(referee_name__iexact=identifier)
            if not base.exists():
                from rest_framework.exceptions import NotFound
                raise NotFound("Árbitro não encontrado nesta temporada.")
            available = context_options([m.season for m in base])
            matches = list(filter_matches(base, request.query_params).order_by("-date"))
            entity = {"id": identifier, "name": matches[0].referee_name if matches else identifier, "kind": "referee"}
            observations = []
            for match in matches:
                if match.status != "finished":
                    continue
                items = [metric("goals", match.home_score + match.away_score), metric("home_wins", int(match.home_score > match.away_score)),
                         metric("draws", int(match.home_score == match.away_score)), metric("away_wins", int(match.home_score < match.away_score))]
                for period in periods(match):
                    if period["period"] != "ALL":
                        continue
                    for group in period["groups"]:
                        for item in group["items"]:
                            if item["key"] in {"yellowCards", "redCards", "fouls", "penalties"} and item["home_value"] is not None and item["away_value"] is not None:
                                items.append(metric(item["key"], item["home_value"] + item["away_value"]))
                observations.append((match, items))
        grouped = defaultdict(list)
        contexts = {str(s.pk): s for s in memberships}
        for match, values in observations:
            contexts[str(match.season_id)] = match.season
            grouped[str(match.season_id)].append(values)
        groups = []
        for sid, season in contexts.items():
            if request.query_params.get("season") and sid != request.query_params["season"]:
                continue
            if request.query_params.get("competition") and str(season.competition_id) != request.query_params["competition"]:
                continue
            values = grouped[sid]
            groups.append({**group_context(season), "matches": len(values), "metrics": aggregate(values)})
        match_ids = {m.pk: m for m in matches}
        result = {"entity": entity, "filters": available, "groups": groups, "matches": fixtures([match_event(m) for m in match_ids.values()]),
                  "coverage_notice": "As médias usam apenas jogos com a métrica publicada. A amostra aparece em cada indicador; dados ausentes não entram como zero."}
        if kind == "teams":
            players_slugs = slug_index(c.Player)[1]
            result["squad"] = [{**row, "slug": players_slugs.get(UUID(str(row["id"])), "")}
                               for row in PlayerSerializer(obj.jogadores.all(), many=True, context={"request": request}).data]
        return Response(result)


class RefereeListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        names = selected_matches().exclude(referee_name__isnull=True).exclude(referee_name="").values_list("referee_name", flat=True).distinct().order_by("referee_name")
        return Response([{"name": name} for name in names])
