"""Esconde, das listas públicas, a partida ADIADA que já foi remarcada com outro ID.

O Sofascore mantém o jogo original como "postponed" e cria um evento novo para a nova data. O catálogo guarda
o adiado como "agendado" (o status real fica em `source_coverage.provider_status`), então o confronto aparecia
duas vezes na mesma rodada. Nada é apagado: só deixa de aparecer enquanto existir a versão remarcada. Um adiado
SEM remarcação continua visível.
"""
from django.db.models import Exists, OuterRef, Q

from .decreed import DECREED_RESULTS

# Partida CANCELADA no provedor ("canceled") recebe o MESMO tratamento da adiada (decisão H53): por padrão, cancelada = adiada.
# Exceções (cancelamento definitivo, W.O., jogo anulado ou abandonado que não será remarcado): ids Sofascore listados aqui; essas partidas
# deixam de ser tratadas como adiadas. Lista vazia = todas as canceladas valem como adiadas. Para reverter a regra inteira, esvazie
# POSTPONED_LIKE_TYPES e deixe só "postponed".
POSTPONED_LIKE_TYPES = ("postponed", "canceled", "cancelled")
DEFINITIVE_CANCELLATION_IDS = frozenset()      # ex.: frozenset({16421065})

# Partida com resultado decretado (W.O., ver decreed.py) também não é "adiada": a tela mostra o resultado decretado.
_POSTPONED = Q(source_coverage__provider_status__type__in=POSTPONED_LIKE_TYPES) & ~Q(sofascore_id__in=DEFINITIVE_CANCELLATION_IDS | frozenset(DECREED_RESULTS))


def is_postponed_like(status_type, sofascore_id=None):
    """Adiada ou cancelada (sem exceção por id): a tela mostra "Adiada" no lugar de "Agendada". Só apresentação."""
    return status_type in POSTPONED_LIKE_TYPES and sofascore_id not in DEFINITIVE_CANCELLATION_IDS and sofascore_id not in DECREED_RESULTS


def hide_superseded(queryset):
    from .models import Match
    twin = (Match.objects.filter(competition_id=OuterRef("competition_id"), season_id=OuterRef("season_id"),
                                 home_team_id=OuterRef("home_team_id"), away_team_id=OuterRef("away_team_id"),
                                 matchday=OuterRef("matchday"))
            .exclude(pk=OuterRef("pk")).exclude(_POSTPONED))
    duplicate = Match.objects.filter(
        competition_id=OuterRef('competition_id'), season_id=OuterRef('season_id'),
        home_team_id=OuterRef('home_team_id'), away_team_id=OuterRef('away_team_id'),
        date=OuterRef('date'), matchday=OuterRef('matchday'), status=OuterRef('status'),
        home_score=OuterRef('home_score'), away_score=OuterRef('away_score'),
        sofascore_id__gt=OuterRef('sofascore_id'),
        home_team__isnull=False, away_team__isnull=False,
    )
    return queryset.annotate(_remarcada=Exists(twin), _duplicate=Exists(duplicate)).exclude(_POSTPONED, _remarcada=True).filter(_duplicate=False)


def hide_superseded_events(events):
    """Mesma regra para eventos no formato do Sofascore (cache de calendário)."""
    from apps.sofascore.transform import regular_goals
    def ident(ev):
        return (((ev.get("tournament") or {}).get("uniqueTournament") or {}).get("id"), (ev.get("season") or {}).get("id"),
                (ev.get("homeTeam") or {}).get("id"), (ev.get("awayTeam") or {}).get("id"), (ev.get("roundInfo") or {}).get("round"))

    def postponed(ev):
        return (ev.get("status") or {}).get("type") in POSTPONED_LIKE_TYPES and ev.get("id") not in DEFINITIVE_CANCELLATION_IDS and ev.get("id") not in DECREED_RESULTS
    played = {ident(ev) for ev in events or [] if not postponed(ev)}
    retained = [ev for ev in events or [] if not (postponed(ev) and ident(ev) in played)]
    # Some providers publish two IDs for the same played match. Only collapse
    # exact sporting identities; different kickoffs, rounds or results survive.
    def duplicate_key(ev):
        identity = ident(ev)
        stamp = ev.get('startTimestamp')
        if not all(value is not None for value in identity) or not stamp or not isinstance(ev.get('id'), int):
            return None
        home, away = ev.get('homeScore') or {}, ev.get('awayScore') or {}
        return (identity, stamp, (ev.get('status') or {}).get('type'),
                regular_goals(home), regular_goals(away), home.get('penalties'), away.get('penalties'))

    canonical = {}
    for ev in retained:
        key = duplicate_key(ev)
        if key is None:
            continue
        canonical[key] = max(canonical.get(key, 0), ev['id'])
    return [ev for ev in retained if duplicate_key(ev) is None or ev['id'] == canonical[duplicate_key(ev)]]
