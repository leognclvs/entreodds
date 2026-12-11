"""Project saved sporting data into catalog. This module never makes HTTP calls."""
import hashlib
import json
import logging
import re
import time
from collections import Counter
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from functools import cached_property

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.catalog import models as c
from .models import ApiCache, CatalogImportState, TrackedLeague
from .transform import _STAT_KEY_MAP, regular_goals
from . import scope

VERSION = 2
logger = logging.getLogger(__name__)


class ProjectionDeferred(ValueError):
    """A related header is not in the database yet. Retry after it arrives."""


def timestamp(value):
    try:
        return datetime.fromtimestamp(float(value), tz=dt_timezone.utc) if value is not None else None
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value).strip().rstrip("%"))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def season_years(label):
    match = re.search(r"(?<!\d)((?:18|19|20|21)\d{2}|\d{2})(?:\s*[/\-]\s*(\d{2,4}))?(?!\d)", str(label))
    if not match:
        raise ValueError(f"Ano da temporada não identificado em {label!r}; informe o rótulo no admin.")
    start = int(match[1])
    if start < 100:
        start += 2000 if 2000 + start <= timezone.localdate().year + 2 else 1900
    end = int(match[2]) if match[2] else start
    if end < 100:
        end += start // 100 * 100
        if end < start:
            end += 100
    if end < start or end > start + 2:
        raise ValueError("Intervalo de temporada inválido.")
    return start, end


# Participantes permitidos por (campeonato, temporada). `scope.team_ids()` lê do banco as tabelas e os calendários de TODAS as
# competições acompanhadas (megabytes) e era chamado a cada item importado (~4 s cada, a maior parte do tempo da coleta).
# Aqui cada par só é recalculado quando a hora de gravação da sua tabela ou do seu calendário muda (consulta leve, sem o conteúdo).
_TEAM_MEMO = {}
_TEAM_MEMO_SEGUNDOS = 600


def _allowed_team_ids():
    pairs = scope.allowed_pairs()
    if pairs is None:
        return None
    keys = [f"{kind}:{t}:{s}" for t, s in pairs for kind in ("standings", "fixtures")]
    stamps = dict(ApiCache.objects.filter(cache_key__in=keys).values_list("cache_key", "fetched_at"))
    agora = time.monotonic()
    desatualizados, assinaturas = [], {}
    for t, s in pairs:
        assinaturas[(t, s)] = (stamps.get(f"standings:{t}:{s}"), stamps.get(f"fixtures:{t}:{s}"))
        hit = _TEAM_MEMO.get((t, s))
        if hit is None or hit[0] != assinaturas[(t, s)] or agora - hit[2] > _TEAM_MEMO_SEGUNDOS:
            desatualizados.append((t, s))
    if desatualizados:
        for par, ids in scope.team_ids_por_par(desatualizados).items():
            _TEAM_MEMO[par] = (assinaturas[par], ids, agora)
    ids = set()
    for par in pairs:
        ids |= _TEAM_MEMO[par][1]
    return ids


# Registros de referência (competição, temporada, time, vínculo time-temporada) que já foram
# gravados/conferidos com os MESMOS dados: evita reconsultar o banco remoto a cada jogo.
# Só entram depois que a transação que os gravou confirma (ver `Projection.flush_settled`).
_SETTLED = {}
_SETTLED_SECONDS = 600


class Projection:
    def __init__(self):
        self.counts = Counter()
        self.pending_settled = {}
        self.objects = {}
        self.absent = set()  # chaves que já sabemos que não existem no banco (pré-carga em lote)

    @cached_property
    def allowed_teams(self):
        # Recursos como estatísticas, finalizações e momentum não importam
        # times/jogadores. Evita carregar participantes de todas as temporadas.
        return _allowed_team_ids()

    @staticmethod
    def settled_key(kind, *parts):
        return (kind, json.dumps(parts, sort_keys=True, default=str, ensure_ascii=True), timezone.localdate().isoformat())

    @staticmethod
    def settled(key):
        hit = _SETTLED.get(key)
        if hit and time.monotonic() - hit[0] < _SETTLED_SECONDS:
            return hit[1]
        return None

    def settle(self, key, obj):
        if obj is not None:
            self.pending_settled[key] = obj
        return obj

    def flush_settled(self):
        """Chamar só depois de a transação confirmar; dentro de uma transação externa, descarta."""
        if not connection.in_atomic_block:
            now = time.monotonic()
            for key, obj in self.pending_settled.items():
                _SETTLED[key] = (now, obj)
        self.pending_settled = {}

    def prefetch(self, model, field, values):
        """Carrega de uma vez os registros existentes (1 consulta em vez de 1 por registro)."""
        values = {v for v in values if v is not None}
        if not values:
            return
        found = {getattr(obj, field): obj for obj in model.objects.filter(**{f"{field}__in": values})}
        for value in values:
            key = (model._meta.label, ((field, str(value)),))
            if value in found:
                self.objects[key] = found[value]
            else:
                self.absent.add(key)

    def upsert(self, model, lookup, values, adopt=None):
        ident = (model._meta.label, tuple((k, str(getattr(v, "pk", v))) for k, v in sorted(lookup.items())))
        obj = self.objects.get(ident)
        if obj is None and ident not in self.absent:
            obj = model.objects.select_for_update().filter(**lookup).first()
        adopted = False
        if obj is None and adopt is not None:
            candidates = list(adopt[:2])
            if len(candidates) == 1:
                obj = candidates[0]
                adopted = True
                for key, value in lookup.items():
                    setattr(obj, key, value)
        created = obj is None
        if created:
            obj = model(**lookup)
        changed = created
        for key, value in values.items():
            if value is None or value == "":
                continue
            field = model._meta.get_field(key)
            if field.max_length and isinstance(value, str):
                value = value[:field.max_length]
            old = getattr(obj, field.attname, None) if field.is_relation else getattr(obj, key)
            comparable = value.pk if field.is_relation else value
            if old != comparable:
                setattr(obj, key, value)
                changed = True
        # An adopted row also needs its newly attached identity saved.
        if changed or adopted:
            obj.save()
        if created or changed:
            self.counts[model._meta.model_name] += 1
        self.objects[ident] = obj
        self.absent.discard(ident)
        return obj

    @staticmethod
    def fit(model, values):
        """Mesma regra do `upsert` (ignora vazios, trunca textos) para inserções em lote."""
        fitted = {}
        for key, value in values.items():
            if value is None or value == "":
                continue
            field = model._meta.get_field(key)
            if field.max_length and isinstance(value, str):
                value = value[:field.max_length]
            fitted[key] = value
        return fitted

    def country(self, name):
        if name:
            key = self.settled_key("country", name)
            if self.settled(key) is None:
                self.settle(key, self.upsert(c.Country, {"name": name[:100]}, {}))

    def competition(self, raw):
        if not scope.allows(raw.get("id")):
            return None
        if not raw.get("id") or not raw.get("name"):
            return None
        country = (raw.get("category") or {}).get("name") or ""
        key = self.settled_key("competition", raw.get("id"), raw.get("name"), raw.get("shortName"), country)
        if (hit := self.settled(key)) is not None:
            return hit
        self.country(country)
        name = getattr(settings, "COMPETITION_NAME_OVERRIDES", {}).get(raw["id"], raw["name"])[:200]
        # Competition.name is globally unique in the existing schema.
        conflict = c.Competition.objects.filter(name=name).exclude(sofascore_id=raw["id"]).first()
        adopt = c.Competition.objects.filter(name=name, sofascore_id__isnull=True)
        if conflict and (conflict.sofascore_id is not None or (conflict.country and conflict.country != country)):
            name = f"{name[:150]} ({country or raw['id']} · {raw['id']})"[:200]
            adopt = None
        return self.settle(key, self.upsert(c.Competition, {"sofascore_id": raw["id"]}, {
            "name": name, "short_name": raw.get("shortName"), "country": country,
        }, adopt=adopt))

    def season(self, raw, competition):
        if not raw.get("id") or competition is None:
            return None
        if not scope.allows(competition.sofascore_id, raw["id"]):
            return None
        key = self.settled_key("season", raw, competition.pk)
        if (hit := self.settled(key)) is not None:
            return hit
        existing = c.Season.objects.filter(sofascore_id=raw["id"]).first()
        if existing and existing.competition_id and existing.competition_id != competition.pk:
            raise ValueError("Uma temporada externa não pode pertencer a dois campeonatos.")
        label = str(raw.get("year") or raw.get("name") or (existing.name if existing else ""))
        start, end = season_years(label)
        values = {"name": label, "competition": competition, "year_start": start, "year_end": end}
        for source, target in (("startDateTimestamp", "start_date"), ("endDateTimestamp", "end_date")):
            date = timestamp(raw.get(source))
            if date:
                values[target] = date.date()
        # Only explicit dates determine status. A partial fixture list cannot prove a season ended.
        today = timezone.localdate()
        if values.get("end_date") and values["end_date"] < today:
            values["status"] = c.SeasonStatus.FINISHED
        elif values.get("start_date"):
            values["status"] = c.SeasonStatus.ACTIVE if values["start_date"] <= today else c.SeasonStatus.UPCOMING
        obj = self.upsert(c.Season, {"sofascore_id": raw["id"]}, values,
                          adopt=c.Season.objects.filter(competition=competition, name=label, sofascore_id__isnull=True))
        self.upsert(c.CompetitionSeason, {"competition": competition, "season": obj}, {})
        return self.settle(key, obj)

    def context(self, tid, sid):
        if not scope.allows(tid, sid):
            return None, None
        league = TrackedLeague.objects.filter(tournament_id=tid, season_id=sid).first()
        comp = c.Competition.objects.filter(sofascore_id=tid).first()
        if not comp and league:
            comp = self.competition({"id": tid, "name": league.name or f"Sofascore {tid}", "category": {"name": league.country}})
        season = c.Season.objects.filter(sofascore_id=sid).first()
        if not season and league and league.season_label:
            season = self.season({"id": sid, "year": league.season_label}, comp)
        if season and comp and season.competition_id != comp.pk:
            raise ValueError("Temporada não corresponde ao campeonato do cache.")
        return comp, season

    def team(self, raw):
        if not isinstance(raw, dict) or not raw.get("id") or not raw.get("name"):
            return None
        if self.allowed_teams is not None and raw["id"] not in self.allowed_teams:
            return None
        country = (raw.get("country") or {}).get("name") or (raw.get("category") or {}).get("name") or ""
        key = self.settled_key("team", raw)
        if (hit := self.settled(key)) is not None:
            return hit
        self.country(country)
        venue = raw.get("venue") or {}
        foundation = timestamp(raw.get("foundationDateTimestamp"))
        colors = raw.get("teamColors") or {}
        return self.settle(key, self.upsert(c.Team, {"sofascore_id": raw["id"]}, {
            "name": raw["name"], "short_name": raw.get("shortName"), "country": country,
            "stadium": venue.get("name") or (venue.get("stadium") or {}).get("name"),
            "founded_year": foundation.year if foundation else None,
            "colors": ", ".join(str(colors[k]) for k in ("primary", "secondary") if colors.get(k)),
        }, adopt=c.Team.objects.filter(sofascore_id__isnull=True, name=raw["name"], country=country) if country else None))

    def player(self, raw, current_team=None, season_team=None):
        if not isinstance(raw, dict) or not raw.get("id") or not raw.get("name"):
            return None
        if self.allowed_teams is not None:
            eligible_team = current_team or season_team
            if not eligible_team or eligible_team.sofascore_id not in self.allowed_teams:
                if not c.Player.objects.filter(sofascore_id=raw["id"], team__sofascore_id__in=self.allowed_teams).exists():
                    return None
        # Current club is updated only from an explicit current profile/roster, never historic lineups.
        born = timestamp(raw.get("dateOfBirthTimestamp"))
        today = timezone.localdate()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day)) if born else None
        jersey = number(raw.get("jerseyNumber"))
        return self.upsert(c.Player, {"sofascore_id": raw["id"]}, {
            "name": raw["name"], "position": raw.get("position"),
            "nationality": (raw.get("country") or {}).get("name"),
            "age": age if age is not None and 0 <= age <= 120 else None,
            "number": int(jersey) if jersey is not None and 0 <= jersey < 32768 else None,
            "team": current_team,
        }, adopt=c.Player.objects.filter(sofascore_id__isnull=True, name=raw["name"], team=current_team) if current_team else None)

    def membership(self, team, season, competition, group=None):
        if team and season and competition:
            key = self.settled_key("membership", team.pk, season.pk, competition.pk, group)
            if (hit := self.settled(key)) is not None:
                return hit
            return self.settle(key, self.upsert(c.TeamSeason, {"team": team, "season": season, "competition": competition}, {"division": group}))

    def standings(self, tables, tid, sid):
        comp, season = self.context(tid, sid)
        for table in tables:
            if not comp:
                comp = self.competition((table.get("tournament") or {}).get("uniqueTournament") or {})
            if table.get("season", {}).get("id") not in (None, sid):
                raise ValueError("Classificação pertence a outra temporada.")
            for row in table.get("rows", []):
                team = self.team(row.get("team") or {})
                self.membership(team, season, comp, table.get("name") if len(tables) > 1 else None)

    def top_players(self, data, tid, sid):
        comp, season = self.context(tid, sid)
        for ranking in data.values() if isinstance(data, dict) else []:
            for row in ranking if isinstance(ranking, list) else []:
                team = self.team(row.get("team") or {})
                player = self.player(row.get("player") or {}, season_team=team)
                self.membership(team, season, comp)
                if player and team and season:
                    _, created = c.PlayerSeason.objects.get_or_create(player=player, season=season, defaults={"team": team})
                    if created:
                        self.counts["playerseason"] += 1

    def event(self, raw):
        if raw.get("source") == "catalog" and not isinstance(raw.get("id"), int):
            return None
        if not scope.event_allowed(raw):
            return None
        if not raw.get("id"):
            return None
        when = timestamp(raw.get("startTimestamp"))
        existing = c.Match.objects.select_for_update().filter(sofascore_id=raw["id"]).first()
        if existing:  # já lida e travada: o `upsert` abaixo não precisa reconsultar a mesma linha
            self.objects[(c.Match._meta.label, (("sofascore_id", str(raw["id"])),))] = existing
        if not when and not existing:
            # Never invent a kickoff time using the collection timestamp.
            return None
        comp = self.competition((raw.get("tournament") or {}).get("uniqueTournament") or {})
        season = self.season(raw.get("season") or {}, comp)
        home, away = self.team(raw.get("homeTeam") or {}), self.team(raw.get("awayTeam") or {})
        if not existing and comp and season and home and away:
            existing = c.Match.objects.filter(competition=comp, season=season, home_team=home, away_team=away, sofascore_id__isnull=True).first()
        for team in (home, away):
            self.membership(team, season, comp)
        venue = raw.get("venue") or {}
        values = {"competition": comp, "season": season, "competition_name": comp.name if comp else None,
                  "home_team": home, "away_team": away,
                  "home_team_name": home.name if home else None, "away_team_name": away.name if away else None,
                  "date": when, "matchday": raw.get("roundInfo", {}).get("round"),
                  "venue_name": venue.get("name"), "venue_city": (venue.get("city") or {}).get("name"),
                  "referee_name": (raw.get("referee") or {}).get("name")}
        status = {"notstarted": "scheduled", "inprogress": "live", "finished": "finished"}.get(raw.get("status", {}).get("type"))
        # Unsupported cancelled/postponed status stays scheduled, with raw status in coverage.
        values["status"] = status or (existing.status if existing else c.MatchStatus.SCHEDULED)
        coverage = dict(existing.source_coverage) if existing else {}
        coverage["event"] = True
        coverage["provider_status"] = raw.get("status") or {}
        coverage["round_info"] = raw.get("roundInfo") or {}  # fase da copa (nome, tipo) — o número da rodada se repete entre fases
        values["source_coverage"] = coverage
        if group := re.search(r"Group\s+([A-Za-z0-9]+)", (raw.get("tournament") or {}).get("name") or ""):
            values["group_name"] = f"Grupo {group.group(1)}"
        for side in ("home", "away"):
            score = raw.get(f"{side}Score") or {}
            values[f"{side}_score"] = regular_goals(score)
            values[f"{side}_penalties"] = score.get("penalties")
            values[f"{side}_coach"] = ((raw.get(f"{side}Team") or {}).get("manager") or {}).get("name")
        if existing and existing.source_coverage.get("result_verified") and status != "finished":
            for key in ("status", "date", "home_score", "away_score"):
                values[key] = getattr(existing, key)
        if status == "finished" and (not existing or not existing.finished_at):
            values["finished_at"] = timestamp(raw.get("endTimestamp")) or timezone.now()
        adopt = c.Match.objects.filter(sofascore_id__isnull=True, competition=comp, season=season, home_team=home, away_team=away) if comp and season and home and away else None
        match = self.upsert(c.Match, {"sofascore_id": raw["id"]}, values, adopt=adopt)
        return match

    def match_for(self, eid):
        obj = c.Match.objects.select_for_update().filter(sofascore_id=eid).first()
        if not obj:
            cache = ApiCache.objects.filter(cache_key=f"event:{eid}").first()
            if cache:
                obj = self.event(cache.payload)
        if not obj:
            raise ProjectionDeferred(f"Partida {eid}: cabeçalho com data ainda não foi coletado.")
        return obj

    def mark(self, match, resource):
        match.source_coverage = {**match.source_coverage, resource: True}
        match.save(update_fields=["source_coverage"])

    def statistics(self, eid, periods):
        match = self.match_for(eid)
        if not match:
            return
        values = {}
        fields = {f.name for f in c.Match._meta.fields}
        for period in periods:
            column = {"ALL": "stats_total", "1ST": "stats_first_half", "2ND": "stats_second_half"}.get(period.get("period"))
            if not column:
                continue
            values[column] = period  # retain every original metric, including unmapped ones
            if period.get("period") != "ALL":
                continue
            metrics = {"home": {}, "away": {}}
            for group in period.get("groups", []):
                for item in group.get("statisticsItems", []):
                    field = _STAT_KEY_MAP.get(item.get("key"))
                    for side in ("home", "away"):
                        value = number(item.get(f"{side}Value", item.get(side)))
                        if field and value is not None:
                            metrics[side].setdefault(field, value)
            for side, data in metrics.items():
                if data.get("passes") and "accurate_passes" in data:
                    data["pass_accuracy"] = 100 * data["accurate_passes"] / data["passes"]
                for field, value in data.items():
                    if f"{side}_{field}" in fields:
                        values[f"{side}_{field}"] = value
        self.upsert(c.Match, {"sofascore_id": eid}, values)
        self.mark(match, "statistics")

    def lineups(self, eid, data):
        match = self.match_for(eid)
        if not match:
            return
        stat_map = {
            "minutesPlayed": "minutes_played", "rating": "rating", "goals": "goals", "goalAssist": "assists",
            "totalShots": "shots", "onTargetScoringAttempt": "shots_on_target", "expectedGoals": "xg", "expectedAssists": "xa",
            "keyPass": "key_passes", "totalPass": "passes", "accuratePass": "accurate_passes", "accurateLongBalls": "accurate_long_balls",
            "totalContest": "dribbles", "wonContest": "dribbles_won", "saves": "saves", "goalsConceded": "goals_conceded",
            "goalsPrevented": "goals_prevented", "bigSaves": "big_saves", "punches": "punches", "totalTackle": "tackles",
            "interceptionWon": "interceptions", "totalClearance": "clearances", "possessionLostCtrl": "ball_losses",
            "fouls": "fouls_committed", "wasFouled": "fouls_suffered", "accurateCross": "accurate_crosses",
            "totalPassToFinalThird": "passes_final_third", "bigChanceCreated": "big_chances", "bigChanceScored": "big_chances_scored",
            "bigChanceMissed": "big_chances_missed", "touchesInOppBox": "touches_in_box", "offsideGiven": "offsides",
            "yellowCards": "yellow_cards", "redCards": "red_cards",
        }
        entries = [(row.get("player") or {}).get("id") for side in ("home", "away") for row in (data.get(side) or {}).get("players", [])]
        player_ids = [pid for pid in entries if pid]
        self.prefetch(c.Player, "sofascore_id", player_ids)
        self.prefetch(c.PlayerMatchStat, "source_key", [f"sofascore:{eid}:player:{pid}" for pid in player_ids])
        # Linhas antigas sem identidade da fonte, que podem ser adotadas (1 consulta para a partida inteira).
        adoptable = {}
        for stat in c.PlayerMatchStat.objects.filter(match=match, source_key__isnull=True):
            adoptable.setdefault(stat.player_id, []).append(stat)
        known_memberships = set(c.PlayerSeason.objects.filter(season=match.season).values_list("player_id", flat=True)) if match.season_id else set()
        new_stats, new_memberships, queued = [], [], set()
        for side in ("home", "away"):
            block = data.get(side) or {}
            team = getattr(match, f"{side}_team")
            source_keys = []
            formation = block.get("formation")
            if formation:
                self.upsert(c.Match, {"sofascore_id": eid}, {f"{side}_formation": formation})
            for row in block.get("players", []):
                player = self.player(row.get("player") or {}, season_team=team)
                if not player:
                    continue
                jersey = number(row.get("jerseyNumber"))
                values = {"match": match, "player": player, "player_name": player.name, "team": side,
                          "team_name": team.name if team else "", "position": row.get("position") or player.position,
                          "jersey_number": int(jersey) if jersey is not None else None,
                          "is_starter": not row.get("substitute", False), "is_captain": bool(row.get("captain"))}
                stats = row.get("statistics") or {}
                values.update({target: number(stats[source]) for source, target in stat_map.items() if source in stats})
                if "duelWon" in stats or "aerialWon" in stats:
                    values["duels_won"] = (number(stats.get("duelWon")) or 0) + (number(stats.get("aerialWon")) or 0)
                if number(stats.get("totalPass")) and number(stats.get("accuratePass")) is not None:
                    values["pass_accuracy"] = 100 * number(stats["accuratePass"]) / number(stats["totalPass"])
                values["extra_stats"] = stats
                source_key = f"sofascore:{eid}:player:{player.sofascore_id}"
                source_keys.append(source_key)
                stat_key = (c.PlayerMatchStat._meta.label, (("source_key", source_key),))
                if source_key in queued:
                    continue  # mesmo jogador listado duas vezes na escalação
                if stat_key in self.absent and not adoptable.get(player.pk):
                    # Linha nova: entra no lote de inserção (1 consulta para todos os jogadores).
                    queued.add(source_key)
                    new_stats.append(c.PlayerMatchStat(source_key=source_key, **self.fit(c.PlayerMatchStat, values)))
                    self.counts["playermatchstat"] += 1
                else:
                    self.upsert(c.PlayerMatchStat, {"source_key": source_key}, values, adopt=adoptable.get(player.pk, []))
                if match.season_id and team and player.pk not in known_memberships:
                    # One player can appear for two clubs in the same season. Do not rewrite an existing historical membership.
                    known_memberships.add(player.pk)
                    new_memberships.append(c.PlayerSeason(player=player, season=match.season, team=team, jersey_number=int(jersey) if jersey is not None else None))
                    self.counts["playerseason"] += 1
            if isinstance(block.get("players"), list):
                # An explicit roster replaces only rows owned by this source/side.
                c.PlayerMatchStat.objects.filter(match=match, team=side, source_key__startswith=f"sofascore:{eid}:player:").exclude(source_key__in=source_keys).delete()
        if new_stats:
            c.PlayerMatchStat.objects.bulk_create(new_stats, batch_size=100)
        if new_memberships:
            c.PlayerSeason.objects.bulk_create(new_memberships, batch_size=100, ignore_conflicts=True)
        self.mark(match, "lineups")

    def incidents(self, eid, incidents):
        match = self.match_for(eid)
        if not match:
            return
        source_keys = []
        self.prefetch(c.Player, "sofascore_id", [(raw.get("player") or raw.get("playerIn") or {}).get("id") for raw in incidents if isinstance(raw, dict)])
        for raw in incidents:
            kind, subtype = raw.get("incidentType"), raw.get("incidentClass")
            event_type = ("own_goal" if subtype == "own" else "penalty" if subtype == "penalty" else "goal") if kind == "goal" else (
                "red_card" if subtype in ("red", "yellowRed", "secondYellow") else "yellow_card") if kind == "card" else "substitution" if kind == "substitution" else None
            if not event_type or not isinstance(raw.get("isHome"), bool) or raw.get("time", -1) < 0:
                continue
            player = self.player(raw.get("player") or raw.get("playerIn") or {}, season_team=match.home_team if raw["isHome"] else match.away_team)
            assist = raw.get("assist1") or raw.get("playerOut") or {}
            # Provider IDs are stable; fallback identity excludes mutable text/score.
            identity = raw.get("id") or hashlib.sha256(json.dumps([kind, subtype, raw.get("time"), raw.get("addedTime"), raw.get("isHome"), (raw.get("player") or raw.get("playerIn") or {}).get("id") or raw.get("playerName"), (raw.get("playerOut") or {}).get("id")]).encode()).hexdigest()[:32]
            source_key = f"sofascore:{eid}:incident:{identity}"
            source_keys.append(source_key)
            self.upsert(c.MatchEvent, {"source_key": source_key}, {
                "match": match, "type": event_type, "minute": max(0, raw["time"]) + max(0, raw.get("addedTime") or 0),
                "team": "home" if raw["isHome"] else "away", "player": player,
                "player_name": player.name if player else raw.get("playerName"),
                "assist_player_name": assist.get("name"), "description": raw.get("reason"),
            })
        c.MatchEvent.objects.filter(match=match, source_key__startswith=f"sofascore:{eid}:incident:").exclude(source_key__in=source_keys).delete()
        self.mark(match, "incidents")

    def transfers(self, rows, default_player=None):
        if scope.allowed_pairs() is not None:
            return
        if isinstance(rows, dict):
            rows = rows.get("transfersIn", []) + rows.get("transfersOut", [])
        for raw in rows if isinstance(rows, list) else []:
            player = self.player(raw.get("player") or {}) or default_player
            if not player:
                continue
            origin, dest = self.team(raw.get("transferFrom") or {}), self.team(raw.get("transferTo") or {})
            date = timestamp(raw.get("transferDateTimestamp"))
            identity = raw.get("id")
            if identity is None:
                if not date:
                    continue  # insufficient stable identity
                identity = hashlib.sha256(json.dumps([player.sofascore_id, origin.sofascore_id if origin else None, dest.sofascore_id if dest else None, date.isoformat(), raw.get("type")]).encode()).hexdigest()[:32]
            self.upsert(c.PlayerTransfer, {"source_key": f"sofascore:player:{player.sofascore_id}:transfer:{identity}"}, {
                "player": player, "from_team": origin, "to_team": dest,
                "transfer_date": date.date() if date else None,
                "notes": json.dumps(raw, ensure_ascii=False),
            })

    def page(self, payload):
        props = payload.get("props") or {}
        if scope.allowed_pairs() is not None:
            if props.get("event") and not scope.event_allowed(props["event"]):
                return
            if props.get("uniqueTournament") and not scope.allows(props["uniqueTournament"].get("id"), props.get("info", {}).get("season", {}).get("id")):
                return
            if props.get("teamDetails") and props["teamDetails"].get("id") not in self.allowed_teams:
                return
        comp = self.competition(props.get("uniqueTournament") or {})
        season = self.season((props.get("info") or {}).get("season") or {}, comp)
        if season:
            self.standings(props.get("standings") or [], comp.sofascore_id, season.sofascore_id)
        for winner in props.get("uniqueTournamentWinners") or []:
            won = c.Season.objects.filter(sofascore_id=winner.get("id"), competition=comp).first()
            if won and (winner.get("team") or {}).get("name"):
                self.upsert(c.CompetitionChampion, {"competition": comp, "season": won}, {"team_name": winner["team"]["name"]})
        team = self.team(props.get("teamDetails") or {})
        roster = props.get("players") or {}
        for row in roster.get("players", []) if isinstance(roster, dict) else roster:
            self.player(row.get("player") or {}, team)
        player_raw = props.get("player") or {}
        player = self.player(player_raw, self.team(player_raw.get("team") or {}))
        self.transfers(props.get("teamTransfers") or [])
        self.transfers(props.get("transfers") or [], player)
        event = props.get("event") or {}
        if event:
            self.event(event)
            eid = event.get("id")
            if isinstance(props.get("statistics"), list):
                self.statistics(eid, props["statistics"])
            if isinstance(props.get("lineups"), dict):
                self.lineups(eid, props["lineups"])
            if isinstance(props.get("incidents"), list):
                self.incidents(eid, props["incidents"])

    def dispatch(self, key, payload):
        scoped = re.fullmatch(r"(?:standings|topscorers|fixtures):(\d+):(\d+)", key)
        if scoped and not scope.allows(int(scoped[1]), int(scoped[2])):
            return
        if key.startswith("page:"):
            self.page(payload)
        elif m := re.fullmatch(r"standings:(\d+):(\d+)", key):
            self.standings(payload, int(m[1]), int(m[2]))
        elif m := re.fullmatch(r"topscorers:(\d+):(\d+)", key):
            self.top_players(payload, int(m[1]), int(m[2]))
        elif re.fullmatch(r"(?:fixtures:\d+:\d+|team-(?:last|next):\d+|live)", key):
            for event in payload:
                self.event(event)
        elif re.fullmatch(r"event:\d+", key):
            self.event(payload)
        elif re.fullmatch(r"team:\d+", key):
            self.team(payload)
        elif re.fullmatch(r"player:\d+", key):
            self.player(payload, self.team(payload.get("team") or {}))
        elif m := re.fullmatch(r"team-players:(\d+)", key):
            team = c.Team.objects.filter(sofascore_id=int(m[1])).first()
            if not team:
                header = ApiCache.objects.filter(cache_key=f"team:{m[1]}").first()
                if header:
                    team = self.team(header.payload)
            if not team:
                raise ProjectionDeferred(f"Time {m[1]}: ficha ainda não coletada.")
            for item in payload:
                self.player(item.get("player") or {}, team)
        elif m := re.fullmatch(r"event-(stats|lineups|incidents):(\d+)", key):
            {"stats": self.statistics, "lineups": self.lineups, "incidents": self.incidents}[m[1]](int(m[2]), payload)
        elif m := re.fullmatch(r"(team|player)-transfers:(\d+)", key):
            player = c.Player.objects.filter(sofascore_id=int(m[2])).first() if m[1] == "player" else None
            self.transfers(payload, player)


def project_cache(row, *, force=False):
    """Atomic per cache item. Marker commits only when all catalog writes succeed."""
    digest = hashlib.sha256(json.dumps([VERSION, row.payload], sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    if not force and CatalogImportState.objects.filter(cache=row, fingerprint=digest).exists():
        return {}
    with transaction.atomic():
        # Serialize competing workers/backfills for the same item.
        row = ApiCache.objects.select_for_update().get(pk=row.pk)
        digest = hashlib.sha256(json.dumps([VERSION, row.payload], sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        state = CatalogImportState.objects.filter(cache=row).first()
        if not force and state and state.fingerprint == digest:
            return {}
        projection = Projection()
        projection.dispatch(row.cache_key, row.payload)
        CatalogImportState.objects.update_or_create(cache=row, defaults={"fingerprint": digest, "counts": dict(projection.counts)})
        counts = dict(projection.counts)
    projection.flush_settled()  # a transação confirmou: o que ela conferiu pode ser reaproveitado
    return counts


def backfill(*, force=False, report=None, cache_keys=None):
    counts, failures, processed = Counter(), [], 0
    # Pages contain rich relationships; revisit dependent resources after their headers.
    for prefixes in (("page:", "standings:", "team:", "player:", "fixtures:", "event:", "live", "topscorers:"),
                     ("team-players:", "team-transfers:", "player-transfers:", "event-stats:", "event-lineups:", "event-incidents:")):
        from django.db.models import Q
        query = Q()
        for prefix in prefixes:
            query |= Q(cache_key__startswith=prefix)
        rows = ApiCache.objects.filter(query)
        if not force:
            from django.db.models import F
            rows = rows.filter(Q(catalog_import__isnull=True) | Q(fetched_at__gt=F("catalog_import__synced_at")))
        if cache_keys is not None:
            rows = rows.filter(cache_key__in=cache_keys)
        for row in rows.order_by("fetched_at", "cache_key").iterator(chunk_size=100):
            try:
                counts.update(project_cache(row, force=force))
                processed += 1
            except Exception as exc:
                failures.append({"key": row.cache_key, "error": str(exc)})
            if report:
                report(processed, row.cache_key)
    return {"processed": processed, "counts": dict(counts), "failures": failures}


def project_saved_cache(row):
    """Cache writes survive projection errors; the worker/backfill reports and retries them."""
    try:
        return project_cache(row)
    except Exception as exc:
        logger.warning("Catálogo pendente para %s: %s", row.cache_key, exc)
        return {}
