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
    return queryset.annotate(_remarcada=Exists(twin)).exclude(_POSTPONED, _remarcada=True)


def hide_superseded_events(events):
    """Mesma regra para eventos no formato do Sofascore (cache de calendário)."""
    def ident(ev):
        return (((ev.get("tournament") or {}).get("uniqueTournament") or {}).get("id"), (ev.get("season") or {}).get("id"),
                (ev.get("homeTeam") or {}).get("id"), (ev.get("awayTeam") or {}).get("id"), (ev.get("roundInfo") or {}).get("round"))

    def postponed(ev):
        return (ev.get("status") or {}).get("type") in POSTPONED_LIKE_TYPES and ev.get("id") not in DEFINITIVE_CANCELLATION_IDS and ev.get("id") not in DECREED_RESULTS
    played = {ident(ev) for ev in events or [] if not postponed(ev)}
    return [ev for ev in events or [] if not (postponed(ev) and ident(ev) in played)]
